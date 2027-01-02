"""Closed question vocabulary shared by rules and optional providers."""

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from itertools import product


class QuestionError(ValueError):
    """A safe clarification for the user."""


class Action(StrEnum):
    REVENUE = "total revenue"
    MEAN = "average revenue"
    MIN = "minimum revenue"
    MAX = "maximum revenue"
    MIN_UNITS = "minimum units"
    MAX_UNITS = "maximum units"
    AVG_UNITS = "average units"
    ROWS = "row count"
    ORDERS = "distinct orders"
    UNITS = "total units"
    COMPARE = "compare revenue excluding exact duplicates"


class Group(StrEnum):
    NONE = "none"
    MONTH = "month"
    REGION = "region"
    CATEGORY = "category"
    CHANNEL = "channel"


class Sort(StrEnum):
    LABEL = "label"
    ASC = "ascending"
    DESC = "descending"


class Field(StrEnum):
    REVENUE = "revenue"
    UNITS = "units"
    DATE = "date"


class Operator(StrEnum):
    EQ = "="
    IN = "in"
    GT = ">"
    LT = "<"
    BETWEEN = "between"


@dataclass(frozen=True)
class Condition:
    group: Group | Field
    value: str
    op: Operator = Operator.EQ
    extra: tuple[str, ...] = ()

    @property
    def values(self):
        return (self.value, *self.extra)


@dataclass(frozen=True)
class Intent:
    action: Action
    group: Group = Group.NONE
    secondary: Group = Group.NONE
    filters: tuple[Condition, ...] = ()
    sort: Sort = Sort.LABEL
    limit: int | None = None

    @property
    def groups(self):
        return tuple(g for g in (self.group, self.secondary) if g is not Group.NONE)

    @property
    def question(self) -> str:
        suffix = "" if self.group == Group.NONE else " by " + self.group.value
        if self.secondary is not Group.NONE:
            suffix += " and " + self.secondary.value
        if self.sort is not Sort.LABEL:
            suffix += f" · {self.sort.value} · first {self.limit}"
        # Filter values are private and never included in canonical provider text.
        return self.action.value + suffix


