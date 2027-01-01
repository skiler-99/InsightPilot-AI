"""Rolling weekly validation, one frozen holdout and a seven-day refit."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import cos, sin, tau

import numpy as np

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import MAX_DAYS, DailyRevenue, Day

WEEK = 7
MIN_DAYS = 42
BASELINE = "Weekly seasonal naive"
RIDGE = "Ridge regression"


@dataclass(frozen=True)
class Score:
    mae: float
    rmse: float


@dataclass(frozen=True)
class Backtest:
    origin: date
    history_days: int
    actual: tuple[float, ...]
    baseline: tuple[float, ...]
    ridge: tuple[float, ...]


@dataclass(frozen=True)
class Forecast:
    history: tuple[Day, ...]
    validation: tuple[Backtest, ...]
    holdout: Backtest
    model: str
    estimates: tuple[tuple[date, float], ...]


def score(tests: tuple[Backtest, ...], model: str) -> Score:
    if model not in (BASELINE, RIDGE) or not tests:
        raise QuestionError("Choose a tested forecast method.")
    errors = np.asarray(
        [t.baseline if model == BASELINE else t.ridge for t in tests]
    ) - np.asarray([t.actual for t in tests])
    return Score(float(np.mean(abs(errors))), float(np.sqrt(np.mean(errors**2))))


def _features(history, day):
    angle = tau * day.weekday() / WEEK
    return [
        history[-1],
        history[-7],
        np.mean(history[-3:]),
        np.mean(history[-7:]),
        sin(angle),
        cos(angle),
    ]


def _ridge(values: tuple[float, ...], start: date) -> tuple[float, ...]:
    """Standardize within this origin. Fit an unpenalized intercept and L2 penalty 1."""
    if len(values) < 21:
        raise QuestionError(
            "Ridge needs 21 training days for at least 14 lagged examples."
        )
    x = np.asarray(
        [
            _features(values[:i], start + timedelta(days=i))
            for i in range(WEEK, len(values))
        ]
    )
    y = np.asarray(values[WEEK:])
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale <= 1e-12 * np.maximum(1e-30, abs(center))] = 1
    z = (x - center) / scale
    intercept = y.mean()
    beta = np.linalg.solve(z.T @ z + np.eye(z.shape[1]), z.T @ (y - intercept))
    history = list(values)
    for _ in range(WEEK):
        features = _features(history, start + timedelta(days=len(history)))
        history.append(float(intercept + ((features - center) / scale) @ beta))
    return tuple(history[-WEEK:])


def forecast(series: DailyRevenue) -> Forecast:
    days = series.recent
    n = len(days)
    if n < MIN_DAYS:
        raise QuestionError(
            f"Forecast unavailable. Need 42 consecutive daily totals ending on the latest date. Found {n}. Check gaps, null measures or filters."
        )
    if n > MAX_DAYS or any(
        (b.date - a.date).days != 1 for a, b in zip(days, days[1:], strict=False)
    ):
        raise QuestionError("Use a continuous history of at most 365 days.")
    if days[-1].date.toordinal() > date.max.toordinal() - WEEK:
        raise QuestionError("Choose an earlier end date to allow seven future days.")
    values = tuple(float(d.revenue) for d in days)

    def backtest(origin):
        train = values[:origin]
        return Backtest(
            days[origin - 1].date,
            origin,
            values[origin : origin + WEEK],
            train[-WEEK:],
            _ridge(train, days[0].date),
        )

    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            validation = (backtest(n - 21), backtest(n - 14))
            choice = (
                RIDGE
                if score(validation, RIDGE).mae < score(validation, BASELINE).mae
                else BASELINE
            )
            # Only now evaluate the final week. Never reconsider the choice.
            holdout = backtest(n - WEEK)
            future = _ridge(values, days[0].date) if choice == RIDGE else values[-WEEK:]
            if not np.isfinite(future).all() or not all(
                np.isfinite(score((holdout,), m).rmse) for m in (BASELINE, RIDGE)
            ):
                raise FloatingPointError
    except (np.linalg.LinAlgError, FloatingPointError, OverflowError):
        raise QuestionError(
            "Forecast unstable. Review extreme values and rescale the measure."
        ) from None
    return Forecast(
        days,
        validation,
        holdout,
        choice,
        tuple(
            (days[-1].date + timedelta(days=i), value)
            for i, value in enumerate(future, 1)
        ),
    )
