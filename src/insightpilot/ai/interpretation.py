"""Opt-in local interpretation of reviewed synthetic wording only."""

import json

from insightpilot.semantic.catalog import Catalog, Plan

from .intent import MAX_RANK, Action, Group, Intent, QuestionError, Sort
from .language import Request, inspect_question
from .providers import (
    Engine,
    Inference,
    InvalidReply,
    PolicyError,
    Provider,
    Source,
    _decode,
    local_enabled,
)

MODEL = "qwen2.5-coder:3b"
# Examples retained for regression and discovery. Eligibility never consults this list.
SAMPLE_QUESTIONS = (
    "Which territory brought in the most sales?",
    "List the two weakest product categories by revenue.",
    "How much did we sell in the North region?",
    "Give me the monthly sales figures for the South region.",
    "What was the mean number of units sold per row?",
    "Across all regions, how many unique orders were placed?",
)

_ACTIONS = {
    ("revenue", "sum"): Action.REVENUE,
    ("revenue", "avg"): Action.MEAN,
    ("revenue", "min"): Action.MIN,
    ("revenue", "max"): Action.MAX,
    ("units", "sum"): Action.UNITS,
    ("units", "avg"): Action.AVG_UNITS,
    ("units", "min"): Action.MIN_UNITS,
    ("units", "max"): Action.MAX_UNITS,
    ("rows", "count"): Action.ROWS,
    ("orders", "distinct_count"): Action.ORDERS,
}

_CHOICES = {
    "metric": ("revenue", "units", "rows", "orders"),
    "aggregation": ("sum", "avg", "min", "max", "count", "distinct_count"),
    "dimension": tuple(g.value for g in Group),
    "secondary": tuple(g.value for g in Group),
    "sort": ("none", "asc", "desc"),
    "clarify": ("no", "metric", "group", "filter"),
    "chart": ("auto", "kpi", "bar", "trend", "grouped"),
}


def approved_question(text: str) -> str | None:
    try:
        return inspect_question(text).wording
    except QuestionError:
        return None


def local_preview(provider: Provider, origin: Source, text: str) -> bytes:
    if (
        origin is not Source.SAMPLE
        or provider.engine is not Engine.LOCAL
        or provider.model != MODEL
        or not local_enabled()
    ):
        raise PolicyError(
            "Choose the built-in sample and confirm local-only Qwen first."
        )
    try:
        request = inspect_question(text)
    except QuestionError:
        raise PolicyError(
            "Use one synthetic business question without private details or unsupported conditions."
        ) from None
    properties = {k: {"type": "string", "enum": list(v)} for k, v in _CHOICES.items()}
    properties["filters"] = {"type": "string", "enum": [request.refs]}
    # Explicit cardinality, selected values and date bounds are owned locally.
    # Leave the model the metric, aggregation, grouping IDs and ranking direction.
    properties["limit"] = {"type": "integer", "enum": [request.limit]}
    # A single selected member cannot be the requested comparison axis.
    fixed = {item.group for item in request.conditions if len(item.values) == 1}
    dimensions = [g.value for g in Group if g is not Group.NONE and g not in fixed]
    properties["dimension"]["enum"] = dimensions if request.dimensions else ["none"]
    properties["secondary"]["enum"] = (
        dimensions if len(request.dimensions) > 1 else ["none"]
    )
    properties["sort"]["enum"] = ["asc", "desc"] if request.limit else ["none"]
    if request.limit:
        # Rankings operate on aggregate totals, averages or counts, never row extrema.
        properties["aggregation"]["enum"] = ["sum", "avg", "count", "distinct_count"]
    # Expose no source names or data. Explicit literals are immutable local slots.
    slots = ", ".join(
        f"f{i}={c.group.value} {c.op.value}" for i, c in enumerate(request.conditions)
    )
    prompt = (
        "Translate one synthetic English or Hinglish business question to JSON. "
        "Sales, money generated and turnover mean revenue. Sold units use units. "
        "Use sum for sales totals or group contributions, avg for mean per row, "
        "distinct_count for unique orders, count for rows. "
        "Territory or area means region. Product category means category. "
        "Dimension and secondary are grouping fields in the order asked. "
        "Group comparisons on the IN filter field. Monthly means group by month. "
        "Most, best, strongest, more, rank or sabse zyada use desc. Weakest or least use asc. "
        "For ranks use sum unless asked for a mean or count. "
        "Use clarify no unless unclear. Chart auto is allowed. "
        "Keep the supplied filter IDs. Filters: "
        + (slots or "none")
        + ". Question: "
        + request.wording
    )
    return json.dumps(
        {
            "model": MODEL,
            "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "format": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
                "additionalProperties": False,
            },
            "options": {"temperature": 0, "num_predict": 192},
        },
        separators=(",", ":"),
    ).encode()


