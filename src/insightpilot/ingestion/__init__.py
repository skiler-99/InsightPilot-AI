"""Bounded, read-only loading of local tables."""

from ._common import IngestionError, LoadResult, ReaderUnavailableError
from ._loader import load_table

__all__ = ["IngestionError", "LoadResult", "ReaderUnavailableError", "load_table"]
