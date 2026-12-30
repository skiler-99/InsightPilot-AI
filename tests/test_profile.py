from datetime import date
from decimal import Decimal

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from openpyxl import Workbook

from insightpilot.analytics import interpret, profile
from insightpilot.ingestion import load_table


def test_reference_counts_and_quartiles():
    frame = pd.DataFrame({"group": ["A", "A", "B", "C"], "n": [0, 0, 10, None]})
    original = frame.copy(deep=True)
    result = profile(frame)
    assert (result.rows, result.columns, result.cells) == (4, 2, 8)
    assert (result.missing_cells, result.rows_with_missing, result.duplicate_rows) == (
        1,
        1,
        1,
    )
    group, number = result.summaries
    assert group.distinct == 3 and group.numeric is None
    assert (number.missing_pct, number.non_null, number.distinct) == (25, 3, 2)
    stats = number.numeric
    assert float(stats.mean) == pytest.approx(10 / 3)
    assert (
        stats.count,
        stats.minimum,
        stats.q1,
        stats.median,
        stats.q3,
        stats.maximum,
    ) == (3, 0, 0, 0, 5, 10)
    pd.testing.assert_frame_equal(frame, original)


def test_empty_and_missing_are_different():
    source = pd.DataFrame({"n": pd.array([None, None], dtype="Int64")})
    column = profile(source).summaries[0]
    assert column.all_missing and not column.constant and column.distinct == 0
    assert column.numeric.count == 0 and column.numeric.mean is None
    empty = profile(source.iloc[:0])
    assert empty.cells == empty.duplicate_rows == 0
    assert empty.summaries[0].missing_pct is None
    assert not empty.summaries[0].all_missing


def test_mixed_excel_and_typed_equality(tmp_path):
    path = tmp_path / "mixed.xlsx"
    book = Workbook()
    for value in ("mixed", 1, True, "1", 1):
        book.active.append([value])
    book.save(path)
    book.close()
    data = load_table(path).data
    result = profile(data)
    assert result.summaries[0].numeric is None
    assert result.duplicate_rows == 1
    assert result.summaries[0].distinct == 3


def test_nonfinite_boolean_and_timestamp():
    frame = pd.DataFrame(
        {
            "n": [float("inf"), -float("inf"), 0, float("nan")],
            "flag": [True, False, True, False],
            "date": [pd.Timestamp("2025-01-01")] * 4,
        }
    )
    n, flag, time = profile(frame).summaries
    assert (n.missing, n.numeric.nonfinite, n.numeric.count, n.numeric.mean) == (
        1,
        2,
        1,
        0,
    )
    assert flag.numeric is time.numeric is None
    assert time.constant and not time.all_missing


def test_arrow_binary_and_exact_decimal(tmp_path):
    path = tmp_path / "typed.parquet"
    pq.write_table(
        pa.table(
            {
                "raw": [b"\xff", b"\xff", None],
                "amount": [
                    Decimal("10000000000000001.25"),
                    Decimal("10000000000000001.75"),
                    None,
                ],
                "day": [date(2024, 1, 1), None, None],
            }
        ),
        path,
    )
    frame = load_table(path).data
    before = frame.copy(deep=True)
    raw, amount, day = profile(frame).summaries
    assert raw.constant and raw.missing == 1 and raw.numeric is None
    assert amount.numeric.mean == Decimal("10000000000000001.50")
    assert amount.numeric.q1 == Decimal("10000000000000001.375")
    assert day.numeric is None
    pd.testing.assert_frame_equal(frame, before)


def test_preview_is_reversible_and_quality_stays_with_source(tmp_path):
    path = tmp_path / "amounts.csv"
    path.write_text("amount\n0\n10.5\nNA\n\n00042\n", encoding="utf8")
    frame = load_table(path).data
    before = frame.copy(deep=True)
    preview = interpret(frame.amount, "numeric")
    assert preview.failed.tolist() == [False, False, True, False, True]
    stats = profile(frame, {"amount": preview}).summaries[0]
    assert (stats.numeric.mean, stats.failures, stats.missing, stats.distinct) == (
        Decimal("5.25"),
        2,
        1,
        4,
    )
    assert profile(frame).summaries[0].numeric is None
    with pytest.raises(ValueError):
        profile(frame.iloc[1:], {"amount": preview})
    pd.testing.assert_frame_equal(frame, before)


def test_dates_are_strict():
    preview = interpret(
        pd.Series(["2024-02-29", "01/02/03", "2023-02-29", None]), "date"
    )
    assert preview.values.iloc[0] == date(2024, 2, 29)
    assert preview.failed.tolist() == [False, True, True, False]


@pytest.mark.parametrize(
    "label", ["ID", "Order ID", "user_id", "customerId", "Postal Code", "SKU"]
)
def test_identifiers_stay_text(label):
    with pytest.raises(ValueError):
        interpret(pd.Series(["00042"], name=label), "numeric")


def test_header_only(tmp_path):
    path = tmp_path / "header.csv"
    path.write_bytes(b"a,b")
    report = profile(load_table(path).data)
    assert (report.rows, report.columns, report.missing_cells) == (0, 2, 0)
    assert all(c.missing_pct is None and not c.constant for c in report.summaries)
