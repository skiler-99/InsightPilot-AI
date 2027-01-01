"""Calendar-aligned daily revenue from the same filtered, interpreted catalog as Ask Data."""

from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, localcontext

from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.analytics import profile
from insightpilot.database.local import execute
from insightpilot.semantic.catalog import Catalog

MAX_DAYS = 365


@dataclass(frozen=True)
class Day:
    date: date
    rows: int
    valid: int
    revenue: Decimal | None


@dataclass(frozen=True)
class DailyRevenue:
    days: tuple[Day, ...]
    measure: int
    dimension: int
    undated: int
    older: int
    repeats: int

    @property
    def recent(self) -> tuple[Day, ...]:
        for i in range(len(self.days) - 1, -1, -1):
            if self.days[i].revenue is None:
                return self.days[i + 1 :]
        return self.days


def daily_revenue(catalog: Catalog) -> DailyRevenue:
    if catalog.current.empty:
        raise QuestionError("No observations. Load data or widen the filters.")
    measure = catalog.plan(Intent(Action.REVENUE))
    calendar = catalog.plan(Intent(Action.REVENUE, Group.MONTH))
    dates = catalog.dimension(calendar)
    observed = dates.dropna()
    if observed.empty:
        raise QuestionError(
            "No usable dates. Check the date mapping and interpretation."
        )
    last = observed.max().toordinal()
    first = max(observed.min().toordinal(), last - MAX_DAYS + 1)
    mask = dates.ge(date.fromordinal(first))
    scope = replace(catalog, current=catalog.current.loc[mask])
    # Enforce the existing numeric precision budget and reconcile all dated rows.
    total = execute(scope, measure).total
    size = last - first + 1
    rows = [0] * size
    valid = [0] * size
    amounts = [Decimal(0)] * size
    with localcontext() as context:
        context.prec = 80
        for day, amount in zip(dates[mask], scope.measure(measure), strict=True):
            i = day.toordinal() - first
            rows[i] += 1
            if amount is not None:
                amounts[i] += amount
                valid[i] += 1
        if sum(valid) != total.valid or sum(amounts) != (total.value or 0):
            raise QuestionError(
                "Daily revenue could not be reconciled. Check the input."
            )
    return DailyRevenue(
        tuple(
            Day(
                date.fromordinal(first + i),
                rows[i],
                valid[i],
                amounts[i] if valid[i] else None,
            )
            for i in range(size)
        ),
        measure.measure,
        calendar.dimension,
        len(dates) - len(observed),
        len(observed) - len(scope.current),
        profile(scope.current).duplicate_rows,
    )
