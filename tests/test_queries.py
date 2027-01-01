from dataclasses import replace
from datetime import date
from decimal import Decimal
from fractions import Fraction
from unittest.mock import Mock

import pandas as pd
import pytest

from insightpilot.ai.intent import QuestionError, recognize
from insightpilot.ai.providers import Engine, Provider, Source, propose
from insightpilot.analytics import interpret
from insightpilot.analytics.explore import fields_for, filter_rows
from insightpilot.dashboard.data import sample_orders
from insightpilot.database import local
from insightpilot.database.mysql import read_approved_orders
from insightpilot.semantic.catalog import Catalog, Role


def ask(catalog, question, prior=None):
    parsed = recognize(question, prior)
    intent = propose(Provider(Engine.RULES), Source.UPLOAD, parsed)
    return local.execute(catalog, catalog.plan(intent))


@pytest.mark.parametrize(
    "north,total,expected",
    [(False, 61201, [42943, 18258]), (True, 14183, [9794, 4389])],
)
def test_month_followup_and_filter(north, total, expected):
    source = sample_orders()
    fields = fields_for(source, {})
    mask = filter_rows(
        source.index, category=(source.Region, ["North"]) if north else None
    )
    catalog = Catalog(source, source[mask], fields, {})
    intent = recognize("What is total revenue?")
    answer = ask(catalog, "total sales")
    assert answer.total.value == total == source[mask].Revenue.sum()
    follow = ask(catalog, "Break that down by month", intent)
    assert [v.label for v in follow.groups] == ["2026-01", "2026-02"]
    assert [v.value for v in follow.groups] == expected
    assert follow.total.value == total
    assert follow.total.start == date(2026, 1, 1) and follow.total.end == date(
        2026, 2, 11
    )
    assert "LIMIT ?" in follow.sql and "North" not in follow.sql
    assert ask(catalog, "by region", intent).groups[0].value == int(
        source[mask].groupby("Region").Revenue.sum().iloc[0]
    )
    catalog.current = source
    assert ask(catalog, "total revenue").total.value == 61201


def test_duplicate_policy_and_distinct():
    source = sample_orders()
    cat = Catalog(source, source, fields_for(source, {}), {})
    assert ask(cat, "row count").total.value == 170
    assert ask(cat, "distinct orders").total.value == 168
    result = ask(cat, "revenue without duplicates")
    assert result.total.value == 61201 and result.total.unique_sum == 60390
    assert result.total.value - result.total.unique_sum == 811


def test_second_table_exclusions_precision_and_sql_boundary():
    label = "price; SELECT * --"
    source = pd.DataFrame(
        {
            label: [Decimal("0.00"), Decimal("5.01"), None, Decimal("2.00")],
            "Region": ["NA", "NA", "other", None],
            "Order ID": ["00042", "00042", None, "NA"],
        }
    )
    original = source.copy(deep=True)
    cat = Catalog(source, source, fields_for(source, {}), {Role.REVENUE: label})
    answer = ask(cat, "average revenue")
    assert answer.total.value == Fraction(701, 300)
    assert answer.total.valid == 3 and label not in answer.sql and ";" not in answer.sql
    assert ask(cat, "distinct orders").total.value == 2
    group = ask(cat, "total revenue by region")
    assert group.total.rows == 3 and group.total.valid == 2 and group.rows == 4
    assert [v.value for v in group.groups] == [Decimal("5.01"), None]
    assert group.groups[0].label == "NA"
    cat.current = source.iloc[:1]
    assert ask(cat, "total revenue").total.value == 0
    cat.current = source.iloc[2:3]
    assert ask(cat, "total revenue").total.value is None
    assert ask(cat, "distinct orders").total.value is None
    cat.current = source.iloc[:0]
    assert ask(cat, "row count").total.value == 0
    assert ask(cat, "average revenue by region").total.value is None
    pd.testing.assert_frame_equal(source, original)


