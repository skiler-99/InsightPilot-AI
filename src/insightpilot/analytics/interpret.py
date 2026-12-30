"""Explicit previews for text columns. The source never changes."""

import math
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

import pandas as pd


def is_identifier(name: str) -> bool:
    """Conservative name check for common IDs, codes and postal fields."""
    tokens = re.sub(r"([a-z])([A-Z])", r"\1 \2", name).casefold()
    return bool(
        re.search(
            r"(?:^|[\W_])(id|ids|uuid|guid|key|sku|code|zip|postal|postcode|phone|serial|identifier|number|no)(?:$|[\W_])|#|(?:order|customer|product|user|account)id$",
            tokens,
        )
    )


@dataclass(frozen=True, eq=False)
class Interpretation:
    kind: Literal["numeric", "date"]
    values: pd.Series = field(repr=False)
    failed: pd.Series = field(repr=False)


def _number(text: str) -> float | None:
    # Avoid losing significant digits, padded codes or tiny nonzero values.
    if not re.fullmatch(r"[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", text):
        return None
    if len(text.lstrip("+-").replace(".", "").lstrip("0")) > 15:
        return None
    result = float(text)
    if not math.isfinite(result) or (result == 0 and re.search("[1-9]", text)):
        return None
    return result


def _date(text: str) -> date | None:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    return None


def interpret(series: pd.Series, kind: Literal["numeric", "date"]) -> Interpretation:
    """Preview strict numeric or ISO date parsing, retaining row alignment."""
    if kind not in ("numeric", "date") or is_identifier(str(series.name)):
        raise ValueError("Select a non-identifier text column and a supported type.")
    parse = _number if kind == "numeric" else _date
    values = pd.Series(
        [parse(item) if isinstance(item, str) else None for item in series],
        index=series.index,
        name=series.name,
        dtype="Float64" if kind == "numeric" else object,
    )
    return Interpretation(kind, values, series.notna() & values.isna())
