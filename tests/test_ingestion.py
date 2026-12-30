"""Public contract checks using disposable, synthetic files only."""

import sys
import traceback
from datetime import datetime
from decimal import Decimal
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from openpyxl import Workbook

from insightpilot.ingestion import (
    IngestionError,
    ReaderUnavailableError,
    _common,
    _loader,
    load_table,
)


def write_excel(path, rows):
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    workbook.save(path)
    workbook.close()


def reject(path, code, **options):
    with pytest.raises(IngestionError) as caught:
        load_table(path, **options)
    assert caught.value.code == code
    return caught.value


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
@pytest.mark.parametrize("delimiter", [",", ";", "|", "\t"])
def test_csv_values_and_structure(tmp_path, encoding, delimiter):
    path = tmp_path / "table.CSV"
    path.write_bytes(
        (' ID ,Label,Value\n00042,"téxt,\n""more""",0\nNA, ,\n\n,NA,""\n')
        .replace(",", delimiter)
        .encode(encoding)
    )
    result = load_table(str(path), encoding=encoding, delimiter=delimiter)
    assert result.format == "csv"
    assert result.columns == ("ID", "Label", "Value")
    assert result.shape == (4, 3)
    assert all(dtype.startswith("string") for dtype in result.dtypes)
    assert result.data.iloc[0].tolist() == ["00042", f'téxt{delimiter}\n"more"', "0"]
    assert result.data.iloc[1, :2].tolist() == ["NA", " "]
    assert pd.isna(result.data.iloc[1, 2])
    assert result.data.iloc[2].isna().all()
    assert result.data.iloc[3, 1] == "NA"
    assert pd.isna(result.data.iloc[3, 2])


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (b"id,x\n1", "width"),
        (b"id,x\n1,2,3", "width"),
        (b'id,x\n1,"open', "malformed"),
        (b'id,x\n1,"bad"suffix', "malformed"),
        (b"id\n\x00", "malformed"),
        (b"id\n\xff", "encoding"),
        (b"\n2,3", "header"),
        (b"\xef\xbb\xbf", "header"),
    ],
)
def test_bad_csv(tmp_path, body, code):
    path = tmp_path / "bad.csv"
    path.write_bytes(body)
    reject(path, code)


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"delimiter": "::"}, "option"),
        ({"encoding": "latin1"}, "encoding"),
        ({"sheet": "one"}, "option"),
    ],
)
def test_csv_options(tmp_path, options, code):
    path = tmp_path / "options.csv"
    path.write_bytes(b"id")
    reject(path, code, **options)


@pytest.mark.parametrize("suffix", ["csv", "xlsx", "parquet"])
@pytest.mark.parametrize(
    "names",
    [
        ["a", "a"],
        [" A ", "a"],
        ["é", "e\u0301"],
        [" ", "x"],
        ["", "x"],
        [" ID ", "total"],
    ],
)
def test_headers_before_renaming_and_empty_tables(tmp_path, suffix, names):
    path = tmp_path / f"table.{suffix}"
    if suffix == "xlsx":
        write_excel(path, [names])
    elif suffix == "parquet":
        pq.write_table(
            pa.Table.from_arrays([pa.array([], type=pa.int64())] * 2, names=names), path
        )
    else:
        path.write_text(",".join(names), encoding="utf-8")
    if names[0] != " ID ":
        reject(path, "header")
    else:
        result = load_table(path)
        assert result.columns == ("ID", "total")
        assert result.shape == (0, 2)


def test_excel_sheet_selection_sparse_rows_and_stored_types(tmp_path):
    book = Workbook()
    book.active.append(["default"])
    chosen = book.create_sheet("Sales")
    chosen.append([" ID ", "units", "note"])
    chosen.append(["00042", 0, "NA"])
    chosen.append([])
    chosen.append(["00120", 3])
    path = tmp_path / "book.xlsx"
    book.save(path)
    book.close()
    assert load_table(path).columns == ("default",)
    result = load_table(path, sheet="Sales")
    assert result.format == "xlsx"
    assert result.shape == (3, 3)
    assert result.data.iloc[0].tolist() == ["00042", 0, "NA"]
    assert result.data.iloc[1].isna().all()
    assert pd.isna(result.data.iloc[2, 2])
    reject(path, "sheet", sheet="sales")
    reject(path, "option", delimiter=";")


