"""Compile only revalidated plans. SQL sees a small fixed schema, never source names."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from threading import Timer
from time import monotonic

import duckdb
import pandas as pd
import pyarrow as pa

from insightpilot.ai.intent import Action, Group, QuestionError
from insightpilot.ingestion._common import MAX_CELLS, MAX_COLUMNS, MAX_ROWS
from insightpilot.semantic.catalog import Catalog, Operation, Plan


@dataclass(frozen=True)
class Result:
    label: str | None
    value: int | Decimal | Fraction | None
    valid: int
    rows: int
    unique_sum: Decimal | None
    start: date | None
    end: date | None


@dataclass(frozen=True)
class Answer:
    total: Result
    groups: tuple[Result, ...]
    sql: str
    limit: int
    rows: int


def _first_occurrences(frame: pd.DataFrame) -> list[bool]:
    # Mirror the profiler's typed equality, including a common null marker.
    seen = set()
    flags = []
    for row in frame.itertuples(index=False, name=None):
        key = tuple(None if pd.isna(v) else (type(v), v) for v in row)
        flags.append(key not in seen)
        seen.add(key)
    return flags


def _decimal(values: list) -> pa.Array:
    present = [v for v in values if v is not None]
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
    numeric = plan.operation in (Operation.SUM, Operation.MEAN)
    columns = {"v": _decimal(values) if numeric else pa.array(values, type=pa.int64())}
    if plan.intent.action is Action.COMPARE:
        columns["first_row"] = pa.array(_first_occurrences(data), type=pa.bool_())
    if plan.dimension is not None:
        is_date = plan.intent.group is Group.MONTH
        labels = catalog.dimension(plan).tolist()
        if is_date:
            columns["d"] = pa.array(labels, type=pa.date32())
        else:
            columns["g"] = pa.array(
                [None if pd.isna(v) else str(v) for v in labels], type=pa.string()
            )
    return pa.table(columns)


def _compile(plan: Plan) -> str:
    # No strings supplied by the caller or model are SQL fragments.
    expression = {
        Operation.ROWS: "COUNT(*)",
        Operation.DISTINCT: "COUNT(DISTINCT v)",
        Operation.SUM: "SUM(v)",
        Operation.MEAN: "SUM(v)",  # exact division by COUNT(v) follows locally
    }[plan.operation]
    compare = (
        "SUM(v) FILTER (WHERE first_row)"
        if plan.intent.action is Action.COMPARE
        else "NULL"
    )
    month = plan.intent.group is Group.MONTH
    period = "MIN(d), MAX(d)" if month else "NULL, NULL"
    key = "date_trunc('month', d)" if month else "g"
    group = plan.dimension is not None
    prefix = (
        f"GROUPING({key}) AS overall, {key} AS bucket"
        if group
        else "1 AS overall, NULL AS bucket"
    )
    statement = f"SELECT {prefix},\n       {expression} AS result, COUNT(v) AS valid_rows, COUNT(*) AS eligible_rows,\n       {compare} AS without_repeats, {period}\nFROM scoped_rows"
    if group:
        statement += f"\nWHERE {key} IS NOT NULL\nGROUP BY GROUPING SETS (({key}), ())\nORDER BY overall DESC, bucket ASC"
    return statement + "\nLIMIT ?"


def _result(plan: Plan, row: tuple) -> Result:
    _, label, value, valid, rows, unique, start, end = row
    if not valid and plan.operation is not Operation.ROWS:
        value = None
    elif plan.operation is Operation.MEAN:
        value = Fraction(value) / valid
    if label is not None:
        label = (
            label.isoformat()[:7] if plan.intent.group is Group.MONTH else str(label)
        )
    return Result(label, value, valid, rows, unique, start, end)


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
    # Fetch one overall row plus a sentinel. Never report truncated groups.
    limit = plan.limit + 2 if plan.dimension is not None else 1
    try:
        table = _project(catalog, plan)
        with _connect() as connection:
            connection.register("scoped_rows", table)
            if deadline is None:
                raw = connection.execute(sql, [limit]).fetchall()
            else:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise QuestionError(
                        "Stopped at the time limit before SQL execution."
                    )
                timer = Timer(remaining, connection.interrupt)
                timer.start()
                try:
                    raw = connection.execute(sql, [limit]).fetchall()
                finally:
                    timer.cancel()
                    timer.join()
    except duckdb.InterruptException:
        raise QuestionError("Stopped at the time limit during SQL execution.") from None
    except (duckdb.Error, pa.ArrowException, OverflowError, ArithmeticError):
        raise QuestionError(
            "Calculation unavailable within local type or resource limits. Narrow the selection."
        ) from None
    if len(raw) > plan.limit + 1:
        raise QuestionError(
            "More than 120 groups. Narrow the date range to see all results."
        )
    total, *groups = (_result(plan, row) for row in raw)
    return Answer(total, tuple(groups), sql, limit, rows)
