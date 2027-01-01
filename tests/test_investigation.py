from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics import investigation as engine
from insightpilot.analytics.explore import fields_for
from insightpilot.analytics.investigation import Interval, investigate
from insightpilot.dashboard.data import sample_orders
from insightpilot.semantic.catalog import Catalog, Role

JAN = Interval(date(2026, 1, 1), date(2026, 1, 11))
FEB = Interval(date(2026, 2, 1), date(2026, 2, 11))


def catalog(frame):
    return Catalog(frame, frame, fields_for(frame, {}), {})


def study(data):
    return investigate(catalog(data), JAN, FEB)


def test_reference_against_independent_pandas():
    frame = sample_orders()
    original = frame.copy(deep=True)
    result = study(frame)
    a = frame.loc[frame["Order date"].between(JAN.start, JAN.end)]
    b = frame.loc[frame["Order date"].between(FEB.start, FEB.end)]
    assert (result.before.revenue, result.after.revenue, result.change) == (
        13469,
        18258,
        4789,
    )
    assert int(a.Revenue.sum()) == result.before.revenue
    assert int(b.Revenue.sum()) == result.after.revenue
    assert result.before.repeats == a.duplicated().sum() == 2
    assert result.before.rows == 46 and result.after.rows == 44
    assert result.before.observed == result.after.observed == 11
    assert result.percent == Fraction(478900, 13469)
    assert len(result.trace) == 6 and result.stop.startswith("Complete")
    region, category = result.breakdowns
    assert {c.label: c.change for c in region.contributions} == {
        "North": 2095,
        "South": 1987,
        "East": 552,
        "West": 155,
    }
    for part in (region, category):
        expected = (
            b.groupby(part.column).Revenue.sum() - a.groupby(part.column).Revenue.sum()
        )
        assert {
            c.label: int(c.change) for c in part.contributions
        } == expected.to_dict()
        assert (
            sum(c.change for c in part.contributions) == result.change
            and part.residual == 0
        )
    pd.testing.assert_frame_equal(frame, original)
    cat = catalog(frame)
    cat.current = frame[frame.Region == "North"]
    north = investigate(cat, JAN, FEB)
    assert (north.before.revenue, north.after.revenue) == (2294, 4389)
    unequal = investigate(
        catalog(frame),
        Interval(JAN.start, date(2026, 1, 31)),
        Interval(FEB.start, date(2026, 2, 28)),
    )
    assert (unequal.before.revenue, unequal.after.revenue) == (42943, 18258)
    assert any("Unequal" in w for w in unequal.warnings)
    assert any("11 of 28" in w for w in unequal.warnings)


@pytest.mark.parametrize("start", [0, -4])
def test_sparse_negative_missing_and_absent_groups(start):
    data = pd.DataFrame(
        {
            "Date": [JAN.start, JAN.end, FEB.start, FEB.end, None],
            "Revenue": [
                Decimal(start),
                Decimal(0),
                Decimal("1.55"),
                Decimal("-0.25"),
                Decimal(500),
            ],
            "Region": ["A", None, "B", None, "C"],
            "Category": ["C", "C", "C", "C", "C"],
        }
    )
    result = study(data)
    assert result.undated == 1 and result.before.revenue == start
    assert result.after.revenue == Decimal("1.30") and result.percent is None
    assert result.change == Decimal("1.30") - start and result.before.observed == 2
    assert result.before.window.days == 11 and result.warnings
    region = result.breakdowns[0]
    items = {c.label: c for c in region.contributions}
    assert items["A"].status == "Absent" and items["A"].change == -start
    assert items["B"].status == "New" and items["B"].change == Decimal("1.55")
    assert items[None].change == Decimal("-0.25") and region.residual == 0


def test_missing_measure_vs_absent_and_limited_breakdown():
    data = pd.DataFrame(
        {
            "Date": [JAN.start, JAN.end, FEB.start, FEB.end],
            "Revenue": [0, None, 4, 7],
            "Region": ["A", "B", "A", "B"],
        }
    )
    result = study(data)
    assert result.before.missing == result.before.excluded == 1
    assert result.before.revenue == 0 and result.change == 11
    assert result.breakdowns[0].unresolved == 1 and result.breakdowns[0].residual == 7
    assert result.stop.startswith("Limited")
    data.loc[0, "Revenue"] = None
    result = study(data)
    assert result.before.revenue is None and result.before.rows == 2
    assert (
        result.change is None
        and not result.breakdowns
        and result.stop.startswith("Stopped early")
    )
    no_rows = study(data.iloc[2:])
    assert no_rows.before.rows == 0 and no_rows.before.revenue is None


def test_cardinality_residual_and_mapping():
    data = pd.DataFrame(
        {
            "Date": [JAN.end] + [FEB.start] * 24,
            "Value!": [1] + list(range(24)),
            "Region": ["r0"] + [f"r{i}" for i in range(24)],
        }
    )
    cat = catalog(data)
    cat.mapping = {Role.REVENUE: "Value!"}
    result = investigate(cat, JAN, FEB)
    part = result.breakdowns[0]
    assert part.omitted == 4 and len(part.contributions) == 20
    assert (
        sum(c.change for c in part.contributions) + part.residual
        == result.change
        == 275
    )
    assert result.stop.startswith("Limited")


def test_invalid_windows_and_deadline(monkeypatch):
    cat = catalog(sample_orders())
    with pytest.raises(QuestionError):
        Interval(FEB.end, FEB.start)
    with pytest.raises(QuestionError):
        investigate(cat, FEB, JAN)
    with pytest.raises(QuestionError):
        investigate(cat, JAN, Interval(JAN.end, FEB.end))
    monkeypatch.setattr(engine, "MAX_SECONDS", 0)
    with pytest.raises(QuestionError, match="time limit"):
        investigate(cat, JAN, FEB)
    monkeypatch.setattr(engine, "MAX_SECONDS", 10)
    monkeypatch.setattr(engine, "MAX_STEPS", 1)
    with pytest.raises(QuestionError, match="query limit"):
        investigate(cat, JAN, FEB)


def test_investigation_ui_scope_and_reset():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()

    def click(label):
        next(w for w in app.button if w.label == label).click().run()
        assert not app.exception

    click("Load sample data")
    app.radio[0].set_value("Investigate").run()
    click("Run investigation")
    assert app.warning and "study" not in app.session_state
    sample = "Compare Jan 1–11 with Feb 1–11, 2026"
    click(sample)
    assert [m.value for m in app.metric[-3:]] == ["13,469", "18,258", "+4,789"]
    assert app.dataframe[1].value.Contribution.tolist() == [
        "+2,095",
        "+1,987",
        "+552",
        "+155",
    ]
    assert app.code
    app.radio[0].set_value("Overview").run()
    app.radio[0].set_value("Investigate").run()
    assert app.code and app.metric[-1].value == "+4,789"
    app.multiselect[0].select("North").run()
    assert "study" not in app.session_state and not app.code
    click(sample)
    assert [m.value for m in app.metric[-3:]] == ["2,294", "4,389", "+2,095"]
    click("Reset investigation")
    assert "study" not in app.session_state and not app.code