@pytest.mark.parametrize(
    ("rows", "code"),
    [
        ([], "header"),
        ([[12, "two"]], "header"),
        ([["a"], [0, 1]], "width"),
        ([["a"], ["=1+1"]], "cell"),
        ([["a"], ["#DIV/0!"]], "cell"),
    ],
)
def test_bad_excel_cells(tmp_path, rows, code):
    path = tmp_path / "cells.xlsx"
    write_excel(path, rows)
    reject(path, code)


def test_parquet_preserves_types_and_nulls(tmp_path):
    path = tmp_path / "values.parquet"
    table = pa.table(
        {
            " units ": pa.array([0, None], type=pa.int32()),
            "flag": [False, None],
            "date": [datetime(2026, 1, 2), None],
            "amount": [Decimal("0.00"), None],
            "id": ["00042", "NA"],
        }
    )
    pq.write_table(table, path, row_group_size=1)
    result = load_table(path)
    assert result.format == "parquet"
    assert result.shape == (2, 5)
    assert result.columns[0] == "units"
    assert result.data.dtypes.tolist() == [pd.ArrowDtype(t) for t in table.schema.types]
    assert result.data.iloc[0].tolist() == [
        0,
        False,
        datetime(2026, 1, 2),
        Decimal("0.00"),
        "00042",
    ]
    assert result.data.iloc[1, :4].isna().all()
    assert result.data.iloc[1, 4] == "NA"


def test_nested_parquet(tmp_path):
    path = tmp_path / "nested.parquet"
    pq.write_table(pa.table({"lists": [[1, 2]]}), path)
    reject(path, "schema")


def test_pandas_parquet_round_trip(tmp_path):
    path = tmp_path / "export.parquet"
    df = pd.DataFrame({"user.id": ["00042", "NA", None] * 400, "qty": range(1200)})
    df.to_parquet(path, engine="pyarrow", index=False)
    result = load_table(path)
    assert result.shape == (1200, 2)
    assert result.data["user.id"].iloc[1023:1025].tolist() == ["00042", "NA"]
    assert result.data["qty"].iloc[-1] == 1199
    assert pd.isna(result.data["user.id"].iloc[-1])


@pytest.mark.parametrize("kind", [pa.large_string(), pa.binary(), pa.large_binary()])
def test_parquet_variable_length_columns(tmp_path, kind):
    path = tmp_path / "variable.parquet"
    values = pa.array(["abc", None, "abc"], type=kind)
    pq.write_table(pa.table({"data": values}), path)
    result = load_table(path)
    assert result.data["data"].dtype == pd.ArrowDtype(kind)
    assert result.data["data"].iloc[0] == values[0].as_py()
    assert pd.isna(result.data["data"].iloc[1])


def test_shape_limits_before_loading(tmp_path, monkeypatch):
    path = tmp_path / "many.csv"
    path.write_bytes(b"a,b,c\n1,2,3\n4,5,6")
    monkeypatch.setattr(_common, "MAX_ROWS", 1)
    reject(path, "limit")
    path.write_bytes(b"a,b,c")
    monkeypatch.setattr(_common, "MAX_COLUMNS", 2)
    reject(path, "limit")


@pytest.mark.parametrize(
    "source",
    [
        "",
        "https://invalid.example/path.csv",
        "file:///test.xlsx",
        "s3://test/key.parquet",
        r"\\invalid.example\share\a.csv",
        "//invalid.example/share/a.csv",
        "bad\x00.csv",
    ],
)
def test_reject_remote_and_invalid_paths_before_open(source, monkeypatch):
    def unexpected_open(*args):
        pytest.fail("Rejected path reached file I/O")

    monkeypatch.setattr(_loader.Path, "open", unexpected_open)
    reject(source, "path")


def test_local_file_policy(tmp_path):
    reject(tmp_path, "path")
    reject(tmp_path / "missing.csv", "missing")
    other = tmp_path / "old.xls"
    other.write_bytes(b"example")
    reject(other, "format")
    large = tmp_path / "huge.csv"
    with large.open("wb") as stream:
        stream.truncate(8 * 1024**2 + 1)
    reject(large, "limit")


