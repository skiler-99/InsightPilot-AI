"""Grounded follow-ups, explanations and chart choices over executed plans."""

import re
from decimal import Decimal, localcontext
from enum import StrEnum
from fractions import Fraction

from insightpilot.ai.intent import (
    _DIM,
    Action,
    Condition,
    Group,
    Intent,
    Operator,
    QuestionError,
    Sort,
    _group,
    recognize,
)
from insightpilot.database.local import Answer
from insightpilot.semantic.catalog import Plan


class Chart(StrEnum):
    KPI = "KPI"
    RANK = "Ranked bars"
    BAR = "Comparison bars"
    TREND = "Monthly trend"
    GROUPED = "Grouped bars"
    TABLE = "Table"


def recommend(intent: Intent) -> Chart:
    if not intent.groups:
        return Chart.KPI
    if intent.action is Action.COMPARE:
        return Chart.TABLE
    if intent.limit:
        return Chart.RANK
    if intent.secondary is not Group.NONE:
        return Chart.GROUPED
    return Chart.TREND if intent.group is Group.MONTH else Chart.BAR


def _number(value) -> str:
    with localcontext() as ctx:
        ctx.prec = 50
        if isinstance(value, Fraction):
            value = Decimal(value.numerator) / value.denominator
        if isinstance(value, Decimal) and value.as_tuple().exponent < -6:
            return f"approximately {value:,.6f}"
        return f"{value:,}"


def _share(intent, answer):
    first = answer.groups[0]
    total = answer.total.value
    if (
        intent.action not in (Action.REVENUE, Action.UNITS, Action.ROWS)
        or total is None
        or total <= 0
        or not 0 <= first.value <= total
    ):
        return None
    percent = Fraction(first.value) * 100 / Fraction(total)
    with localcontext() as ctx:
        ctx.prec = 48
        return f"{Decimal(percent.numerator) / percent.denominator:.2f}%"


def explanation(plan: Plan, answer: Answer) -> str:
    total = answer.total.value
    intent = plan.intent
    if total is None:
        return "No eligible values. Check the selected fields and filters."
    if intent.limit and answer.groups:
        first = answer.groups[0]
        label = " / ".join(v for v in (first.label, first.secondary) if v is not None)
        order = "highest" if intent.sort is Sort.DESC else "lowest"
        tie = " (tied)" if answer.first_tied else ""
        result = f"{label} has the {order} {intent.action.value}{tie} at {_number(first.value)}."
        share = _share(intent, answer)
        if share:
            result += f" This is approximately {share} of {_number(total)} across all eligible groups before the ranking limit."
        return result
    if intent.action is Action.COMPARE:
        return "The comparison keeps the first occurrence of each exact source row."
    # A ranking may intentionally omit selected groups. For full comparisons,
    # check each requested dimension before describing a pairwise difference.
    if not intent.limit:
        for item, binding in zip(intent.filters, plan.bindings, strict=True):
            if item.op is Operator.IN and item.group in intent.groups:
                labels = {
                    row.label if item.group == intent.group else row.secondary
                    for row in answer.groups
                }
                if len(labels) < len(binding.values):
                    return "Some selected groups have no eligible rows. A missing group is not zero."
    if (
        len(answer.groups) == 2
        and intent.secondary is Group.NONE
        and all(g.value is not None for g in answer.groups)
    ):
        a, b = answer.groups
        with localcontext() as ctx:
            ctx.prec = 48
            difference = b.value - a.value
        sign = "+" if difference > 0 else ""
        return f"{a.label} records {_number(a.value)} and {b.label} records {_number(b.value)}. {b.label} minus {a.label} is {sign}{_number(difference)}."
    return f"{intent.action.value.capitalize()} is {_number(total)} across {answer.total.valid:,} valid source rows."


def _referent(previous: Plan | None, answer: Answer | None):
    if (
        not previous
        or not answer
        or previous.intent.limit != 1
        or len(answer.groups) != 1
        or answer.first_tied
        or previous.secondary is not None
    ):
        raise QuestionError(
            "First ask for a single, untied highest or lowest group. Otherwise name both groups."
        )
    return answer.groups[0].label


def resolve(
    text: str, previous: Plan | None = None, answer: Answer | None = None
) -> tuple[Intent, bool]:
    """Return the intent and whether to reuse a verified result for its share."""
    if type(text) is not str or len(text) > 160:
        raise QuestionError("Use one question of up to 160 characters.")
    wording = " ".join(text.casefold().split()).rstrip("?.!")
    if match := re.fullmatch(
        rf"which ({_DIM}) (?:contributed|generated|sold) (?:the )?(most|least)", wording
    ):
        if not previous or previous.intent.action not in (
            Action.REVENUE,
            Action.UNITS,
            Action.ROWS,
        ):
            raise QuestionError("Ask for one total first, then name a ranking field.")
        return Intent(
            previous.intent.action,
            _group(match[1]),
            filters=previous.intent.filters,
            sort=Sort.DESC if match[2] == "most" else Sort.ASC,
            limit=1,
        ), False
    if re.fullmatch(
        r"what (?:percentage|share) did (?:it|that) contribute|what (?:is|was) its (?:share|percentage)",
        wording,
    ):
        _referent(previous, answer)
        if not _share(previous.intent, answer):
            raise QuestionError(
                "A share requires an additive metric and a positive total with a contribution within that total."
            )
        return previous.intent, True
    if match := re.fullmatch(
        r"compare (?:it|that) (?:with|to|against) ([\w -]+)", wording
    ):
        key = _referent(previous, answer)
        intent = previous.intent
        if intent.group is Group.MONTH or any(
            f.group is intent.group for f in intent.filters
        ):
            raise QuestionError(
                "Name both groups and a fresh metric to change this comparison scope."
            )
        condition = Condition(intent.group, key, Operator.IN, (match[1],))
        return Intent(
            intent.action, intent.group, filters=(*intent.filters, condition)
        ), False
    # The dashboard also accepts symbols in an explicit numeric/date predicate.
    normalized = re.sub(
        r"\b(units|revenue|date)\s*([<>])\s*(?=-?[0-9])",
        lambda m: m[1] + (" above " if m[2] == ">" else " below "),
        wording,
    )
    return recognize(normalized, previous.intent if previous else None), False
