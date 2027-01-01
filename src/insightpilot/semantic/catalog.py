"""Resolve measures on the full schema, then project only the dashboard's current rows."""

import re
from dataclasses import dataclass
from enum import StrEnum

import pandas as pd

from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.analytics import is_identifier
from insightpilot.analytics.explore import Fields


class Role(StrEnum):
    REVENUE = "Revenue"
    UNITS = "Units"
    ORDER = "Order ID"
    DATE = "Date"
    REGION = "Region"
    CATEGORY = "Category"


class Operation(StrEnum):
    SUM = "Sum"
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
    Role.REGION: ("region", "salesregion", "territory"),
    Role.CATEGORY: ("category", "productcategory"),
}
GROUP_ROLES = {
    Group.MONTH: Role.DATE,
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
    if role in (Role.REGION, Role.CATEGORY):
        return list(fields.categories)
    return [
        n
        for n in fields.numbers
        if not is_identifier(n) and not _matches(Role.ORDER, n)
    ]


@dataclass(frozen=True)
class Plan:
    intent: Intent
    operation: Operation
    measure: int | None
    dimension: int | None
    limit: int = MAX_GROUPS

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

    def plan(self, intent: Intent) -> Plan:
        if (
            type(intent) is not Intent
            or type(intent.action) is not Action
            or type(intent.group) is not Group
        ):
            raise QuestionError("Unknown metric or grouping.")
        if any(
            type(k) is not Role or type(v) is not str for k, v in self.mapping.items()
        ):
            raise QuestionError("Unsupported field mapping.")
        metric = METRICS[intent.action]
        measure = self._resolve(metric.role) if metric.role else None
        dimension = (
            self._resolve(GROUP_ROLES[intent.group])
            if intent.group is not Group.NONE
            else None
        )
        return Plan(intent, metric.operation, measure, dimension)

    def validate(self, plan: Plan) -> None:
        if (
            type(plan) is not Plan
            or type(plan.operation) is not Operation
            or type(plan.limit) is not int
            or any(
                v is not None and type(v) is not int
                for v in (plan.measure, plan.dimension)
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
