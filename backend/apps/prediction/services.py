import pickle
from collections import Counter
from datetime import date, datetime, timedelta

from django.db import transaction

from apps.scheduling.engine import bounds
from apps.scheduling.models import Schedule

from . import ml
from .csv_import import ImportResult, parse_demand_csv
from .models import DemandData, DemandModel


def history(business) -> ml.History:
    rows = DemandData.objects.filter(business=business, actual_demand__isnull=False).values_list("date", "hour", "actual_demand")
    return {(d, h): v for d, h, v in rows}


@transaction.atomic
def import_csv(business, raw: bytes) -> ImportResult:
    """Parse and store. Uploading overlapping dates again replaces those hours (no double counting)."""
    result = parse_demand_csv(raw, business.timezone)
    DemandData.objects.bulk_create(
        [DemandData(business=business, date=d, hour=h, actual_demand=v, data_source=DemandData.Source.CSV) for (d, h), v in result.hourly.items()],
        update_conflicts=True,
        unique_fields=["business", "date", "hour"],
        update_fields=["actual_demand", "data_source"],
        batch_size=2000,
    )
    return result


def train_for(business) -> DemandModel | None:
    hist = history(business)
    forecaster = ml.train(hist)
    if forecaster is None:
        DemandModel.objects.filter(business=business).delete()
        return None
    days = sorted({d for d, _ in hist})
    dm, _ = DemandModel.objects.update_or_create(
        business=business,
        defaults=dict(
            method=forecaster.method,
            days_of_data=forecaster.days,
            first_date=days[0],
            last_date=days[-1],
            mae_pct=forecaster.mae_pct,
            blob=pickle.dumps(forecaster),
        ),
    )
    return dm


def store_predictions(business, dm: DemandModel, start: date, days: int = 14):
    """Save forecasts alongside actuals so accuracy can be checked when real numbers come in."""
    preds = ml.predict(dm.forecaster(), history(business), start, start + timedelta(days=days - 1))
    DemandData.objects.bulk_create(
        [DemandData(business=business, date=d, hour=h, predicted_demand=round(v, 2)) for (d, h), v in preds.items()],
        update_conflicts=True,
        unique_fields=["business", "date", "hour"],
        update_fields=["predicted_demand"],
        batch_size=2000,
    )


def forecast_week(business, week_start: date):
    """(forecaster, {(date, hour): demand}) for the week, or (None, {}) if there's no data."""
    dm = DemandModel.objects.filter(business=business).first()
    if dm is None:
        return None, {}
    f = dm.forecaster()
    return f, ml.predict(f, history(business), week_start, week_start + timedelta(days=6))


def _hours_covered(day: date, start, end):
    """(date, hour) slots a shift covers — an hour counts if the shift is on at half past."""
    s, e = bounds(day, start, end)
    t = s.replace(minute=0)
    while t < e:
        if s <= t + timedelta(minutes=30) < e:
            yield t.date(), t.hour
        t += timedelta(hours=1)


def staffed_hours(business, week_start: date) -> tuple[Counter, str]:
    """People on duty per hour: from the week's rota if there is one, otherwise from the usual shifts."""
    schedule = Schedule.objects.filter(business=business, week_start_date=week_start).first()
    on = Counter()
    if schedule:
        for sh in schedule.shifts.filter(staff__isnull=False):
            for key in _hours_covered(sh.date, sh.start_time, sh.end_time):
                on[key] += 1
        return on, "rota"
    for t in business.shift_templates.all():
        for key in _hours_covered(week_start + timedelta(days=t.weekday), t.start_time, t.end_time):
            on[key] += t.headcount
    return on, "usual shifts"


def recommendations(business, week_start: date, preds: dict) -> list[dict]:
    """Where staffing doesn't match predicted demand, e.g. "Fri 6pm–9pm needs about 5, rota has 3".

    We don't know how many customers one person can handle, so we assume the week's total
    staffing is about right and look at how it's *spread*: staff-per-demand across the whole week
    becomes the yardstick for each hour.
    """
    on, source = staffed_hours(business, week_start)
    overlap = [k for k in preds if on.get(k)]
    total_demand, total_staff = sum(preds[k] for k in overlap), sum(on[k] for k in overlap)
    if not overlap or total_demand <= 0:
        return []
    per_person = total_demand / total_staff

    gaps = {}
    for key, demand in preds.items():
        if demand <= 0 and not on.get(key):
            continue
        needed = max(1, round(demand / per_person))
        diff = needed - on.get(key, 0)
        if diff >= 1 or diff <= -2:  # one extra person is fine; a missing person isn't
            gaps[key] = (needed, on.get(key, 0))

    # Merge neighbouring hours with the same kind of gap into one window.
    out, run = [], []

    def flush():
        if not run:
            return
        (d, first), (_, last) = run[0][0], run[-1][0]
        under = run[0][1][0] > run[0][1][1]
        needed = max(n for _, (n, _) in run) if under else min(n for _, (n, _) in run)
        have = min(s for _, (_, s) in run) if under else max(s for _, (_, s) in run)
        out.append({"date": d, "start_hour": first, "end_hour": last + 1, "kind": "under" if under else "over", "needed": needed, "scheduled": have, "source": source})
        run.clear()

    for key in sorted(gaps):
        needed, have = gaps[key]
        if run:
            (pd, ph), (pn, ps) = run[-1]
            if not (pd == key[0] and ph + 1 == key[1] and (pn > ps) == (needed > have)):
                flush()
        run.append((key, (needed, have)))
    flush()
    out.sort(key=lambda r: (r["kind"] != "under", -(abs(r["needed"] - r["scheduled"])), r["date"], r["start_hour"]))
    return out


def slot_demand_level(f: ml.Forecaster | None, preds: dict, day: date, start, end) -> float:
    """How busy a shift is expected to be: average predicted level over its hours, 0–1.
    0.5 (neutral) when there's no forecast."""
    if f is None:
        return 0.5
    levels = [f.level(preds[k]) for k in _hours_covered(day, start, end) if k in preds]
    return round(sum(levels) / len(levels), 3) if levels else 0.5
