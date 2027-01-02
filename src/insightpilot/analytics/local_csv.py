"""Fixed full-file reductions. No SQL, model, disk spill or retained row batches."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from enum import StrEnum
from fractions import Fraction

from insightpilot.ingestion import IngestionError
from insightpilot.ingestion.local_csv import Profile

MAX_GROUPS = 120
MAX_LABEL = 256
MAX_DISTINCT = 150_000
MAX_DISTINCT_BYTES = 8 * 1024**2
_NUMBER = re.compile(r"[+-]?[0-9]{1,24}(?:\.[0-9]{1,12})?")


class Operation(StrEnum):
    COUNT = "Row count"
    SUM = "Sum"
    AVERAGE = "Average"


@dataclass(frozen=True, slots=True)
class Result:
    label: str | None = field(repr=False)
    rows: int
    valid: int
    empty: int
    invalid: int
    value: int | Decimal | Fraction | None


@dataclass(slots=True)
class _Accumulator:
    rows: int = 0
    empty: int = 0
    invalid: int = 0
    total: Decimal = Decimal(0)

    def add(self, text: str):
        if not text:
            self.empty += 1
        elif _NUMBER.fullmatch(text):
            self.total += Decimal(text)
        else:
            self.invalid += 1

    def finish(self, label, operation):
        valid = self.rows - self.empty - self.invalid
        if operation is Operation.COUNT:
            value = self.rows
        elif not valid:
            value = None
        elif operation is Operation.SUM:
            value = self.total
        else:
            value = Fraction(self.total) / valid
        return Result(label, self.rows, valid, self.empty, self.invalid, value)


def _validate(profile, index):
    if type(index) is not int or not 0 <= index < len(profile.columns):
        raise IngestionError("field", "Select a column from the current CSV.")


def calculate(
    profile: Profile,
    operation: Operation,
    *,
    group: int | None = None,
    measure: int | None = None,
) -> tuple[Result, ...]:
    """Use zero-based column positions. None selects one overall result."""
    if type(operation) is not Operation:
        raise IngestionError("operation", "Choose row count, sum or average.")
    if group is not None:
        _validate(profile, group)
    if operation is not Operation.COUNT:
        _validate(profile, measure)
    elif measure is not None:
        raise IngestionError("field", "Row count needs no measure.")

    buckets = {None: _Accumulator()} if group is None else {}

    def consume(row):
        label = None if group is None else row[group] or None
        bucket = buckets.get(label)
        if bucket is None:
            if len(buckets) >= MAX_GROUPS:
                raise IngestionError(
                    "groups",
                    "More than 120 groups. Choose a lower-cardinality column. No partial results shown.",
                )
            if label and len(label) > MAX_LABEL:
                raise IngestionError(
                    "groups",
                    "Group labels exceed 256 characters. Choose another column.",
                )
            bucket = buckets[label] = _Accumulator()
        bucket.rows += 1
        if measure is not None:
            bucket.add(row[measure])

    try:
        # 36 significant digits per input plus at most seven for the row count.
        with localcontext() as ctx:
            ctx.prec = 48
            profile.visit(consume)
        return tuple(
            bucket.finish(label, operation) for label, bucket in buckets.items()
        )
    except MemoryError:
        raise IngestionError(
            "limit", "Insufficient memory for this calculation."
        ) from None


def distinct_nonempty(profile: Profile, column: int) -> int:
    """Bounded exact distinct count for source reconciliation."""
    _validate(profile, column)
    seen = set()
    size = 0

    def consume(row):
        nonlocal size
        value = row[column]
        if value and value not in seen:
            size += len(value.encode("utf-8"))
            if size > MAX_DISTINCT_BYTES or len(seen) >= MAX_DISTINCT:
                raise IngestionError(
                    "limit", "Distinct values exceed the reconciliation budget."
                )
            seen.add(value)

    profile.visit(consume)
    return len(seen)
