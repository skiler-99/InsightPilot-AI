"""Recognize safe business vocabulary and bind explicit conditions before inference."""

import re
from dataclasses import dataclass

from .intent import (
    _MONTHS,
    _RANGE,
    MAX_RANK,
    Condition,
    Field,
    Group,
    Operator,
    QuestionError,
    Sort,
    comparison_filter,
    year_condition,
)

# Only domain words, public demo aliases and validated short numbers are eligible.
# This vocabulary is compositional. It contains no question/answer pairs.
_ALIASES = {
    Group.REGION: ("north", "south", "east", "west"),
    Group.CATEGORY: ("office", "home", "travel"),
    Group.CHANNEL: ("online", "retail"),
}
_DIMENSIONS = {
    Group.REGION: "region regions territory territories area areas zone zones regional geography geographical geographic",
    Group.CATEGORY: "category categories",
    Group.CHANNEL: "channel channels",
    Group.MONTH: "month months monthly",
}
_MEASURES = {
    "revenue": "sales revenue money turnover sell sold",
    "units": "units quantity quantities items",
    "orders": "orders",
    "rows": "row rows records record",
}
_NUMBERS = "zero one two three four five six seven eight nine ten".split()
_UP = set(
    "top most best highest strongest leading maximum largest greatest more biggest leader leads zyada jyada".split()
)
_DOWN = set(
    "bottom least worst lowest weakest smallest minimum fewest less kam".split()
)
_AVERAGE = set("average mean avg".split())
_VOCAB = (
    frozenset(
        """
a an and the of at by in from into on during to for each per all across among between
how much many what which can could would you please show give me tell list display provide
calculate compute get find identify return report share break down split rank sort ranked
ranking order ordered according their descending ascending high low first last place
contributed contribution contribute contributions contributes brought bring generate generated
made make did does is are was were had has have do we our us figures figure amount amounts
product products terms performed perform performance based with using value values total
sum combined number count distinct unique compare versus vs against comparison separately
monthly individually grouped group summarize summary overall totals breakdown placed
where date over above greater than less below under after before equals more
ka ki ke se mein me aur karo sabse kis aaya aya kitna kitni hai hain thi tha mujhe
hisab hisaab dikhao batao wala wale kaun sab kam zyada jyada bechi raha deti diya
earned earn delivered produced took lead drives recorded responsible bring brings
shows comes stands out grossing resulted received made returned represented accounted
won fetched sell generate produced highest lowest receiving generating obtain show
tell report give figure view want need find regional wise monthly individually sorted
""".split()
    )
    | _UP
    | _DOWN
    | _AVERAGE
    | set(_NUMBERS)
    | set(_MONTHS)
    | {
        word
        for words in (*_DIMENSIONS.values(), *_MEASURES.values())
        for word in words.split()
    }
    | {v for names in _ALIASES.values() for v in names}
)


@dataclass(frozen=True)
class Request:
    wording: str
    conditions: tuple[Condition, ...]
    measures: frozenset[str]
    dimensions: frozenset[Group]
    direction: Sort
    limit: int
    average: bool
    extreme: str | None

    @property
    def refs(self) -> str:
        return "+".join(f"f{i}" for i in range(len(self.conditions))) or "none"


def _reject():
    raise QuestionError(
        "Use one sample metric and named filters. Remove private details, unsupported fields and extra conditions."
    )


def _constraints(text: str):
    conditions = []

    def threshold(match):
        item = comparison_filter(match[0])
        if item is None:
            _reject()
        conditions.append(item)
        return " "

    text = re.sub(rf"\b{_RANGE}\b", threshold, text)

    def period(match):
        month, year = match.groups()
        if month and not year:
            raise QuestionError("Include a four-digit year with the month.")
        conditions.append(
            Condition(Group.MONTH, f"{year}-{_MONTHS.index(month) + 1:02d}")
        )
        return " "

    text = re.sub(r"\b(" + "|".join(_MONTHS) + r")(?: ([0-9]{4}))?\b", period, text)

    def year(match):
        conditions.append(year_condition(match[1]))
        return " "

    text = re.sub(r"\b(?:in|during|for) ([0-9]{4})\b", year, text)
    if re.search(
        r"\b(above|below|over|under|after|before|between|equals|than|date)\b", text
    ):
        _reject()
    words = text.split()
    for group, aliases in _ALIASES.items():
        values = [word for word in words if word in aliases]
        if not values:
            continue
        if len(values) > 1:
            if len(values) != len(set(values)) or not re.search(
                r"\b(?:and|aur|versus|vs|against)\b", text
            ):
                _reject()
            if not re.search(r"\b(?:compare|comparison|vs|versus|against)\b", text):
                raise QuestionError(
                    "For a comparison name the values and say compare. For a combined total use a named list."
                )
        conditions.append(
            Condition(
                group,
                values[0],
                Operator.IN if len(values) > 1 else Operator.EQ,
                tuple(values[1:]),
            )
        )
    if len(conditions) > 2 or len(
        {c.group if c.group is not Group.MONTH else Field.DATE for c in conditions}
    ) != len(conditions):
        raise QuestionError(
            "Use up to two different filter fields. Combine repeated conditions into one range."
        )
    return tuple(conditions), text


