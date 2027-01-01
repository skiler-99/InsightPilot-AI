"""Compare the most recent consecutive calendar windows, with no imputation."""

from dataclasses import dataclass, replace
from datetime import timedelta
from decimal import Decimal, localcontext
from enum import StrEnum
from fractions import Fraction

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import DailyRevenue
from insightpilot.analytics.investigation import Interval, revenue_change

MAX_ALERTS = 32


class Direction(StrEnum):
    DROP = "Drop"
    RISE = "Rise"


@dataclass(frozen=True)
class Rule:
    direction: Direction = Direction.DROP
    threshold: Decimal = Decimal("20")
    days: int = 7

    def __post_init__(self):
        if (
            type(self.direction) is not Direction
            or type(self.days) is not int
            or not 1 <= self.days <= 28
            or type(self.threshold) is not Decimal
            or not self.threshold.is_finite()
            or not Decimal("0.01") <= self.threshold <= 1000
            or self.threshold.as_tuple().exponent < -2
        ):
            raise QuestionError(
                "Choose a direction, 1–28 days and a threshold of 0.01–1000% with at most two decimal places."
            )


@dataclass(frozen=True)
class Scope:
    dataset: int
    revision: int
    filters: str


@dataclass(frozen=True)
class Window:
    interval: Interval
    rows: int
    observed: int
    valid_days: int
    excluded: int
    value: Decimal | None


@dataclass(frozen=True)
class Check:
    scope: Scope
    mapping: tuple[int, int]
    rule: Rule
    before: Window
    after: Window
    percent: Fraction | None
    triggered: bool | None
    reason: str

    @property
    def identity(self):
        return (
            self.scope,
            self.mapping,
            self.rule,
            self.before.interval,
            self.after.interval,
        )


def _window(series: DailyRevenue, interval: Interval) -> Window:
    days = [d for d in series.days if interval.start <= d.date <= interval.end]
    valid = [d.revenue for d in days if d.revenue is not None]
    with localcontext() as context:
        context.prec = 80
        total = sum(valid, Decimal(0)) if len(valid) == interval.days else None
    return Window(
        interval,
        sum(d.rows for d in days),
        sum(bool(d.rows) for d in days),
        len(valid),
        sum(d.rows - d.valid for d in days),
        total,
    )


def evaluate(series: DailyRevenue, rule: Rule, scope: Scope) -> Check:
    if not series.days:
        raise QuestionError("No dated observations. Check the source or filters.")
    end = series.days[-1].date
    if end.toordinal() < 2 * rule.days:
        raise QuestionError("Choose later dates for two complete windows.")
    previous = end - timedelta(days=rule.days)
    before = _window(
        series, Interval(previous - timedelta(days=rule.days - 1), previous)
    )
    after = _window(series, Interval(previous + timedelta(days=1), end))
    percent = triggered = None
    if before.value is None or after.value is None:
        reason = "Incomplete coverage. Each day in both windows needs a valid revenue total. Check missing days, excluded measures and filters."
    elif before.value <= 0:
        reason = "Percent change requires positive baseline revenue."
    else:
        _, percent = revenue_change(before.value, after.value)
        signed = -percent if rule.direction is Direction.DROP else percent
        triggered = signed >= Fraction(rule.threshold)
        reason = (
            "Inclusive threshold reached." if triggered else "Threshold not reached."
        )
    return Check(
        scope,
        (series.measure, series.dimension),
        rule,
        before,
        after,
        percent,
        triggered,
        reason,
    )


@dataclass(frozen=True)
class Alert:
    check: Check
    acknowledged: bool = False


@dataclass(frozen=True)
class Alerts:
    records: tuple[Alert, ...] = ()

    def record(self, check: Check) -> "Alerts":
        if check.triggered is not True or any(
            a.check.identity == check.identity for a in self.records
        ):
            return self
        if len(self.records) >= MAX_ALERTS:
            raise QuestionError(
                "Alert history is full. This trigger was not stored. Reset monitoring to start a new history."
            )
        return Alerts((*self.records, Alert(check)))

    def acknowledge(self, check: Check) -> "Alerts":
        return Alerts(
            tuple(
                replace(a, acknowledged=True)
                if a.check.identity == check.identity
                else a
                for a in self.records
            )
        )
