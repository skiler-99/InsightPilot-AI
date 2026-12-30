"""Preflight the XLSX container, then iterate the selected worksheet."""

import warnings
import zlib
from contextlib import closing, contextmanager
from io import BytesIO
from xml.etree.ElementTree import ParseError
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

import pandas as pd
from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import iterparse
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries
from openpyxl.utils.exceptions import CellCoordinatesException, InvalidFileException

from ._common import IngestionError, check_size, headers


def _preflight(data: bytes) -> set[str]:
    merged_headers = set()
    with ZipFile(BytesIO(data)) as archive:
        parts = archive.infolist()
        if len(parts) > 512:
            raise IngestionError("limit", "Export a workbook with fewer parts.")
        check_size(0, 0, sum(part.file_size for part in parts))
        if len(set(archive.namelist())) != len(parts):
            raise IngestionError(
                "malformed", "Re-export the workbook without duplicate parts."
            )
        for part in parts:
            if part.flag_bits & 1 or part.compress_type not in (
                ZIP_STORED,
                ZIP_DEFLATED,
            ):
                raise IngestionError(
                    "malformed", "Export an unencrypted standard XLSX file."
                )
            if not part.filename.lower().endswith((".xml", ".rels")):
                continue
            # Reject DTDs before the workbook engine can interpret any XML.
            with archive.open(part) as stream:
                for _, element in iterparse(stream, forbid_dtd=True):
                    if element.tag.rsplit("}", 1)[-1] == "mergeCell":
                        bounds = range_boundaries(element.get("ref", ""))
                        if bounds[1] == 1:
                            merged_headers.add(part.filename)
                    element.clear()
    return merged_headers


def _worksheet(workbook, sheet: str | None, merged_headers: set[str]) -> pd.DataFrame:
    sheets = workbook.worksheets
    selected = next((s for s in sheets if sheet is None or s.title == sheet), None)
    if selected is None:
        raise IngestionError("sheet", "Choose an existing worksheet by its exact name.")
    # ReadOnlyWorksheet in openpyxl 3.1.5 exposes the ZIP part via this attribute.
    if selected._worksheet_path in merged_headers:
        raise IngestionError("header", "Unmerge the header and name each column.")
    # Exporters sometimes record an incorrect used range. Inspect actual cells.
    selected.reset_dimensions()
    names = None
    rows = []
    text_bytes = 0
    for cells in selected.iter_rows():
        if any(cell.data_type in ("f", "e") for cell in cells):
            raise IngestionError(
                "cell", "Replace formulas and Excel errors with stored values."
            )
        values = [cell.value for cell in cells]
        if names is None:
            names = headers(values)
            continue
        if len(values) > len(names):
            raise IngestionError(
                "width", "Provide a header for every worksheet column."
            )
        text_bytes += sum(len(v.encode("utf-8")) for v in values if isinstance(v, str))
        check_size(len(rows) + 1, len(names), text_bytes)
        rows.append(values + [None] * (len(names) - len(values)))
    if names is None:
        raise IngestionError("header", "Add a header row to the worksheet.")
    if not rows:
        return pd.DataFrame(columns=names)
    return pd.DataFrame(
        {
            name: pd.array(column)
            for name, column in zip(names, zip(*rows, strict=True), strict=True)
        }
    )


@contextmanager
def _workbook(data: bytes):
    try:
        merged_headers = _preflight(data)
        with warnings.catch_warnings():
            # openpyxl can include cell contents in recovery warnings.
            warnings.filterwarnings(
                "ignore", category=UserWarning, module=r"openpyxl\."
            )
            with closing(
                load_workbook(BytesIO(data), read_only=True, keep_links=False)
            ) as book:
                yield book, merged_headers
    except IngestionError:
        raise
    except (
        BadZipFile,
        InvalidFileException,
        CellCoordinatesException,
        DefusedXmlException,
        ParseError,
        zlib.error,
        EOFError,
        OSError,
        LookupError,
        ValueError,
        OverflowError,
    ):
        raise IngestionError(
            "malformed", "Re-export a valid, unencrypted XLSX workbook."
        ) from None


def worksheet_names(data: bytes) -> list[str]:
    """List worksheet choices from an already size-checked upload."""
    with _workbook(data) as (book, _):
        return [worksheet.title for worksheet in book.worksheets]


def read_excel(data: bytes, sheet: str | None) -> pd.DataFrame:
    with _workbook(data) as (book, merged_headers):
        return _worksheet(book, sheet, merged_headers)
