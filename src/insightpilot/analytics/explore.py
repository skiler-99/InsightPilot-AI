"""Typed projections, row selection and aggregate-only export."""

import json
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal
from numbers import Real

import pandas as pd

from .interpret import Interpretation, is_identifier
from .profile import TableProfile

CATEGORY_LIMIT = 50


@dataclass
class Fields:
    categories: dict[str, pd.Series]
    numbers: dict[str, pd.Series]
    dates: dict[str, pd.Series]


def fields_for(frame: pd.DataFrame, views: dict[str, Interpretation]) -> Fields:
    """Select unambiguous chart roles. Preserve native values in the source."""
    fields = Fields({}, {}, {})
    for name, column in frame.items():
        if is_identifier(name):
            continue
        values = views[name].values if name in views else column
        valid = [v for v in values.tolist() if not pd.isna(v)]
        if not valid:
            continue
        if all(
            isinstance(v, (Real, Decimal)) and not isinstance(v, bool) for v in valid
        ):
            numbers = []
            for value in values.tolist():
                number = None if pd.isna(value) else Decimal(str(value))
                numbers.append(
                    number if number is not None and number.is_finite() else None
                )
            if any(n is not None for n in numbers):
                fields.numbers[name] = pd.Series(
                    numbers, index=frame.index, dtype=object
                )
        elif all(isinstance(v, date) for v in valid):
            fields.dates[name] = pd.Series(
                [
                    None if pd.isna(v) else v.date() if isinstance(v, datetime) else v
                    for v in values.tolist()
                ],
                index=frame.index,
                dtype=object,
            )
        elif (
            all(isinstance(v, str) and len(v) <= 120 for v in valid)
            or all(isinstance(v, bool) for v in valid)
        ) and len(set(valid)) <= CATEGORY_LIMIT:
            fields.categories[name] = values
    return fields


def filter_rows(
    index: pd.Index, *, category=None, numeric=None, dates=None
) -> pd.Series:
    """Intersect optional (series, choices) and (series, lower, upper) filters."""
    mask = pd.Series(True, index=index)
    if category is not None:
        series, choices = category
        mask &= series.isin(choices)
    for bounds in (numeric, dates):
        if bounds is not None:
            values, low, high = bounds
            if low is not None:
                mask &= values.ge(low)
            if high is not None:
                mask &= values.le(high)
    return mask.fillna(False)


def quality_json(report: TableProfile) -> str:
    """Export counts keyed by source position, omitting labels and raw statistics."""
    result = asdict(report)
    for position, item in enumerate(result["summaries"], 1):
        item["column"] = position
        del item["name"]
        numeric = item.pop("numeric")
        item["nonfinite"] = numeric["nonfinite"] if numeric else None
        item.pop("dtype")
    return json.dumps(result, allow_nan=False, indent=2)
