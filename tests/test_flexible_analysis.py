"""Independent numerical and state tests for bounded questions."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai import providers
from insightpilot.ai.intent import (
    Action,
    Condition,
    Field,
    Group,
    Intent,
    Operator,
    QuestionError,
)
from insightpilot.analytics.answers import Chart, explanation, recommend, resolve
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.database import local
from insightpilot.semantic.catalog import Catalog, Role


def catalog(frame=None):
    df = sample_orders() if frame is None else frame
    return Catalog(df, df, fields_for(df, {}), {})


def ask(cat, text, prior=(None, None)):
    intent, reuse = resolve(text, *prior)
    plan = cat.plan(intent)
    return plan, prior[1] if reuse else local.execute(cat, plan)


def test_verified_pronouns_and_share():
    cat = catalog()
    first = ask(cat, "What is total revenue?")
    winner = ask(cat, "Which region contributed the most?", first)
    share = ask(cat, "What percentage did it contribute?", winner)
    assert share[1] is winner[1]
    summary = explanation(*share)
    expected = cat.current.groupby("Region").Revenue.sum()
    assert (
        "South" in summary
        and "16,183" in summary
        and f"{expected.max() / expected.sum():.2%}" in summary
    )
    pair = ask(cat, "Compare it with North.", share)
    assert [(r.label, r.value) for r in pair[1].groups] == [
        ("North", 14183),
        ("South", 16183),
    ]
    assert "+2,000" in explanation(*pair)
    months = ask(cat, "Break that down by month.", pair)
    assert recommend(months[0].intent) is Chart.GROUPED
    assert {(r.label, r.secondary): r.value for r in months[1].groups} == {
        (d, region): int(amount)
        for (d, region), amount in cat.current[
            cat.current.Region.isin(["North", "South"])
        ]
        .groupby([cat.current["Order date"].map(lambda d: d.isoformat()[:7]), "Region"])
        .Revenue.sum()
        .items()
    }


def test_changed_source_and_ties_clarify():
    cat = catalog(
        pd.DataFrame(
            {
                "Net sales": [17, 20, -3, None, 0],
                "Territory": ["Fox", "Owl", "Owl", "Bat", "Eel"],
            }
        )
    )
    first = ask(cat, "Which region had the highest sales?")
    assert first[1].first_tied and "tied" in explanation(*first)
    for q in ("What percentage did it contribute?", "Compare it with Owl"):
        with pytest.raises(QuestionError):
            ask(cat, q, first)
        with pytest.raises(QuestionError):
            ask(cat, q)
    changed = cat.source.copy()
    changed.loc[0, "Net sales"] = 51
    second = ask(catalog(changed), "Which region had the highest sales?")
    assert "Fox" in explanation(*second) and "75.00%" in explanation(*second)
    assert cat.source["Net sales"].iloc[0] == 17
    negative = ask(
        catalog(pd.DataFrame({"Sales": [-3, 1], "Region": ["A", "B"]})),
        "top 1 region by sales",
    )
    assert "%" not in explanation(*negative)
    with pytest.raises(QuestionError):
        ask(cat, "What percentage did it contribute?", negative)


def test_custom_columns_intersection_bounds_and_precision():
    df = pd.DataFrame(
        {
            "A; DROP TABLE x": [
                Decimal("0"),
                Decimal("1.001"),
                None,
                Decimal("1.002"),
                Decimal("5.001"),
            ],
            "Quantity": [2, 3, 3, 5, 7],
            "Area": ["A", "B", "C", "B", "A"],
            "Date": [
                date(2025, 12, 31),
                date(2026, 1, 1),
                None,
                date(2026, 1, 2),
                date(2026, 1, 3),
            ],
        }
    )
    cat = catalog(df)
    cat.mapping = {Role.REVENUE: df.columns[0], Role.REGION: "Area"}
    original = df.copy(deep=True)
    cat.current = df.iloc[:4]
    _, a = ask(
        cat, "Total units where revenue between 1.001 and 1.002 and region in A, B"
    )
    assert a.rows == 2 and a.total.value == 8
    assert a.sql.count("?") == 5 and "BETWEEN ? AND ?" in a.sql and "IN (?, ?)" in a.sql
    assert all(name not in a.sql for name in ["DROP", "Area", "Quantity", "1.001"])
    assert ask(cat, "Revenue where units > 3")[1].total.value == Decimal("1.002")
    assert ask(cat, "Revenue where units < 3")[1].total.value == 0
    assert ask(cat, "Revenue where date after 2026-01-01")[1].total.value == Decimal(
        "1.002"
    )
    assert ask(cat, "Revenue where date before 2026-01-02")[1].total.value == Decimal(
        "1.001"
    )
    assert ask(cat, "Revenue where date on 2026-01-01")[1].total.value == Decimal(
        "1.001"
    )
    assert ask(cat, "Revenue for 2026")[1].total.value == Decimal("2.003")
    assert ask(cat, "Revenue for 2024")[1].total.value is None
    pd.testing.assert_frame_equal(df, original)


@pytest.mark.parametrize(
    "text",
    [
        "Revenue where units between 4 and 2",
        "Revenue where units > 2 or units < 5",
        "Revenue where units above NaN",
        "Revenue where date on 2026-02-30",
        "Revenue where units above 2 and units below 5",
        "Revenue in January",
        "Revenue for region in North, North",
        "Revenue for region in North, Unknown",
        "Revenue for region in East, West, North, South, West, East",
        "Revenue for region in North, West and units above 1 and date before 2026-02-01",
        "Revenue where units >= 2",
        "Revenue for 2026 and January 2026",
        "Revenue where region is North or East",
        "Profit for South",
    ],
)
def test_invalid_conditions_do_not_run(text, monkeypatch):
    monkeypatch.setattr(local, "_connect", lambda: pytest.fail("Unexpected SQL"))
    with pytest.raises(QuestionError):
        ask(catalog(), text)


def test_forged_typed_plan(monkeypatch):
    cat = catalog()
    plan = cat.plan(resolve("Sales where units above 1")[0])
    (binding,) = plan.bindings
    monkeypatch.setattr(local, "_connect", lambda: pytest.fail("Unexpected SQL"))
    for bad in (
        replace(binding, op=">"),
        replace(binding, values=(True,)),
        replace(binding, column=True),
        replace(binding, values=(Decimal(2),)),
    ):
        with pytest.raises(QuestionError):
            local.execute(cat, replace(plan, bindings=(bad,)))
    for clause in (
        Condition(Field.UNITS, "1", "="),
        Condition(Field.REVENUE, "1", Operator.IN, ("2",)),
        Condition(Group.CATEGORY, "Office", Operator.LT),
        Condition(Field.UNITS, "1", Operator.BETWEEN),
    ):
        with pytest.raises(QuestionError):
            cat.plan(Intent(Action.REVENUE, filters=(clause,)))


def widget(elements, label):
    return next(w for w in elements if w.label == label)


def click(app, label):
    widget(app.button, label).click().run()
    assert not app.exception


def start():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=30
    ).run()
    click(app, "Load sample data")
    app.radio[0].set_value("Ask Data").run()
    return app


def submit(app, text):
    widget(app.text_input, "Business question").set_value(text)
    click(app, "Ask")


def test_followup_session_date_and_chart_reset(monkeypatch, caplog):
    monkeypatch.setattr(providers, "_request", lambda *_: pytest.fail("network"))
    app = start()
    submit(app, "What is total revenue?")
    submit(app, "Which region contributed the most?")
    submit(app, "What percentage did it contribute?")
    assert any("26.44%" in w.value for w in app.text)
    second = start()
    submit(second, "Compare it with North.")
    assert "ask_answer" not in second.session_state
    submit(app, "Compare it with North.")
    assert app.get("plotly_chart")
    submit(app, "Break that down by month.")
    assert len(app.dataframe[0].value) == 4 and app.get("plotly_chart")
    app.date_input[0].set_value((date(2026, 1, 1), date(2026, 1, 11))).run()
    assert "ask_answer" not in app.session_state
    submit(app, "Compare it with North.")
    assert not app.code
    submit(app, "Total revenue")
    app.radio[0].set_value("Overview").run()
    app.radio[0].set_value("Ask Data").run()
    assert app.metric[-1].value == "13,469"
    click(app, "Reset filters")
    assert not app.date_input[0].value and not app.code
    assert "created with a default value" not in caplog.text


def test_three_requested_regions_with_one_filtered_out():
    cat = catalog()
    question = "compare revenue by region in north, south, west"
    assert "missing group" not in explanation(*ask(cat, question))
    cat.current = cat.source[cat.source.Region != "West"]
    plan, answer = ask(cat, question)
    assert len(answer.groups) == 2
    assert "missing group" in explanation(plan, answer)
    assert "+2,000" not in explanation(plan, answer)


@pytest.mark.parametrize("outcome", ["incorrect", "failure"])
def test_flexible_command_fails_on_bad_supported_outcome(monkeypatch, outcome):
    import sys

    from insightpilot.evaluation import flexible

    rows = [
        {"outcome": "clarification" if c.expected is None else "correct"}
        for c in flexible.CASES
    ]
    index = next(i for i, c in enumerate(flexible.CASES) if c.expected is not None)
    rows[index]["outcome"] = outcome
    monkeypatch.setattr(sys, "argv", ["flexible"])
    monkeypatch.setattr(flexible, "measure", lambda *_: rows)
    monkeypatch.setattr(flexible, "summary", lambda _: {})
    with pytest.raises(SystemExit) as exc:
        flexible.main()
    assert exc.value.code == 1
