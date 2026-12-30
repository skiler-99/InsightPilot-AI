"""Synthetic demo and short-lived local input adapter."""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from insightpilot.ingestion import IngestionError, LoadResult, load_table
from insightpilot.ingestion._common import MAX_FILE


def sample_orders() -> pd.DataFrame:
    """Create six weeks of deterministic orders, including two repeated rows."""
    rows = []
    for i in range(168):
        day = i // 4
        units = 1 + (i * 7 + day) % 8
        rows.append(
            {
                "Order ID": f"ORD-{1001 + i}",
                "Order date": date(2026, 1, 1) + timedelta(days=day),
                "Region": ("North", "South", "East", "West")[i % 4],
                "Category": ("Home", "Office", "Travel")[(i + day // 3) % 3],
                "Revenue": (35 + i * 13 % 50 + day) * units,
                "Units": units,
                "Channel": None if i % 11 == 0 else ("Online" if i % 3 else "Retail"),
                "Discount": None if i % 7 == 0 else (i % 4) * 5,
            }
        )
    return pd.DataFrame(rows + rows[1:3])


def upload_format(name: str, size: int) -> str:
    # Only a known extension is used. No client path reaches the filesystem.
    suffix = name.rpartition(".")[2].lower()
    if "." not in name or suffix not in ("csv", "xlsx", "parquet"):
        raise IngestionError("format", "Choose a CSV, XLSX or Parquet file.")
    if size > MAX_FILE:
        raise IngestionError("limit", "Choose a file of at most 8 MiB.")
    if not size:
        raise IngestionError("empty", "Choose a nonempty file.")
    return suffix


def read_upload(
    name: str, content: bytes, *, delimiter: str = ",", sheet: str | None = None
) -> LoadResult:
    suffix = upload_format(name, len(content))
    try:
        with TemporaryDirectory(prefix="insightpilot-") as directory:
            path = Path(directory) / f"table.{suffix}"
            path.write_bytes(content)
            return load_table(path, delimiter=delimiter, sheet=sheet)
    except OSError:
        raise IngestionError(
            "path", "Check local temporary storage and retry."
        ) from None
