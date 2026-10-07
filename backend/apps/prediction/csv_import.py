"""Turn whatever a till/POS exports into hourly demand: {(date, hour): total}.

Accepts either one row per hour ("date,hour,sales") or one row per transaction ("timestamp,amount").
Dates are read UK-style (day first). If there's no number column, each row counts as one sale.
"""

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

MAX_BYTES = 5 * 1024 * 1024
MAX_ERRORS_SHOWN = 5

DATETIME_HEADERS = ("datetime", "date time", "timestamp", "time stamp", "created at", "created_at", "transaction time", "sale time")
DATE_HEADERS = ("date", "day", "sale date", "transaction date")
HOUR_HEADERS = ("hour", "time", "hour of day")
VALUE_HEADERS = (
    "sales", "net sales", "gross sales", "revenue", "amount", "total", "takings",
    "covers", "customers", "transactions", "orders", "footfall", "demand", "value", "count",
)  # fmt: skip

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d.%m.%Y")
TIME_FORMATS = ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I%p", "%I:%M%p")
_MONEY = re.compile(r"[£$€,\s]")


class CsvImportError(Exception):
    """The file as a whole can't be used."""


@dataclass
class ImportResult:
    hourly: dict = field(default_factory=dict)  # (date, hour) → float
    rows_read: int = 0
    rows_skipped: int = 0
    errors: list = field(default_factory=list)  # first few problems, for the owner


def _find(headers: list[str], candidates) -> str | None:
    for c in candidates:
        if c in headers:
            return c
    return None


def _parse_date(text: str) -> date:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"unrecognised date '{text}'")


def _parse_hour(text: str) -> int:
    text = text.strip().upper()
    if text.isdigit() and 0 <= int(text) <= 23:
        return int(text)
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).hour
        except ValueError:
            pass
    raise ValueError(f"unrecognised time '{text}'")


def _parse_datetime(text: str, tz: ZoneInfo) -> datetime:
    text = text.strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        for dfmt in DATE_FORMATS:
            for tfmt in TIME_FORMATS:
                try:
                    dt = datetime.strptime(text, f"{dfmt} {tfmt}")
                    break
                except ValueError:
                    continue
            else:
                continue
            break
        else:
            raise ValueError(f"unrecognised date/time '{text}'")
    return dt.astimezone(tz).replace(tzinfo=None) if dt.tzinfo else dt


def _parse_value(text: str) -> float:
    cleaned = _MONEY.sub("", text or "")
    if cleaned.startswith("(") and cleaned.endswith(")"):  # accounting negatives
        cleaned = "-" + cleaned[1:-1]
    return float(cleaned)


def parse_demand_csv(raw: bytes, timezone: str = "Europe/London") -> ImportResult:
    if len(raw) > MAX_BYTES:
        raise CsvImportError("That file is over 5 MB. Export a shorter date range, or hourly totals instead of every sale.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    if not text.strip():
        raise CsvImportError("That file is empty.")

    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        headers = [h.strip().lower() for h in next(reader)]
    except StopIteration:
        raise CsvImportError("That file is empty.")

    dt_col = _find(headers, DATETIME_HEADERS)
    date_col = _find(headers, DATE_HEADERS)
    hour_col = _find(headers, HOUR_HEADERS)
    value_col = _find(headers, VALUE_HEADERS)
    if not dt_col and not date_col:
        raise CsvImportError(f"We couldn't find a date column. Columns found: {', '.join(headers) or 'none'}.")
    tz = ZoneInfo(timezone)

    result = ImportResult()
    totals = defaultdict(float)
    has_time = bool(dt_col or hour_col)
    for line_no, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue
        result.rows_read += 1
        row = dict(zip(headers, values))
        try:
            if dt_col:
                dt = _parse_datetime(row.get(dt_col, ""), tz)
                d, h = dt.date(), dt.hour
            else:
                d = _parse_date(row.get(date_col, "").strip())
                if hour_col:
                    h = _parse_hour(row.get(hour_col, ""))
                else:
                    # A date with a time in it ("12/10/2026 14:05") still works.
                    raw_value = row.get(date_col, "").strip()
                    if " " not in raw_value:
                        raise ValueError("no time of day")
                    dt = _parse_datetime(raw_value, tz)
                    d, h = dt.date(), dt.hour
            amount = _parse_value(row.get(value_col, "")) if value_col else 1.0
        except (ValueError, KeyError) as e:
            result.rows_skipped += 1
            if len(result.errors) < MAX_ERRORS_SHOWN:
                result.errors.append(f"Row {line_no}: {e}")
            continue
        totals[(d, h)] += amount

    if not has_time and result.rows_skipped == result.rows_read and result.rows_read:
        raise CsvImportError(
            "Your file has dates but no times. We need sales by hour (e.g. a 'time' or 'hour' column) to predict busy periods."
        )
    if not totals:
        raise CsvImportError("We couldn't read any rows. " + (result.errors[0] if result.errors else ""))
    result.hourly = {k: max(0.0, v) for k, v in totals.items()}
    return result