def inspect_question(question: str) -> Request:
    if type(question) is not str or len(question) > 160 or not question.isascii():
        _reject()
    text = " ".join(question.lower().split())
    if not re.fullmatch(r"[a-z0-9 ,]+(?:[.-][0-9]+[a-z0-9 ,]*)*[?.]?", text):
        _reject()
    punctuation = text[-1] if text[-1] in "?." else ""
    text = text.rstrip("?.")
    if "," in text and not re.match(
        r"^across all (?:regions|categories|channels), ", text
    ):
        _reject()
    plain = text.replace(",", "")
    tokens = plain.split()
    if not 2 <= len(tokens) <= 32 or any(
        t not in _VOCAB
        and not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,2}|-[0-9]{2}-[0-9]{2})?", t)
        for t in tokens
    ):
        _reject()
    if tokens[-1] in {
        "and",
        "or",
        "in",
        "for",
        "with",
        "where",
        "than",
        "by",
        "versus",
        "between",
        "against",
        "aur",
    }:
        _reject()
    if "order" in tokens and not {"ascending", "descending"}.intersection(tokens):
        raise QuestionError("Choose distinct orders or source row count.")
    conditions, remaining = _constraints(plain)
    sizes = re.findall(
        r"\b(?:top|bottom|first|last|weakest|strongest|highest|lowest) ([a-z0-9]+)\b|\b([a-z0-9]+) (?:weakest|strongest|highest|lowest)\b",
        remaining,
    )
    nums = [t for t in remaining.split() if t.isdigit() or t in _NUMBERS]
    n = None
    if nums:
        if len(nums) != 1 or not any(nums[0] in pair for pair in sizes):
            _reject()
        n = int(nums[0]) if nums[0].isdigit() else _NUMBERS.index(nums[0])
        if not 1 <= n <= MAX_RANK:
            raise QuestionError("Choose a ranking size from 1 to 20.")
    if re.search(r"[0-9.-]", re.sub(r"\b[0-9]{1,2}\b", "", remaining)):
        _reject()
    words = set(remaining.split())
    measures = {
        k for k, terms in _MEASURES.items() if words.intersection(terms.split())
    }
    if (
        "units" in measures
        and "sold" in words
        and not words.intersection({"sales", "revenue", "money"})
    ):
        measures.discard("revenue")
    if "per row" in remaining and words & _AVERAGE:
        measures.discard("rows")
    if "orders" in measures and not words & {"distinct", "unique"}:
        raise QuestionError("Choose distinct orders or source row count.")
    if len(measures) != 1:
        raise QuestionError(
            "Specify one metric such as revenue, units, row count or distinct orders."
        )
    if "count" in words and not measures.intersection({"rows", "orders"}):
        raise QuestionError("Choose source row count or distinct order count.")
    if "orders" not in measures and words & {"distinct", "unique"}:
        _reject()
    dimensions = {
        g for g, terms in _DIMENSIONS.items() if words.intersection(terms.split())
    }
    if "across all" in remaining and not words & {"by", "each", "rank"}:
        if len(dimensions) > 1:
            _reject()
        dimensions.clear()
    for c in conditions:
        if c.group in _ALIASES:
            for value in c.values:
                if any(
                    re.search(
                        rf"\b{value} (?:{'|'.join(_DIMENSIONS[g].split())})\b",
                        remaining,
                    )
                    for g in _ALIASES
                    if g is not c.group
                ):
                    _reject()
        if c.op is Operator.EQ:
            dimensions.discard(c.group)
        elif c.op is Operator.IN:
            dimensions.add(c.group)
    if len(dimensions) > 2 or ("compare" in words and not dimensions):
        _reject()
    if (
        words & {"where", "in", "for", "from", "during", "mein", "with"}
        and not conditions
        and not dimensions
        and not words & {"brought", "bring", "brings"}
    ):
        _reject()
    if words & {"first", "last", "share"}:
        _reject()
    up = bool(words & _UP)
    down = bool(words & _DOWN)
    if (
        (up and (down or "ascending" in words))
        or (down and "descending" in words)
        or {"ascending", "descending"} <= words
    ):
        _reject()
    direction = Sort.LABEL
    extreme = None
    if dimensions and (
        up
        or down
        or words & {"rank", "ranked", "ranking", "sort", "ascending", "descending"}
    ):
        direction = Sort.ASC if down or "ascending" in words else Sort.DESC
        n = n or (1 if up or down else MAX_RANK)
    elif up or down or n:
        if n or words & {"top", "bottom", "best", "worst"}:
            raise QuestionError("Name a dimension to rank.")
        extreme = "max" if up else "min"
    if (words & _AVERAGE and (extreme or "sum" in words)) or (
        words & _AVERAGE and measures & {"rows", "orders"}
    ):
        _reject()
    # Reconstruct from checked tokens. No incidental casing, whitespace or private labels.
    cleaned = " ".join(
        w.title() if w in _MONTHS or any(w in a for a in _ALIASES.values()) else w
        for w in text.split()
    )
    return Request(
        cleaned[:1].upper() + cleaned[1:] + punctuation,
        conditions,
        frozenset(measures),
        frozenset(dimensions),
        direction,
        n or 0,
        bool(words & _AVERAGE),
        extreme,
    )