@pytest.mark.parametrize("suffix", ["csv", "xlsx", "parquet"])
def test_zero_bytes_and_failed_read_preserve_prior_result_and_sources(tmp_path, suffix):
    good = tmp_path / "good.csv"
    good.write_bytes(b"id,value\n00042,NA")
    previous = load_table(good)
    expected = previous.data.copy(deep=True)
    bad = tmp_path / f"bad.{suffix}"
    bad.touch()
    reject(bad, "empty")
    content = b'id,value\n42,"unfinished'
    bad.write_bytes(content)
    reject(bad, "malformed")
    assert bad.read_bytes() == content
    assert good.read_bytes() == b"id,value\n00042,NA"
    pd.testing.assert_frame_equal(previous.data, expected)
    other = load_table(good)
    other.data.iloc[0, 0] = "changed"
    pd.testing.assert_frame_equal(previous.data, expected)


def test_expansion_preflight_and_xml_policy(tmp_path, monkeypatch):
    path = tmp_path / "archive.xlsx"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("workbook.xml", '<!DOCTYPE a [<!ENTITY x "no">]><a>&x;</a>')
    reject(path, "malformed")
    monkeypatch.setattr(_common, "MAX_EXPANDED", 1024)
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("workbook.xml", b" " * 2048)
    reject(path, "limit")
    parquet = tmp_path / "compressed.parquet"
    pq.write_table(pa.table({"x": ["a" * 2048]}), parquet)
    reject(parquet, "limit")


def test_decoded_dictionary_and_shape_limits(tmp_path, monkeypatch):
    path = tmp_path / "repeated.parquet"
    pq.write_table(pa.table({"s": ["A" * 100] * 1000}), path, use_dictionary=True)
    monkeypatch.setattr(_common, "MAX_EXPANDED", 8192)
    reject(path, "limit")
    csv = tmp_path / "table.csv"
    csv.write_bytes(b"x,y\n1,2\n3,4")
    monkeypatch.setattr(_common, "MAX_CELLS", 3)
    reject(csv, "limit")


def test_filename_headers_values_and_sheet_are_private(tmp_path, caplog, capsys):
    marker = "synthetic-private-marker"
    path = tmp_path / f"{marker}.csv"
    path.write_text(f"id\n{marker}", encoding="utf-8")
    assert marker not in repr(load_table(path))
    path.write_text(f"{marker},{marker}\n1,2", encoding="utf-8")
    errors = [reject(path, "header")]
    excel = path.with_suffix(".xlsx")
    write_excel(excel, [["id"]])
    errors.append(reject(excel, "sheet", sheet=marker))
    path.write_bytes(marker.encode() + b"\xff")
    errors.append(reject(path, "encoding"))
    errors.append(reject(path.with_suffix(".parquet"), "missing"))
    for error in errors:
        assert marker not in "".join(traceback.format_exception(error))
    assert marker not in caplog.text
    assert marker not in "".join(capsys.readouterr())


def test_missing_reader_is_environment_error(tmp_path, monkeypatch):
    path = tmp_path / "input.xlsx"
    path.write_bytes(b"non-empty")
    monkeypatch.setitem(sys.modules, "insightpilot.ingestion._excel", None)
    with pytest.raises(ReaderUnavailableError):
        load_table(path)


def test_unexpected_failure_is_not_an_input_error(tmp_path, monkeypatch):
    def broken_reader(*args):
        raise RuntimeError("synthetic-private-marker")

    path = tmp_path / "input.csv"
    path.write_bytes(b"id")
    monkeypatch.setattr(_loader, "_csv", broken_reader)
    with pytest.raises(RuntimeError, match="Unexpected ingestion failure") as caught:
        load_table(path)
    assert "synthetic-private-marker" not in "".join(
        traceback.format_exception(caught.value)
    )


@pytest.mark.parametrize("merged", ["B1:C1", "B1:B2"])
def test_merged_header_rejected_only_on_selected_sheet(tmp_path, merged):
    path = tmp_path / "merged.xlsx"
    book = Workbook()
    good = book.active
    good.append(["id", "value"])
    good.append(["00042", 0])
    bad = book.create_sheet("Summary")
    bad.append(["id", "cost"])
    bad.append(["00042", 1])
    bad.merge_cells(merged)
    book.save(path)
    book.close()
    assert load_table(path).shape == (1, 2)
    reject(path, "header", sheet="Summary")
