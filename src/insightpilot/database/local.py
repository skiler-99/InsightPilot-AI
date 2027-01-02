"""Compile only revalidated plans. SQL sees a small fixed schema, never source names."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from fractions import Fraction
from threading import Timer
from time import monotonic, perf_counter

import duckdb
import pandas as pd
import pyarrow as pa

from insightpilot.ai.intent import Action, Field, Group, Operator, QuestionError, Sort
from insightpilot.ingestion._common import MAX_CELLS, MAX_COLUMNS, MAX_ROWS
from insightpilot.semantic.catalog import MAX_GROUPS, Catalog, Operation, Plan


@dataclass(frozen=True)
class Result:
    label: str | None
    value: int | Decimal | Fraction | None
    valid: int
    rows: int
    unique_sum: Decimal | None
    start: date | None
    end: date | None
    secondary: str | None = None


@dataclass(frozen=True)
class Answer:
    total: Result
    groups: tuple[Result, ...]
    sql: str
    limit: int
    rows: int
    ranked_more: bool = False
    first_tied: bool = False
    query_seconds: float = field(default=0, compare=False, repr=False)


def _first_occurrences(frame: pd.DataFrame) -> list[bool]:
    # Mirror the profiler's typed equality, including a common null marker.
    seen = set()
    flags = []
    for row in frame.itertuples(index=False, name=None):
        key = tuple(None if pd.isna(v) else (type(v), v) for v in row)
        flags.append(key not in seen)
        seen.add(key)
    return flags


def _decimal(values: list, bounds=()) -> pa.Array:
    present = [v for v in values if v is not None] + list(bounds)
    scale = max((max(0, -v.as_tuple().exponent) for v in present), default=0)
    digits = max((max(0, v.adjusted() + 1) for v in present), default=0)
    if scale + digits + len(str(len(present))) > 38:
        raise QuestionError(
            "Exact sum may exceed decimal precision. Reduce the range or precision at source."
        )
    return pa.array(values, type=pa.decimal128(38, scale))


def _project(catalog: Catalog, plan: Plan) -> pa.Table:
    data = catalog.current
    values = catalog.measure(plan).tolist()
    if plan.operation is Operation.DISTINCT:
        codes = {}
        values = [
            None if pd.isna(v) else codes.setdefault((type(v), v), len(codes))
            for v in values
        ]
    numeric = plan.operation in (
        Operation.SUM,
        Operation.MEAN,
        Operation.MIN,
        Operation.MAX,
    )
    columns = {"v": _decimal(values) if numeric else pa.array(values, type=pa.int64())}
    if plan.intent.action is Action.COMPARE:
        columns["first_row"] = pa.array(_first_occurrences(data), type=pa.bool_())
    for i, (group, index) in enumerate(
        zip(plan.intent.groups, (plan.dimension, plan.secondary), strict=False)
    ):
        columns[f"g{i}"] = pa.array(
            catalog.labels(group, index, data), type=pa.string()
        )
        if group is Group.MONTH:
            name = catalog.source.columns[index]
            columns["d"] = pa.array(
                catalog.fields.dates[name].loc[data.index], type=pa.date32()
            )
    for i, (item, binding) in enumerate(
        zip(plan.intent.filters, plan.bindings, strict=True)
    ):
        series = catalog.filter_series(item, binding, data)
        if type(item.group) is Group:
            col = pa.array(series, type=pa.string())
        elif item.group is Field.DATE:
            col = pa.array(series, type=pa.date32())
        else:
            col = _decimal(series.tolist(), binding.values)
        columns[f"f{i}"] = col
    return pa.table(columns)


def _compile(plan: Plan) -> str:
    # No strings supplied by the caller or model are SQL fragments.
    expression = {
        Operation.ROWS: "COUNT(*)",
        Operation.MIN: "MIN(v)",
        Operation.MAX: "MAX(v)",
        Operation.DISTINCT: "COUNT(DISTINCT v)",
        Operation.SUM: "SUM(v)",
        Operation.MEAN: "SUM(v)",  # exact division by COUNT(v) follows locally
    }[plan.operation]
    compare = (
        "SUM(v) FILTER (WHERE first_row)"
        if plan.intent.action is Action.COMPARE
        else "NULL"
    )
    period = "MIN(d), MAX(d)" if Group.MONTH in plan.intent.groups else "NULL, NULL"
    keys = ("g0", "g1")[: len(plan.intent.groups)]
    prefix = "GROUPING(g0) AS overall, g0" if keys else "1 AS overall, NULL"
    prefix += ", g1" if len(keys) == 2 else ", NULL"
    statement = f"SELECT {prefix},\n       {expression} AS result, COUNT(v) AS valid_rows, COUNT(*) AS eligible_rows,\n       {compare} AS without_repeats, {period}\nFROM scoped_rows"
    predicates = []
    for i, binding in enumerate(plan.bindings):
        if binding.op is Operator.IN:
            placeholders = ", ".join("?" for _ in binding.values)
            predicates.append(f"f{i} IN ({placeholders})")
        else:
            suffix = {
                Operator.EQ: "= ?",
                Operator.GT: "> ?",
                Operator.LT: "< ?",
                Operator.BETWEEN: "BETWEEN ? AND ?",
            }[binding.op]
            predicates.append(f"f{i} {suffix}")
    predicates.extend(f"{k} IS NOT NULL" for k in keys)
    if predicates:
        statement += "\nWHERE " + " AND ".join(predicates)
    if keys:
        statement += f"\nGROUP BY GROUPING SETS (({', '.join(keys)}), ())\nORDER BY overall DESC, "
        if plan.intent.sort is not Sort.LABEL and plan.operation is not Operation.MEAN:
            direction = "DESC" if plan.intent.sort is Sort.DESC else "ASC"
            statement += (
                f"CASE WHEN COUNT(v) > 0 THEN {expression} END {direction} NULLS LAST, "
            )
        statement += ", ".join(k + " ASC" for k in keys)
    return statement + "\nLIMIT ?"


def _result(plan: Plan, row: tuple) -> Result:
    _, label, secondary, value, valid, rows, unique, start, end = row
    if not valid and plan.operation is not Operation.ROWS:
        value = None
    elif plan.operation is Operation.MEAN:
        value = Fraction(value) / valid
    return Result(label, value, valid, rows, unique, start, end, secondary)


def _connect():
    db = duckdb.connect(
        ":memory:",
        config={
            "threads": 1,
            "memory_limit": "128MB",
            "max_temp_directory_size": "0B",
            "temp_directory": "",
            "allow_persistent_secrets": False,
            "allow_unsigned_extensions": False,
            "allow_community_extensions": False,
            "autoload_known_extensions": False,
            "autoinstall_known_extensions": False,
            "python_enable_replacements": False,
        },
    )
    # DuckDB can reject temp_directory if external access is disabled first.
    # Finish lockdown before exposing the connection or registering any data.
    try:
        db.execute("SET enable_external_access = false")
        db.execute("SET lock_configuration = true")
        settings = db.execute(
            "SELECT current_setting('temp_directory'), current_setting('max_temp_directory_size'), "
            "current_setting('enable_external_access'), current_setting('lock_configuration')"
        ).fetchall()
        if settings != [("", "0 bytes", False, True)]:
            raise QuestionError("Local SQL safety settings could not be confirmed.")
    except BaseException:
        db.close()
        raise
    return db


def execute(catalog: Catalog, plan: Plan, *, deadline: float | None = None) -> Answer:
    catalog.validate(plan)
    rows, cols = catalog.current.shape
    if rows > MAX_ROWS or cols > MAX_COLUMNS or rows * cols > MAX_CELLS:
        raise QuestionError("Selection exceeds the local table limits.")
    sql = _compile(plan)
    # Means must be ranked by exact ratios, never by rounded SQL floats.
    ranked = plan.intent.sort is not Sort.LABEL
    cap = MAX_GROUPS if plan.operation is Operation.MEAN else plan.limit
    limit = cap + 2 if plan.dimension is not None else 1
    params = [value for b in plan.bindings for value in b.values] + [limit]
    try:
        table = _project(catalog, plan)
        with _connect() as connection:
            connection.register("scoped_rows", table)
            timer = None
            if deadline is not None:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise QuestionError(
                        "Stopped at the time limit before SQL execution."
                    )
                timer = Timer(remaining, connection.interrupt)
                timer.start()
            try:
                started = perf_counter()
                raw = connection.execute(sql, params).fetchall()
                query_seconds = perf_counter() - started
            finally:
                if timer is not None:
                    timer.cancel()
                    timer.join()
    except duckdb.InterruptException:
        raise QuestionError("Stopped at the time limit during SQL execution.") from None
    except (duckdb.Error, pa.ArrowException, OverflowError, ArithmeticError):
        raise QuestionError(
            "Calculation unavailable within local type or resource limits. Narrow the selection."
        ) from None
    if len(raw) > cap + 1 and (not ranked or plan.operation is Operation.MEAN):
        raise QuestionError(
            "More than 120 groups. Narrow the date range to see all results."
        )
    total, *groups = (_result(plan, row) for row in raw)
    more = tied = False
    if ranked:
        groups = [g for g in groups if g.value is not None]
        if plan.operation is Operation.MEAN:
            groups.sort(key=lambda g: g.value, reverse=plan.intent.sort is Sort.DESC)
        tied = len(groups) > 1 and groups[0].value == groups[1].value
        more = len(groups) > plan.limit
        groups = groups[: plan.limit]
    return Answer(
        total,
        tuple(groups),
        sql,
        limit,
        len(catalog.filtered(plan)),
        more,
        tied,
        query_seconds,
    )
