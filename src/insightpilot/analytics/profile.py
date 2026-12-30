"""Structural counts use original cells. Numeric summaries use finite measures."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, localcontext
from numbers import Real

import pandas as pd

from .interpret import Interpretation


@dataclass(frozen=True)
class NumericSummary:
    count: int
    nonfinite: int
    minimum: Decimal | None = None
    q1: Decimal | None = None
    median: Decimal | None = None
    q3: Decimal | None = None
    maximum: Decimal | None = None
    mean: Decimal | None = None


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    dtype: str
    non_null: int
    missing: int
    missing_pct: float | None
    distinct: int
    constant: bool
    all_missing: bool
    failures: int
    numeric: NumericSummary | None


@dataclass(frozen=True)
class TableProfile:
    rows: int
    columns: int
    cells: int
    missing_cells: int
    rows_with_missing: int
    duplicate_rows: int
    summaries: tuple[ColumnProfile, ...]


def _numeric(values: list, dtype) -> NumericSummary | None:
    if pd.api.types.is_bool_dtype(dtype) or pd.api.types.is_complex_dtype(dtype):
        return None
    if not values and not pd.api.types.is_numeric_dtype(dtype):
        return None
    numbers = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
            return None
        number = Decimal(str(value))
        if number.is_finite():
            numbers.append(number)
    count = len(numbers)
    excluded = len(values) - count
    if not count:
        return NumericSummary(0, excluded)
    numbers.sort()

    def quartile(position: int) -> Decimal:
        low, remainder = divmod((count - 1) * position, 4)
        if not remainder:
            return numbers[low]
        return numbers[low] + (numbers[low + 1] - numbers[low]) * remainder / 4

    with localcontext() as context:
        context.prec = 38
        return NumericSummary(
            count,
            excluded,
            numbers[0],
            quartile(1),
            quartile(2),
            quartile(3),
            numbers[-1],
            sum(numbers, Decimal(0)) / count,
        )


def profile(
    frame: pd.DataFrame, interpretations: Mapping[str, Interpretation] | None = None
) -> TableProfile:
    """Profile the given rows, optionally using aligned previews for statistics.

    Source nulls, distinct values and duplicate rows are independent of parsing.
    Missing markers compare equal. Mixed cells are keyed by type and value.
    """
    rows, columns = frame.shape
    summaries = []
    codes = []
    incomplete = set()
    for name, series in frame.items():
        unique = {}
        encoded = []
        present = []
        for position, value in enumerate(series.tolist()):
            if pd.isna(value):
                encoded.append(-1)
                incomplete.add(position)
            else:
                key = (type(value), value)
                encoded.append(unique.setdefault(key, len(unique)))
                present.append(value)
        codes.append(encoded)
        missing = rows - len(present)
        view = (interpretations or {}).get(name)
        numeric = None
        failures = 0
        if view is None:
            numeric = _numeric(present, series.dtype)
        else:
            if not view.values.index.equals(
                frame.index
            ) or not view.failed.index.equals(frame.index):
                raise ValueError("Interpretations must match the filtered row index.")
            failures = int(view.failed.sum())
            if view.kind == "numeric":
                numeric = _numeric(view.values.dropna().tolist(), view.values.dtype)
        summaries.append(
            ColumnProfile(
                name,
                str(series.dtype),
                len(present),
                missing,
                100 * missing / rows if rows else None,
                len(unique),
                len(unique) == 1,
                bool(rows and not present),
                failures,
                numeric,
            )
        )
    distinct_rows = len(set(zip(*codes, strict=True))) if columns else rows
    return TableProfile(
        rows,
        columns,
        rows * columns,
        sum(s.missing for s in summaries),
        len(incomplete),
        rows - distinct_rows,
        tuple(summaries),
    )
