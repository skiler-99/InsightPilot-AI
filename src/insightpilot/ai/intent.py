"""Closed question vocabulary shared by rules and optional providers."""

from dataclasses import dataclass
from enum import StrEnum
from itertools import product


class QuestionError(ValueError):
    """A safe clarification for the user."""


class Action(StrEnum):
    REVENUE = "total revenue"
    MEAN = "average revenue"
    ROWS = "row count"
    ORDERS = "distinct orders"
    UNITS = "total units"
    COMPARE = "compare revenue excluding exact duplicates"


class Group(StrEnum):
    NONE = "none"
    MONTH = "month"
    REGION = "region"
    CATEGORY = "category"


@dataclass(frozen=True)
class Intent:
    action: Action
    group: Group = Group.NONE

    @property
    def question(self) -> str:
        suffix = "" if self.group == Group.NONE else " by " + self.group.value
        return self.action.value + suffix


def recognize(question: str, previous: Intent | None = None) -> Intent:
    """Accept complete phrases only. No captured user text enters an intent."""
    if not isinstance(question, str) or len(question) > 160:
        raise QuestionError("Use one short question from the supported list.")
    text = " ".join(question.lower().split()).removesuffix("?").strip()
    if "profit" in text:
        raise QuestionError(
            "Profit is unavailable. There is no approved cost and profit definition."
        )
    if text.startswith(("why", "what caused")):
        raise QuestionError(
            "These aggregates cannot establish cause. Try a breakdown by region."
        )
    if text in ("orders", "how many orders", "order count"):
        raise QuestionError(
            "Choose row count or distinct orders. Repeated IDs can change the result."
        )
    group = Group.NONE
    for option in (Group.MONTH, Group.REGION, Group.CATEGORY):
        suffix = "by " + option.value
        if text in (suffix, "break that down " + suffix, "break it down " + suffix):
            if previous is None:
                raise QuestionError("Ask for a metric first, then choose a breakdown.")
            return Intent(previous.action, option)
        if text.endswith(" " + suffix):
            text = text.removesuffix(" " + suffix)
            group = option
            break
    phrases = {
        Action.REVENUE: (
            "revenue",
            "total revenue",
            "sales",
            "total sales",
            "sum of revenue",
        ),
        Action.MEAN: ("average revenue", "mean revenue", "average sales"),
        Action.ROWS: ("row count", "number of rows", "how many rows", "count rows"),
        Action.ORDERS: (
            "distinct orders",
            "how many distinct orders",
            "unique orders",
            "distinct order ids",
            "count distinct orders",
        ),
        Action.UNITS: ("total units", "units sold", "sum of units"),
        Action.COMPARE: (
            "compare revenue excluding exact duplicates",
            "revenue without duplicates",
            "revenue excluding duplicates",
            "revenue excluding exact duplicate rows",
        ),
    }
    for action, alternatives in phrases.items():
        if any(
            text == p + s
            for p, s in product(
                ("", "what is ", "what is the ", "show ", "show me "), alternatives
            )
        ):
            return Intent(action, group)
    raise QuestionError(
        "Choose total or average revenue, total units, row count, distinct orders or revenue without duplicates. Use sidebar filters for conditions."
    )
