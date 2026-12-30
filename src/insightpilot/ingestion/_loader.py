"""Validate a local snapshot before dispatching to a single format reader."""

import csv
import os
import stat
from io import StringIO
from pathlib import Path

import pandas as pd

from ._common import (
    MAX_FILE,
    IngestionError,
    LoadResult,
    ReaderUnavailableError,
    check_size,
    headers,
)


def _local_path(source: str | os.PathLike[str]) -> Path:
    raw = os.fspath(source)
    if (
        not isinstance(raw, str)
        or not raw.strip()
        or "\x00" in raw
        or raw.replace("\\", "/").startswith("//")
        or "://" in raw
        or ":" in os.path.splitdrive(raw)[1]
        or (os.name == "nt" and os.path.isreserved(raw))
    ):
        raise IngestionError(
            "path", "Choose a local file path without a URL or network share."
        )
    path = Path(raw).absolute()
    if os.name == "nt":
        from ctypes import windll

        # Removable, fixed, optical and RAM drives only. Reject mapped shares.
        local_types = (2, 3, 5, 6)
        if (
            path.drive.startswith("\\\\")
            or windll.kernel32.GetDriveTypeW(path.anchor) not in local_types
        ):
            raise IngestionError("path", "Choose a local drive.")
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or part.is_junction():
            raise IngestionError(
                "path", "Use the original file outside linked directories."
            )
    return path


def _snapshot(source: str | os.PathLike[str]) -> tuple[str, bytes]:
    try:
        path = _local_path(source)
        info = path.stat()
        if os.name == "nt" and info.st_file_attributes & (
            stat.FILE_ATTRIBUTE_OFFLINE | stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise IngestionError(
                "path", "Choose a fully local file without redirection."
            )
        if not stat.S_ISREG(info.st_mode):
            raise IngestionError(
                "path", "Choose a regular file, not a directory or device."
            )
        suffix = path.suffix.lower()
        if suffix not in {".csv", ".xlsx", ".parquet"}:
            raise IngestionError("format", "Choose a .csv, .xlsx or .parquet file.")
        if info.st_size > MAX_FILE:
            raise IngestionError("limit", "Choose a file of at most 8 MiB.")
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                raise IngestionError(
                    "path", "The file changed. Retry with a stable local copy."
                )
            data = stream.read(MAX_FILE + 1)
    except FileNotFoundError:
        raise IngestionError(
            "missing", "Check that the local input file exists."
        ) from None
    except (OSError, TypeError):
        raise IngestionError(
            "path", "Choose a readable regular file on a local drive."
        ) from None
    if not data:
        raise IngestionError("empty", "Provide a nonempty file with column headers.")
    if len(data) > MAX_FILE:
        raise IngestionError("limit", "Choose a file of at most 8 MiB.")
    return suffix, data


def _csv(data: bytes, delimiter: str, encoding: str) -> pd.DataFrame:
    if delimiter not in (",", ";", "\t", "|"):
        raise IngestionError(
            "option", "Choose comma, semicolon, tab or pipe as delimiter."
        )
    if encoding not in ("utf-8", "utf-8-sig"):
        raise IngestionError(
            "encoding", "Export the CSV as UTF-8, with or without a BOM."
        )
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise IngestionError("encoding", "Re-export the CSV as UTF-8.") from None
    if "\x00" in text:
        raise IngestionError(
            "malformed", "Remove NUL characters or export a UTF-8 CSV."
        )
    reader = csv.reader(StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        names = headers(next(reader, []))
        rows = []
        for row in reader:
            check_size(len(rows) + 1, len(names))
            if not row:
                row = [""] * len(names)
            if len(row) != len(names):
                raise IngestionError(
                    "width",
                    f"Check the delimiter and field count near line {reader.line_num}.",
                )
            rows.append([value if value else pd.NA for value in row])
    except csv.Error:
        raise IngestionError(
            "malformed", "Check CSV quoting and field lengths."
        ) from None
    return pd.DataFrame(rows, columns=names, dtype="string")


def load_table(
    path: str | os.PathLike[str],
    *,
    delimiter: str = ",",
    encoding: str = "utf-8-sig",
    sheet: str | None = None,
) -> LoadResult:
    """Read a local CSV, XLSX or Parquet file of at most 8 MiB.

    CSV preserves nonempty fields as text. Select an XLSX worksheet by exact
    name or omit sheet for the first worksheet. Row 1 on the selected sheet
    must contain no merged cells. See the Phase 2 handbook for
    format limits. No input is written and no previous result is retained.

    Raises IngestionError for fixable input, ReaderUnavailableError for an
    unavailable engine and RuntimeError for unexpected reader failures.
    """
    try:
        suffix, data = _snapshot(path)
        if suffix != ".xlsx" and sheet is not None:
            raise IngestionError("option", "Use sheet only with Excel workbooks.")
        if suffix == ".csv":
            return LoadResult("csv", _csv(data, delimiter, encoding))
        if delimiter != "," or encoding != "utf-8-sig":
            raise IngestionError("option", "Use delimiter and encoding only with CSV.")
        if suffix == ".xlsx":
            from ._excel import read_excel

            return LoadResult("xlsx", read_excel(data, sheet))
        from ._parquet import read_parquet

        return LoadResult("parquet", read_parquet(data))
    except IngestionError:
        raise
    except ImportError:
        raise ReaderUnavailableError(
            "Reinstall the project runtime dependencies."
        ) from None
    except Exception:
        # Parser exceptions may contain paths, values or the original input.
        raise RuntimeError(
            "Unexpected ingestion failure. Check the installation and report the issue."
        ) from None
