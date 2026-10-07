"""Demand forecasting: hourly demand from past sales. Pure Python + scikit-learn, no database.

Features (per date × hour): day of week (one-hot), hour, is_weekend, is_holiday (UK bank holidays),
is_payday_week (25th onwards), rolling average of the same hour over the last 4 weeks, same hour last week.

Needs 4 weeks of data before the model is used; until then (and whenever the model doesn't beat it
on the most recent week) we fall back to plain day-of-week × hour averages.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean

from sklearn.ensemble import GradientBoostingRegressor

from .holidays import is_bank_holiday

MIN_DAYS_FOR_MODEL = 28
HOLDOUT_DAYS = 7

History = dict[tuple[date, int], float]  # (date, hour) → demand


@dataclass
class Forecaster:
    method: str  # "model" | "average"
    means: dict  # (weekday, hour) → average demand
    open_slots: frozenset  # (weekday, hour) pairs the business has ever traded in
    scale: float  # a busy hour (95th percentile), for turning demand into a 0–1 level
    days: int
    mae_pct: float | None = None
    model: GradientBoostingRegressor | None = None

    def level(self, demand: float) -> float:
        return min(1.0, demand / self.scale) if self.scale > 0 else 0.0


def _means(history: History) -> dict:
    groups = defaultdict(list)
    for (d, h), v in history.items():
        groups[(d.weekday(), h)].append(v)
    return {k: fmean(v) for k, v in groups.items()}


def features(d: date, hour: int, history: History, fallback: float) -> list[float]:
    lags = [history.get((d - timedelta(weeks=k), hour)) for k in range(1, 5)]
    known = [v for v in lags if v is not None]
    last_week = lags[0] if lags[0] is not None else fallback
    rolling_4w = fmean(known) if known else fallback
    dow = d.weekday()
    return [
        *(1.0 if i == dow else 0.0 for i in range(7)),
        float(hour),
        float(dow >= 5),
        float(is_bank_holiday(d)),
        float(d.day >= 25),
        rolling_4w,
        last_week,
    ]


def _matrix(keys, history: History, means: dict):
    X = [features(d, h, history, means.get((d.weekday(), h), 0.0)) for d, h in keys]
    y = [history[k] for k in keys]
    return X, y


def _new_model() -> GradientBoostingRegressor:
    return GradientBoostingRegressor(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.9, random_state=0)


def train(history: History) -> Forecaster | None:
    if not history:
        return None
    keys = sorted(history)
    days = sorted({d for d, _ in keys})
    values = sorted(history.values())
    scale = values[int(0.95 * (len(values) - 1))] or values[-1]
    base = dict(
        means=_means(history),
        open_slots=frozenset((d.weekday(), h) for d, h in keys),
        scale=scale,
        days=len(days),
    )
    if len(days) < MIN_DAYS_FOR_MODEL:
        return Forecaster(method="average", **base)

    # Score on the most recent week, trained on everything before it.
    cutoff = days[-HOLDOUT_DAYS]
    train_keys = [k for k in keys if k[0] < cutoff]
    test_keys = [k for k in keys if k[0] >= cutoff]
    train_means = _means({k: history[k] for k in train_keys})
    model = _new_model().fit(*_matrix(train_keys, history, train_means))
    X_test, y_test = _matrix(test_keys, history, train_means)
    mae_model = fmean(abs(p - y) for p, y in zip(model.predict(X_test), y_test))
    mae_avg = fmean(abs(train_means.get((d.weekday(), h), 0.0) - history[(d, h)]) for d, h in test_keys)
    typical = fmean(y_test) or 1.0

    if mae_model >= mae_avg:
        return Forecaster(method="average", mae_pct=round(100 * mae_avg / typical, 1), **base)
    model = _new_model().fit(*_matrix(keys, history, base["means"]))
    return Forecaster(method="model", model=model, mae_pct=round(100 * mae_model / typical, 1), **base)


def predict(f: Forecaster, history: History, start: date, end: date) -> History:
    """Forecast every open hour from `start` to `end` (inclusive).

    Days between the last real data and `start` are forecast too and fed back in as history,
    so "same hour last week" always has a value even several weeks ahead.
    """
    hours_by_dow = defaultdict(list)
    for dow, h in sorted(f.open_slots):
        hours_by_dow[dow].append(h)
    hist = dict(history)
    last_known = max((d for d, _ in history), default=start - timedelta(days=1))
    d = min(start, last_known + timedelta(days=1))
    out: History = {}
    while d <= end:
        hours = [h for h in hours_by_dow[d.weekday()] if d >= start or (d, h) not in hist]
        if hours:
            if f.method == "model":
                X = [features(d, h, hist, f.means.get((d.weekday(), h), 0.0)) for h in hours]
                values = f.model.predict(X)
            else:
                values = [f.means.get((d.weekday(), h), 0.0) for h in hours]
            for h, v in zip(hours, values):
                v = max(0.0, float(v))
                hist.setdefault((d, h), v)  # real data wins over a forecast for lags
                if d >= start:
                    out[(d, h)] = v
        d += timedelta(days=1)
    return out
