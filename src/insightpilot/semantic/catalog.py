"""Resolve measures on the full schema, then project only the dashboard's current rows."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

import pandas as pd

from insightpilot.ai.intent import (
    _DATE,
    _NUMBER,
    MAX_RANK,
    Action,
    Condition,
    Field,
    Group,
    Intent,
    Operator,
    QuestionError,
    Sort,
)
from insightpilot.analytics import is_identifier
from insightpilot.analytics.explore import Fields


class Role(StrEnum):
    REVENUE = "Revenue"
    UNITS = "Units"
    ORDER = "Order ID"
    DATE = "Date"
    REGION = "Region"
    CATEGORY = "Category"
    CHANNEL = "Channel"


class Operation(StrEnum):
    SUM = "Sum"
    MIN = "Minimum"
    MAX = "Maximum"
    MEAN = "Mean"
    DISTINCT = "Distinct count"
    ROWS = "Row count"


@dataclass(frozen=True)
class Metric:
    role: Role | None
    operation: Operation
    unit: str
    definition: str


METRICS = {
    Action.MIN: Metric(
        Role.REVENUE,
        Operation.MIN,
        "Currency unspecified",
        "Minimum finite revenue on one source row.",
    ),
    Action.MAX: Metric(
        Role.REVENUE,
        Operation.MAX,
        "Currency unspecified",
        "Maximum finite revenue on one source row.",
    ),
    Action.MIN_UNITS: Metric(
        Role.UNITS, Operation.MIN, "Units", "Minimum finite units on one source row."
    ),
    Action.MAX_UNITS: Metric(
        Role.UNITS, Operation.MAX, "Units", "Maximum finite units on one source row."
    ),
    Action.AVG_UNITS: Metric(
        Role.UNITS, Operation.MEAN, "Units", "Mean units per finite source row."
    ),
    Action.REVENUE: Metric(
        Role.REVENUE,
        Operation.SUM,
        "Currency unspecified",
        "Sum of finite revenue values across source rows.",
    ),
    Action.COMPARE: Metric(
        Role.REVENUE,
        Operation.SUM,
        "Currency unspecified",
        "Compare all revenue with the sum keeping only the first occurrence of each exact source row.",
    ),
    Action.MEAN: Metric(
        Role.REVENUE,
        Operation.MEAN,
        "Currency unspecified",
        "Revenue sum divided by rows with finite revenue, including zeros.",
    ),
    Action.UNITS: Metric(
        Role.UNITS,
        Operation.SUM,
        "Units",
        "Sum of finite unit values across source rows.",
    ),
    Action.ROWS: Metric(
        None,
        Operation.ROWS,
        "Rows",
        "Count source rows, including repeats and missing measures.",
    ),
    Action.ORDERS: Metric(
        Role.ORDER,
        Operation.DISTINCT,
        "Distinct IDs",
        "Count distinct non-missing order identifiers by type and value. Group counts need not add to the overall count.",
    ),
}
ALIASES = {
    Role.REVENUE: ("revenue", "sales", "totalrevenue", "salesamount", "netsales"),
    Role.UNITS: ("units", "unitssold", "quantity", "qty"),
    Role.ORDER: ("orderid", "ordernumber", "orderno"),
    Role.DATE: ("date", "orderdate", "transactiondate", "salesdate"),
    Role.CHANNEL: ("channel", "saleschannel"),
    Role.REGION: ("region", "salesregion", "territory"),
    Role.CATEGORY: ("category", "productcategory"),
}
GROUP_ROLES = {
    Group.MONTH: Role.DATE,
    Group.CHANNEL: Role.CHANNEL,
    Group.REGION: Role.REGION,
    Group.CATEGORY: Role.CATEGORY,
}
MAX_GROUPS = 120


def _matches(role: Role, name: str) -> bool:
    return re.sub(r"[\W_]+", "", name.casefold()) in ALIASES[role]


def eligible(frame: pd.DataFrame, fields: Fields, role: Role) -> list[str]:
    if role is Role.ORDER:
        return [n for n in frame if is_identifier(n) or _matches(role, n)]
    if role is Role.DATE:
        return list(fields.dates)
    if role in (Role.REGION, Role.CATEGORY, Role.CHANNEL):
        return list(fields.categories)
    return [
        n
        for n in fields.numbers
        if not is_identifier(n) and not _matches(Role.ORDER, n)
    ]


FILTER_ROLES = {
    Field.DATE: Role.DATE,
    Field.REVENUE: Role.REVENUE,
    Field.UNITS: Role.UNITS,
}


@dataclass(frozen=True)
class Binding:
    column: int
    op: Operator
    values: tuple[str | Decimal | date, ...]


@dataclass(frozen=True)
class Plan:
    intent: Intent
    operation: Operation
    measure: int | None
    dimension: int | None
    limit: int = MAX_GROUPS
    secondary: int | None = None
    bindings: tuple[Binding, ...] = ()

    @property
    def metric(self) -> Metric:
        return METRICS[self.intent.action]


@dataclass
class Catalog:
    source: pd.DataFrame
    current: pd.DataFrame
    fields: Fields
    mapping: dict[Role, str]

    def _resolve(self, role: Role) -> int:
        choices = eligible(self.source, self.fields, role)
        if role in self.mapping:
            name = self.mapping[role]
            if name not in choices:
                raise QuestionError(
                    f"Invalid {role.value} mapping. Choose a compatible column."
                )
        else:
            matched = [n for n in self.source if _matches(role, n)]
            if len(matched) > 1:
                raise QuestionError(
                    f"Several columns match {role.value}. Choose one in Field mapping."
                )
            if not matched or matched[0] not in choices:
                raise QuestionError(
                    f"{role.value} is unavailable. Check for empty values, confirm text interpretation or use Field mapping."
                )
            name = matched[0]
        return int(self.source.columns.get_loc(name))

    def _bind(self, item: Condition) -> Binding:
        if (
            type(item) is not Condition
            or type(item.group) not in (Field, Group)
            or item.group is Group.NONE
            or type(item.op) is not Operator
            or type(item.extra) is not tuple
            or len(item.extra) > 4
            or any(type(v) is not str or not 1 <= len(v) <= 120 for v in item.values)
        ):
            raise QuestionError("Invalid question filter.")
        op = item.op
        count = len(item.values)
        if (op is Operator.IN and count < 2) or (
            op is not Operator.IN and count != (2 if op is Operator.BETWEEN else 1)
        ):
            raise QuestionError("Check the number of filter values.")
        if type(item.group) is Group:
            if op not in (Operator.EQ, Operator.IN):
                raise QuestionError("Select one or more labels for a category filter.")
            column = self._resolve(GROUP_ROLES[item.group])
            labels = self.labels(item.group, column, self.source).dropna().unique()
            values = []
            for text in item.values:
                matches = [v for v in labels if v.casefold() == text.casefold()]
                if len(matches) != 1 or matches[0] in values:
                    raise QuestionError(
                        "Unknown or ambiguous filter value. Check the field and spelling in the sidebar."
                    )
                values.append(matches[0])
            return Binding(column, op, tuple(values))
        if op is Operator.IN:
            raise QuestionError("Use a single threshold or inclusive range.")
        column = self._resolve(FILTER_ROLES[item.group])
        is_date = item.group is Field.DATE
        if not all(re.fullmatch(_DATE if is_date else _NUMBER, v) for v in item.values):
            raise QuestionError(
                "Use ISO dates or plain numbers with up to nine integer and six fractional digits."
            )
        try:
            values = tuple(
                date.fromisoformat(v) if is_date else Decimal(v) for v in item.values
            )
        except ValueError:
            raise QuestionError("Check the calendar dates. Use YYYY-MM-DD.") from None
        if op is Operator.BETWEEN and values[0] > values[1]:
            raise QuestionError("Put the lower endpoint first for an inclusive range.")
        return Binding(column, op, values)

    def plan(self, intent: Intent) -> Plan:
        if (
            type(intent) is not Intent
            or type(intent.action) is not Action
            or type(intent.group) is not Group
            or type(intent.secondary) is not Group
            or type(intent.sort) is not Sort
            or type(intent.filters) is not tuple
        ):
            raise QuestionError("Unknown metric or grouping.")
        if any(
            type(k) is not Role or type(v) is not str for k, v in self.mapping.items()
        ):
            raise QuestionError("Unsupported field mapping.")
        if intent.secondary is not Group.NONE and (
            intent.group is Group.NONE or intent.secondary is intent.group
        ):
            raise QuestionError("Choose different grouping fields.")
        if intent.sort is Sort.LABEL:
            if intent.limit is not None:
                raise QuestionError("Choose top or bottom for a ranking.")
        elif (
            not intent.groups
            or type(intent.limit) is not int
            or not 1 <= intent.limit <= MAX_RANK
            or intent.action is Action.COMPARE
        ):
            raise QuestionError(
                "Rank one metric by a dimension, with a limit from 1 to 20."
            )
        if len(intent.filters) > 2:
            raise QuestionError("Use up to two named filters.")
        bindings = tuple(self._bind(item) for item in intent.filters)
        if len({b.column for b in bindings}) != len(bindings):
            raise QuestionError(
                "Use each filter field once. Combine values in a list or range."
            )
        metric = METRICS[intent.action]
        measure = self._resolve(metric.role) if metric.role else None
        dimension = (
            self._resolve(GROUP_ROLES[intent.group])
            if intent.group is not Group.NONE
            else None
        )
        secondary = (
            self._resolve(GROUP_ROLES[intent.secondary])
            if intent.secondary is not Group.NONE
            else None
        )
        if secondary is not None and secondary == dimension:
            raise QuestionError("Map the two grouping fields to different columns.")
        return Plan(
            intent,
            metric.operation,
            measure,
            dimension,
            intent.limit or MAX_GROUPS,
            secondary,
            bindings,
        )

    def labels(self, group: Group, index: int, frame: pd.DataFrame) -> pd.Series:
        name = self.source.columns[index]
        if group is Group.MONTH:
            return (
                self.fields.dates[name]
                .loc[frame.index]
                .map(lambda d: None if pd.isna(d) else d.isoformat()[:7])
            )
        return (
            self.fields.categories[name]
            .loc[frame.index]
            .map(lambda v: None if pd.isna(v) else str(v))
        )

    def filter_series(
        self, item: Condition, binding: Binding, frame: pd.DataFrame
    ) -> pd.Series:
        if type(item.group) is Group:
            return self.labels(item.group, binding.column, frame)
        name = self.source.columns[binding.column]
        fields = self.fields.dates if item.group is Field.DATE else self.fields.numbers
        return fields[name].loc[frame.index]

    def filtered(self, plan: Plan) -> pd.DataFrame:
        """Mirror the bound SQL predicates for source-quality evidence only."""
        frame = self.current
        for item, binding in zip(plan.intent.filters, plan.bindings, strict=True):
            series = self.filter_series(item, binding, frame)
            first = binding.values[0]
            if binding.op is Operator.GT:
                mask = series.gt(first)
            elif binding.op is Operator.LT:
                mask = series.lt(first)
            elif binding.op is Operator.BETWEEN:
                mask = series.between(first, binding.values[1])
            else:
                mask = series.isin(binding.values)
            frame = frame[mask.fillna(False)]
        return frame

    def validate(self, plan: Plan) -> None:
        if (
            type(plan) is not Plan
            or type(plan.operation) is not Operation
            or type(plan.limit) is not int
            or type(plan.bindings) is not tuple
            or any(
                type(b) is not Binding
                or type(b.column) is not int
                or type(b.op) is not Operator
                or type(b.values) is not tuple
                or any(
                    type(v) not in (date, Decimal, str)
                    or (type(v) is Decimal and not v.is_finite())
                    for v in b.values
                )
                for b in plan.bindings
            )
            or any(
                v is not None and type(v) is not int
                for v in (plan.measure, plan.dimension, plan.secondary)
            )
            or plan != self.plan(plan.intent)
        ):
            raise QuestionError(
                "Invalid calculation. Choose a supported question again."
            )

    def measure(self, plan: Plan) -> pd.Series:
        if plan.measure is None:
            return pd.Series(1, index=self.current.index)
        name = self.source.columns[plan.measure]
        if plan.operation is Operation.DISTINCT:
            return self.current[name]
        return self.fields.numbers[name].loc[self.current.index]

    def dimension(self, plan: Plan) -> pd.Series:
        if plan.dimension is None:
            return pd.Series("All rows", index=self.current.index)
        name = self.source.columns[plan.dimension]
        columns = (
            self.fields.dates
            if plan.intent.group is Group.MONTH
            else self.fields.categories
        )
        return columns[name].loc[self.current.index]
