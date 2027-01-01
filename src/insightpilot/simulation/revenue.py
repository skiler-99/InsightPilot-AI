"""Uniform effective price and volume changes applied to verified source revenue."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext

from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.database.local import execute
from insightpilot.semantic.catalog import Catalog


@dataclass(frozen=True)
class Scenario:
    measure: int
    rows: int
    excluded: int
    dates: tuple[date, date] | None
    undated: int
    price: Decimal
    volume: Decimal
    factor: Decimal
    baseline: Decimal
    value: Decimal
    change: Decimal
    percent: Decimal | None


def _rate(value: str | int | Decimal) -> Decimal:
    if type(value) not in (str, int, Decimal) or (
        isinstance(value, int) and abs(value) > 500
    ):
        raise QuestionError("Use a plain decimal percentage between −100 and +500.")
    if isinstance(value, str) and (
        len(value) > 8 or not re.fullmatch(r"[+-]?[0-9]{1,3}(?:\.[0-9]{1,2})?", value)
    ):
        raise QuestionError(
            "Use a percentage with up to two decimal places, such as -5.25."
        )
    rate = Decimal(value)
    if not rate.is_finite() or not -100 <= rate <= 500 or rate.as_tuple().exponent < -2:
        raise QuestionError("Use −100 to +500 percent with up to two decimal places.")
    return rate


def simulate(
    catalog: Catalog, price: str | int | Decimal, volume: str | int | Decimal
) -> Scenario:
    price, volume = _rate(price), _rate(volume)
    plan = catalog.plan(Intent(Action.REVENUE))
    total = execute(catalog, plan).total
    if total.value is None:
        raise QuestionError(
            "No valid historical revenue. Check the mapping, interpretation or filters."
        )
    span = None
    undated = total.rows
    try:
        date_plan = catalog.plan(Intent(Action.REVENUE, Group.MONTH))
    except QuestionError:
        # Dates describe the scope only. The total includes all filtered rows.
        date_plan = None
    if date_plan is not None:
        dates = catalog.dimension(date_plan).dropna()
        undated -= len(dates)
        if not dates.empty:
            span = (dates.min(), dates.max())
    with localcontext() as context:
        context.prec = 80
        factor = (1 + price / 100) * (1 + volume / 100)
        value = total.value * factor
        change = value - total.value
        percent = (factor - 1) * 100 if total.value > 0 else None
    return Scenario(
        plan.measure,
        total.rows,
        total.rows - total.valid,
        span,
        undated,
        price,
        volume,
        factor,
        total.value,
        value,
        change,
        percent,
    )