def _metric(text: str) -> Action:
    phrases = {
        Action.REVENUE: (
            "revenue",
            "turnover",
            "total turnover",
            "sales revenue",
            "total sales revenue",
            "sum of sales",
            "total revenue",
            "sales",
            "total sales",
            "sum of revenue",
        ),
        Action.MEAN: (
            "avg revenue",
            "avg sales",
            "average revenue",
            "mean revenue",
            "average sales",
        ),
        Action.MIN: (
            "minimum revenue",
            "min revenue",
            "lowest revenue",
            "lowest sales",
            "minimum sales",
        ),
        Action.MAX: (
            "maximum revenue",
            "max revenue",
            "highest revenue",
            "highest sales",
            "maximum sales",
        ),
        Action.MIN_UNITS: ("minimum units", "min units", "lowest units"),
        Action.MAX_UNITS: ("maximum units", "max units", "highest units"),
        Action.AVG_UNITS: ("average units", "avg units", "mean units"),
        Action.ROWS: ("row count", "number of rows", "how many rows", "count rows"),
        Action.ORDERS: (
            "distinct orders",
            "how many distinct orders",
            "unique orders",
            "distinct order ids",
            "count distinct orders",
        ),
        Action.UNITS: (
            "units",
            "quantity",
            "total quantity",
            "total units",
            "units sold",
            "sum of units",
        ),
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
            return action
    raise QuestionError(
        "Name the metric and any filter field, e.g. total revenue for North region. Use the sidebar for other conditions."
    )


_DIM = r"regions?|territor(?:y|ies)|categor(?:y|ies)|channels?|months?"
_VALUE = r"[\w]+(?:[ -][\w]+){0,4}"
MAX_RANK = 20
_MONTHS = "january february march april may june july august september october november december".split()


def _group(word: str) -> Group:
    if word.startswith("territor"):
        return Group.REGION
    if word.startswith("categor"):
        return Group.CATEGORY
    return Group(word.removesuffix("s"))


def year_condition(year: str) -> Condition:
    try:
        first = date(int(year), 1, 1)
    except ValueError:
        raise QuestionError("Use a valid four-digit calendar year.") from None
    return Condition(
        Field.DATE,
        first.isoformat(),
        Operator.BETWEEN,
        (first.replace(month=12, day=31).isoformat(),),
    )


_NUMBER = r"-?[0-9]{1,9}(?:\.[0-9]{1,6})?"
_DATE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
_BOUND = rf"(?:{_DATE}|{_NUMBER})"
_OPERATORS = {
    "above": Operator.GT,
    "greater than": Operator.GT,
    "over": Operator.GT,
    "after": Operator.GT,
    "below": Operator.LT,
    "less than": Operator.LT,
    "under": Operator.LT,
    "before": Operator.LT,
    "equals": Operator.EQ,
    "is": Operator.EQ,
    "on": Operator.EQ,
    "between": Operator.BETWEEN,
}
_RANGE = (
    rf"(revenue|units|date) ({'|'.join(_OPERATORS)}) ({_BOUND})(?: and ({_BOUND}))?"
)


def comparison_filter(text: str) -> Condition | None:
    match = re.fullmatch(_RANGE, text)
    if not match:
        return None
    field, word, lo, hi = match.groups()
    if (word == "between") != bool(hi) or (
        word in ("on", "before", "after") and field != "date"
    ):
        raise QuestionError("Use one threshold or two inclusive bounds for between.")
    return Condition(Field(field), lo, _OPERATORS[word], (hi,) if hi else ())


def _conditions(text: str) -> tuple[Condition, ...]:
    # Split only between clauses, keeping the two ends of a range together.
    parts = iter(text.split(" and "))
    result = []
    for part in parts:
        if " between " in part:
            part += " and " + next(parts, "")
        result.append(_condition(part))
    return tuple(result)


def _condition(text: str) -> Condition:
    if re.fullmatch(r"[0-9]{4}", text):
        return year_condition(text)
    if match := re.fullmatch(rf"({_DIM}) in ({_VALUE}(?:, *{_VALUE}){{1,4}})", text):
        first, *rest = re.split(r", *", match[2])
        return Condition(_group(match[1]), first, Operator.IN, tuple(rest))
    if condition := comparison_filter(text):
        return condition
    # Only translate a full calendar month with an explicit year.
    if text in _MONTHS:
        raise QuestionError(
            "Include a four-digit year with the month, e.g. revenue in January 2026."
        )
    when = re.fullmatch(r"([a-z]+) ([0-9]{4})", text)
    if when and when[1] in _MONTHS:
        return Condition(Group.MONTH, f"{when[2]}-{_MONTHS.index(when[1]) + 1:02d}")
    # A complete named equality is required. No substring or fuzzy matching.
    match = re.fullmatch(rf"({_DIM}) (?:is |equals )?({_VALUE})", text)
    if match:
        name, value = match.groups()
    elif match := re.fullmatch(rf"({_VALUE}) ({_DIM})", text):
        value, name = match.groups()
    else:
        raise QuestionError(
            "Name the field, e.g. for North region, or apply a sidebar filter."
        )
    return Condition(_group(name), value)


def _rank(action, group, secondary, filters, direction, count):
    if group is Group.NONE:
        raise QuestionError("Choose a breakdown first, for example revenue by region.")
    if not 1 <= count <= MAX_RANK:
        raise QuestionError("Choose a whole ranking size from 1 to 20.")
    return Intent(
        action,
        group,
        secondary,
        filters,
        Sort.ASC
        if direction in {"bottom", "lowest", "least", "smallest"}
        else Sort.DESC,
        count,
    )


def recognize(question: str, previous: Intent | None = None) -> Intent:
    """Match complete questions. Schema and literal values are checked by Catalog."""
    if not isinstance(question, str) or len(question) > 160:
        raise QuestionError("Use one short question of at most 160 characters.")
    text = " ".join(question.casefold().split()).rstrip("?.!").strip()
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
    text = re.sub(
        r"^(?:please )?(?:show me |show |give me |tell me |what is |what's )?(?:the )?",
        "",
        text,
    )
    if text in ("orders", "how many orders", "order count"):
        raise QuestionError(
            "Choose row count or distinct orders. Repeated IDs can change the result."
        )
    text = re.sub(r"^now (?:show (?:me )?)?(?:the )?", "", text)
    text = re.sub(r"^(?:break (?:it|that) down |split (?:it|that) )by ", "by ", text)
    if match := re.fullmatch(rf"by ({_DIM})(?: and ({_DIM}))?", text):
        if not previous:
            raise QuestionError("Ask for a metric first, then choose a breakdown.")
        group = _group(match[1])
        second = _group(match[2]) if match[2] else Group.NONE
        if second is Group.NONE and group is Group.MONTH:
            compared = [
                f.group
                for f in previous.filters
                if f.op is Operator.IN
                and f.group in previous.groups
                and f.group is not group
            ]
            if len(compared) == 1:
                second = compared[0]
        return Intent(previous.action, group, second, previous.filters)
    if match := re.fullmatch(
        r"(?:(highest|lowest|largest|smallest)(?: one)?|(top|bottom) ([0-9]{1,3}))",
        text,
    ):
        if not previous:
            raise QuestionError("Ask for a metric first, then choose a breakdown.")
        return _rank(
            previous.action,
            previous.group,
            previous.secondary,
            previous.filters,
            match[1] or match[2],
            int(match[3] or 1),
        )
    if match := re.fullmatch(rf"(?:what about|how about) ({_VALUE})", text):
        if not previous:
            raise QuestionError("Ask for a metric first, then choose a breakdown.")
        groups = previous.groups or tuple(
            f.group for f in previous.filters if type(f.group) is Group
        )
        if len(groups) != 1:
            raise QuestionError("Specify one dimension first, such as by region.")
        remaining = tuple(f for f in previous.filters if f.group is not groups[0])
        return Intent(
            previous.action, filters=(*remaining, Condition(groups[0], match[1]))
        )

    if match := re.fullmatch(
        rf"compare (.+?) (?:by|for) ({_DIM}) in ({_VALUE}(?:, *{_VALUE}){{1,4}})", text
    ):
        condition = _condition(match[2] + " in " + match[3])
        return Intent(_metric(match[1]), _group(match[2]), filters=(condition,))

    # Normalize a named condition between the ranked dimension and its metric.
    middle = re.fullmatch(
        rf"((?:top|bottom) [0-9]{{1,3}} (?:{_DIM})(?: and (?:{_DIM}))?) (?:in|for) (.+?) by (.+)",
        text,
    )
    if middle:
        _metric(middle[3])
        text = f"{middle[1]} by {middle[3]} for {middle[2]}"

    filters = ()
    if not text.startswith(("kis ", "kaun se ")) and (
        match := re.fullmatch(
            rf"({_VALUE}) ({_DIM}) (?:ka|ki|ke|mein|me) (.+?)(?: kitn[ai] (?:hai|tha)| batao)?",
            text,
        )
    ):
        filters = (Condition(_group(match[2]), match[1]),)
        text = match[3]
    else:
        text = re.sub(r" kitn[ai] (?:hai|tha)$", "", text)
        if match := re.fullmatch(
            rf"({_VALUE}) ({_DIM}) (?:ka )?((?:total |average )?(?:sales|revenue|units)(?: by (?:{_DIM})(?: and (?:{_DIM}))?)?)",
            text,
        ):
            filters = (Condition(_group(match[2]), match[1]),)
            text = match[3]
    group = second = Group.NONE
    # Accept breakdowns on either side of a named condition.
    for _ in range(2):
        if group is Group.NONE and (
            match := re.fullmatch(rf"(.+) by ({_DIM})(?: and ({_DIM}))?", text)
        ):
            text = match[1]
            group = _group(match[2])
            second = _group(match[3]) if match[3] else Group.NONE
        if not filters and (
            match := re.fullmatch(r"(.+?) (?:for|in|where) (.+)", text)
        ):
            filters = _conditions(match[2])
            text = match[1]
    if match := re.fullmatch(
        rf"(top|bottom) ([0-9]{{1,3}}) ({_DIM})(?: and ({_DIM}))? by (.+)", text
    ):
        if group is not Group.NONE:
            raise QuestionError("Choose one ranking and its grouping fields.")
        return _rank(
            _metric(match[5]),
            _group(match[3]),
            _group(match[4]) if match[4] else second,
            filters,
            match[1],
            int(match[2]),
        )
    if match := re.fullmatch(
        rf"(?:which |what )?({_DIM}) (?:generated |made |delivered |recorded |had |has |earned |produced |with )?(?:the )?(highest|lowest|most|least|largest|smallest) (.+)",
        text,
    ):
        if group is not Group.NONE:
            raise QuestionError("Choose one grouping for this ranking.")
        return _rank(_metric(match[3]), _group(match[1]), second, filters, match[2], 1)
    if match := re.fullmatch(
        rf"(?:kis|kaun se) ({_DIM}) (?:ka|ki|mein|me) sabse (zyada|jyada|kam) (revenue|sales|units)(?: hai| tha| thi)?",
        text,
    ):
        if group is not Group.NONE:
            raise QuestionError("Choose one grouping for this ranking.")
        return _rank(
            _metric(match[3]),
            _group(match[1]),
            second,
            filters,
            "lowest" if match[2] == "kam" else "highest",
            1,
        )
    if match := re.fullmatch(r"(top|bottom) ([0-9]{1,3}) (.+)", text):
        return _rank(_metric(match[3]), group, second, filters, match[1], int(match[2]))
    return Intent(_metric(text), group, second, filters)