def _parse(reply: dict, request: Request) -> Intent:
    try:
        message = reply["message"]
        if (
            reply.get("done") is not True
            or reply.get("done_reason", "stop") != "stop"
            or type(message) is not dict
            or message.get("tool_calls")
            or reply.get("tool_calls")
            or message.get("role", "assistant") != "assistant"
        ):
            raise ValueError
        content = message["content"]
        if type(content) is not str or len(content) > 512:
            raise ValueError
        obj = _decode(content)
        # Older structured adapters can only express an optional single region.
        if set(obj) == {
            "metric",
            "aggregation",
            "dimension",
            "filter_region",
            "limit",
            "sort",
        }:
            conditions = request.conditions
            if conditions and (
                len(conditions) != 1
                or conditions[0].group is not Group.REGION
                or len(conditions[0].values) != 1
            ):
                raise ValueError
            if obj.pop("filter_region") != (
                conditions[0].value if conditions else "none"
            ):
                raise ValueError
            obj.update(
                secondary="none", filters=request.refs, clarify="no", chart="auto"
            )
        if set(obj) != set(_CHOICES) | {"limit", "filters"} or any(
            type(obj[k]) is not str or obj[k] not in v for k, v in _CHOICES.items()
        ):
            raise ValueError
        n = obj["limit"]
        if (
            type(n) is not int
            or not 0 <= n <= MAX_RANK
            or obj["filters"] != request.refs
        ):
            raise ValueError
        if obj["clarify"] != "no":
            raise QuestionError(
                "The proposal is unclear. Specify the metric, group and filters explicitly."
            )
        action = _ACTIONS[obj["metric"], obj["aggregation"]]
        primary, secondary = Group(obj["dimension"]), Group(obj["secondary"])
        sort = {"asc": Sort.ASC, "desc": Sort.DESC, "none": Sort.LABEL}[obj["sort"]]
        intent = Intent(action, primary, secondary, request.conditions, sort, n or None)
        if (
            obj["metric"] not in request.measures
            or set(intent.groups) != request.dimensions
            or len(intent.groups) != len(request.dimensions)
            or (secondary is not Group.NONE and primary is Group.NONE)
            or n != request.limit
            or sort is not request.direction
            or (obj["aggregation"] == "avg") != request.average
            or (obj["aggregation"] if obj["aggregation"] in ("min", "max") else None)
            != request.extreme
        ):
            raise ValueError
        return intent
    except QuestionError:
        raise
    except (TypeError, KeyError, ValueError, AttributeError, InvalidReply):
        raise InvalidReply(
            "The proposed plan conflicts with the question or schema. Try an explicit offline breakdown."
        ) from None


def interpret_sample(
    catalog: Catalog,
    provider: Provider,
    origin: Source,
    text: str,
    *,
    confirmed: bytes,
    inference: Inference,
) -> Plan:
    """Propose only. A separate action must confirm before running SQL."""
    body = local_preview(provider, origin, text)
    if type(confirmed) is not bytes or confirmed != body:
        raise PolicyError("Review and approve this exact synthetic question first.")
    reply = inference.chat(MODEL, body)
    intent = _parse(reply, inspect_question(text))
    try:
        return catalog.plan(intent)
    except QuestionError:
        raise QuestionError(
            "Check the proposed fields, filter values and dates against the current sample."
        ) from None