def test_csv_failures_and_typed_repeats():
    data = pd.DataFrame(
        {
            "Revenue": ["0", "NA", "4", "4", "4", None],
            "mixed": [0, 0, True, 1, 1, None],
        },
        dtype=object,
    )
    views = {"Revenue": interpret(data.Revenue, "numeric")}
    cat = Catalog(data, data, fields_for(data, views), {})
    result = ask(cat, "revenue without duplicates")
    assert (result.total.valid, result.total.value, result.total.unique_sum) == (
        4,
        12,
        8,
    )


def test_no_execution_of_invalid_plan(monkeypatch):
    data = sample_orders()
    catalog = Catalog(data, data, fields_for(data, {}), {})
    plan = catalog.plan(recognize("total revenue"))
    monkeypatch.setattr(
        local, "_connect", lambda: pytest.fail("invalid request reached SQL")
    )
    for invalid in [
        "select 1",
        replace(plan, limit=-1),
        replace(plan, operation="DROP"),
        replace(plan, measure=0),
    ]:
        with pytest.raises(QuestionError):
            local.execute(catalog, invalid)


def test_fresh_connections_and_configuration():
    with local._connect() as db:
        flags = db.execute(
            "SELECT current_setting('enable_external_access'),current_setting('autoload_known_extensions'),current_setting('autoinstall_known_extensions'),current_setting('python_enable_replacements'),current_setting('lock_configuration'),current_setting('threads')"
        ).fetchone()
        assert db.execute(
            "SELECT current_setting('temp_directory'), current_setting('max_temp_directory_size')"
        ).fetchone() == ("", "0 bytes")
        assert flags == (False, False, False, False, True, 1)
    with pytest.raises(local.duckdb.Error):
        db.execute("SELECT 1")


def test_result_and_precision_limits():
    data = pd.DataFrame(
        {
            "Date": pd.date_range("2000-01-01", periods=121, freq="MS"),
            "Revenue": [Decimal("1E40")] * 121,
        }
    )
    cat = Catalog(data, data, fields_for(data, {}), {})
    with pytest.raises(QuestionError, match="precision"):
        ask(cat, "total revenue")
    with pytest.raises(QuestionError, match="120"):
        ask(cat, "row count by month")


@pytest.mark.parametrize("failure", [1, 2, 3])
def test_lockdown_failure_closes_before_registration(monkeypatch, failure):
    db = Mock()
    problem = RuntimeError("lockdown failed")
    db.execute.side_effect = [None] * (failure - 1) + [problem]
    monkeypatch.setattr(local.duckdb, "connect", Mock(return_value=db))
    with pytest.raises(RuntimeError) as caught:
        local._connect()
    assert caught.value is problem
    db.close.assert_called_once()
    db.register.assert_not_called()


def test_incomplete_lockdown_rejects_connection(monkeypatch):
    db = Mock()
    db.execute.return_value.fetchall.return_value = [("", "0 bytes", True, False)]
    monkeypatch.setattr(local.duckdb, "connect", Mock(return_value=db))
    with pytest.raises(QuestionError, match="safety"):
        local._connect()
    db.close.assert_called_once()


def test_mysql_projection_and_cleanup():
    db = Mock()
    cursor = db.cursor.return_value
    cursor.fetchmany.return_value = [
        ("00042", date(2026, 1, 1), "East", Decimal("1.2"))
    ]
    frame = read_approved_orders(lambda: db)
    assert list(cursor.fetchmany.return_value[0]) == frame.iloc[0].tolist()
    db.start_transaction.assert_called_once_with(readonly=True)
    sql, params = cursor.execute.call_args.args
    assert sql.startswith("SELECT ") and "approved_orders" in sql and params == (50001,)
    db.rollback.assert_called_once()
    db.close.assert_called_once()
    cursor.execute.side_effect = RuntimeError("private-marker")
    with pytest.raises(QuestionError, match="unavailable") as error:
        read_approved_orders(lambda: db)
    assert "private-marker" not in str(error.value)
    assert db.rollback.call_count == 2 and cursor.close.call_count == 2
