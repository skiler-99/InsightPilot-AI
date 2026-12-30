"""Shared input policy and result types."""

from dataclasses import dataclass, field
from typing import Literal
from unicodedata import normalize

import pandas as pd

MAX_FILE = 8 * 1024**2
MAX_EXPANDED = 32 * 1024**2
MAX_ROWS = 50_000
MAX_COLUMNS = 256
MAX_CELLS = 500_000


class IngestionError(ValueError):
    """Correctable input problem. Branch on code rather than the message."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class ReaderUnavailableError(ImportError):
    """The selected reader is missing or unusable in this installation."""


@dataclass(frozen=True, slots=True, eq=False)
class LoadResult:
    """A fresh, caller-owned DataFrame with structural metadata in column order."""

    format: Literal["csv", "xlsx", "parquet"]
    data: pd.DataFrame = field(repr=False)

    @property
    def shape(self) -> tuple[int, int]:
        return self.data.shape

    @property
    def columns(self) -> tuple[str, ...]:
        return tuple(self.data.columns)

    @property
    def dtypes(self) -> tuple[str, ...]:
        return tuple(map(str, self.data.dtypes))


def check_size(rows: int, columns: int, expanded: int = 0) -> None:
    if (
        rows > MAX_ROWS
        or columns > MAX_COLUMNS
        or rows * columns > MAX_CELLS
        or expanded > MAX_EXPANDED
    ):
        raise IngestionError(
            "limit", "Split the table into smaller files or fewer columns."
        )


def headers(values: list[object]) -> list[str]:
    check_size(0, len(values))
    names = []
    seen = set()
    size = 0
    if not values:
        raise IngestionError("header", "Provide a nonempty header row.")
    for value in values:
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise IngestionError("header", "Give every column a nonblank text name.")
        size += len(value.encode("utf-8"))
        check_size(0, len(values), size)
        name = normalize("NFC", value.strip())
        key = name.casefold()
        if key in seen:
            raise IngestionError(
                "header", "Rename duplicate columns, including case variants."
            )
        names.append(name)
        seen.add(key)
    return names
