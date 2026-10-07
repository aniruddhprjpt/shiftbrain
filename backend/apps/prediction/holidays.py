"""UK (England & Wales) bank holidays, calculated — no network call, no extra dependency.

# ponytail: England & Wales rules only, no one-off holidays (jubilees, coronations, moved VE days);
# add Scotland/NI calendars or the gov.uk JSON feed if customers there need it.
"""

from datetime import date, timedelta
from functools import lru_cache


def easter_sunday(year: int) -> date:
    """Anonymous Gregorian algorithm (Meeus/Jones/Butcher)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def _first_monday(year: int, month: int) -> date:
    d = date(year, month, 1)
    return d + timedelta(days=(7 - d.weekday()) % 7)


def _last_monday(year: int, month: int) -> date:
    d = date(year, month + 1, 1) - timedelta(days=1)
    return d - timedelta(days=d.weekday())


@lru_cache(maxsize=64)
def bank_holidays(year: int) -> frozenset[date]:
    days = set()
    new_year = date(year, 1, 1)
    days.add(new_year if new_year.weekday() < 5 else new_year + timedelta(days=7 - new_year.weekday()))
    easter = easter_sunday(year)
    days |= {easter - timedelta(days=2), easter + timedelta(days=1)}  # Good Friday, Easter Monday
    days |= {_first_monday(year, 5), _last_monday(year, 5), _last_monday(year, 8)}
    christmas = date(year, 12, 25)
    match christmas.weekday():
        case 4:  # Fri: Boxing Day (Sat) moves to Mon 28
            days |= {christmas, date(year, 12, 28)}
        case 5:  # Sat: both move to Mon 27 / Tue 28
            days |= {date(year, 12, 27), date(year, 12, 28)}
        case 6:  # Sun: Boxing Day Mon 26, Christmas substitute Tue 27
            days |= {date(year, 12, 26), date(year, 12, 27)}
        case _:
            days |= {christmas, date(year, 12, 26)}
    return frozenset(days)


def is_bank_holiday(d: date) -> bool:
    return d in bank_holidays(d.year)
