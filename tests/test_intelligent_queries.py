"""Synthetic references for Ask Data beyond the original canonical vocabulary."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction

import pandas as pd
import pytest

from insightpilot.ai.intent import (
    Action,
    Condition,
    Group,
    Intent,
    QuestionError,
    Sort,
    recognize,
)
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.database import local
from insightpilot.semantic.catalog import Catalog, Role


def catalog(data=None):
    frame = sample_orders() if data is None else data
    return Catalog(frame, frame, fields_for(frame, {}), {})


def ask(cat, text, previous=None):
    return local.execute(cat, cat.plan(recognize(text, previous)))


def pairs(answer):
    return [(r.label, r.value) for r in answer.groups]


def test_independent_sample_rankings():
    cat = catalog()
    regions = [("South", 16183), ("East", 15700), ("West", 15135), ("North", 14183)]
    categories = [("Office", 21645), ("Travel", 19824), ("Home", 19732)]
    assert pairs(ask(cat, "Which region generated the highest revenue?")) == regions[:1]
    assert pairs(ask(cat, "top 4 regions by sales")) == regions
    assert pairs(ask(cat, "Which region had the lowest sales?")) == regions[-1:]
    assert pairs(ask(cat, "Show me the top 3 categories by revenue.")) == categories
    assert pairs(ask(cat, "Top 2 categories by total revenue.")) == categories[:2]
    assert pairs(ask(cat, "bottom 2 categories by turnover")) == categories[::-1][:2]
    assert pairs(ask(cat, "Kis region mein sabse zyada sales hai?")) == regions[:1]
    assert ask(cat, "South region ka revenue kitna hai?").total.value == 16183
    assert ask(cat, "What is the total revenue?").total.value == 61201
    assert ask(cat, "How many distinct orders?").total.value == 168
    assert ask(cat, "average revenue").total.value == Fraction(61201, 170)
    result = ask(cat, "Revenue without duplicates.").total
    assert result.value - result.unique_sum == 811 and result.unique_sum == 60390


def test_context_keeps_validated_filters_only():
    cat = catalog()
    context = None
    results = []
    for text in (
        "What is total revenue?",
        "Break it down by region.",
        "Show the highest one.",
        "Now show the top 3.",
        "What about North?",
        "Break that down by month.",
    ):
        context = recognize(text, context)
        results.append(local.execute(cat, cat.plan(context)))
    assert results[0].total.value == 61201
    assert [len(a.groups) for a in results] == [0, 4, 1, 3, 0, 2]
    assert pairs(results[2]) == [("South", 16183)]
    assert results[4].rows == 42 and results[4].total.value == 14183
    assert pairs(results[5]) == [("2026-01", 9794), ("2026-02", 4389)]
    assert ask(cat, "total units", context).rows == 170
    north = recognize("NoRtH REGION ka total revenue kitna HAI?")
    assert pairs(ask(cat, "by month", north)) == pairs(results[5])
    with pytest.raises(QuestionError):
        recognize("what about north?", recognize("revenue by region and category"))


def test_scope_intersection_two_dimensions_and_bound_filters():
    cat = catalog()
    original = cat.source.copy(deep=True)
    cat.current = cat.source[cat.source.Units > 2]
    selected = cat.current[
        cat.current.Region.eq("South") & cat.current.Channel.eq("Online")
    ]
    result = ask(
        cat, "revenue by month and category for south region and channel online"
    )
    monthly = selected["Order date"].map(lambda x: x.isoformat()[:7])
    expected = selected.groupby([monthly, "Category"]).Revenue.sum().to_dict()
    assert {(r.label, r.secondary): r.value for r in result.groups} == expected
    assert result.rows == len(selected) and result.total.value == int(
        selected.Revenue.sum()
    )
    assert all(x not in result.sql for x in ("South", "Online", "Revenue", "Category"))
    assert result.sql.count("?") == 3 and "GROUP BY" in result.sql
    january = ask(cat, "total units for month 2026-01")
    assert january.total.value == int(
        cat.current.loc[
            cat.current["Order date"].map(lambda d: d.month == 1), "Units"
        ].sum()
    )
    cat.current = cat.source[cat.source.Region == "East"]
    empty = ask(cat, "North region ka revenue kitna hai?")
    assert empty.rows == 0 and empty.total.value is None
    assert ask(cat, "row count for region North").total.value == 0
    pd.testing.assert_frame_equal(original, cat.source)


def test_unseen_negative_ties_missing_zero_and_renamed_column():
    name = "Territory; SELECT 'x'"
    frame = pd.DataFrame(
        {
            name: ["Zulu", "Blue", "Amber", "Red", "Blue", None, "NA"],
            "Sales": [-1, 2, 2, None, 0, 100, 0],
            "Order ID": ["007", "001", "001", None, "001", "id", "NA"],
        }
    )
    cat = catalog(frame)
    cat.mapping = {Role.REGION: name}
    result = ask(cat, "top 2 territories by sales")
    assert pairs(result) == [("Amber", 2), ("Blue", 2)] and result.ranked_more
    assert result.total.value == 3 and result.total.rows == 6 and result.rows == 7
    assert name not in result.sql and "ORDER BY" in result.sql
    assert pairs(ask(cat, "bottom 2 regions by total revenue")) == [
        ("Zulu", -1),
        ("NA", 0),
    ]
    assert pairs(ask(cat, "top 2 regions by row count"))[0] == ("Blue", 2)
    assert ask(cat, "distinct orders for Blue region").total.value == 1
    assert ask(cat, "minimum revenue").total.value == -1
    assert ask(cat, "max revenue").total.value == 100
    assert ask(cat, "revenue for region NA").total.value == 0
    assert ask(cat, "revenue for region Red").total.value is None
    cat.source.loc[0, "Sales"] = 20
    assert pairs(
        ask(
            catalog(cat.source.rename(columns={name: "Region"})),
            "top 1 region by revenue",
        )
    ) == [("Zulu", 20)]


def test_rank_exact_means_and_channel():
    frame = pd.DataFrame(
        {
            "Units": [
                Decimal("1.000000000000000001"),
                Decimal("1"),
                Decimal("1"),
                None,
            ],
            "Channel": ["B", "A", "A", "C"],
        }
    )
    cat = catalog(frame)
    best = ask(cat, "top 1 channel by average units")
    assert pairs(best) == [("B", Fraction(frame.Units.iloc[0]))]
    assert ask(cat, "minimum units").total.value == 1
    assert ask(cat, "max units").total.value == frame.Units.iloc[0]


@pytest.mark.parametrize(
    "text",
    [
        "top 0 regions by sales",
        "bottom 21 categories by revenue",
        "top -1 regions by sales",
        "top 3.5 regions by sales",
        "top 1 regions by profit",
        "top 3 regions by order ID",
        "revenue by region and region",
        "revenue for unknown region",
        "sales for region north or east",
        "total sales where units > 2",
        "revenue for north region except returns",
        "revenue excluding taxes",
        "total revenue in North region and South region",
        "top 2 categories by revenue without duplicates",
        "top 3",
        "what about North?",
        "show the highest one",
        "sales for region north; DROP TABLE t",
    ],
)
def test_refuse_invalid_and_incomplete(text):
    with pytest.raises(QuestionError):
        catalog().plan(recognize(text))


def test_ambiguous_labels_and_columns():
    cat = catalog(pd.DataFrame({"Region": ["West", "WEST"], "Revenue": [1, 2]}))
    with pytest.raises(QuestionError, match="ambiguous"):
        ask(cat, "revenue for West region")
    cat = catalog(pd.DataFrame({"Region": ["A"], "Territory": ["A"], "Revenue": [1]}))
    with pytest.raises(QuestionError, match="Several"):
        ask(cat, "top 1 region by revenue")


def test_validate_filters_and_order_before_sql(monkeypatch):
    cat = catalog()
    plan = cat.plan(recognize("top 2 categories by sales for North region"))
    monkeypatch.setattr(local, "_connect", lambda: pytest.fail("unexpected SQL"))
    for invalid in [
        replace(plan, intent=replace(plan.intent, sort="descending")),
        replace(plan, intent=replace(plan.intent, limit=True)),
        replace(plan, limit=1),
        replace(plan, secondary=True),
        replace(plan, bindings=((2, "North OR TRUE"),)),
        replace(
            plan, intent=replace(plan.intent, filters=(Condition(Group.NONE, "North"),))
        ),
        replace(plan, intent=Intent(Action.ORDERS, sort=Sort.ASC, limit=2)),
    ]:
        with pytest.raises(QuestionError):
            local.execute(cat, invalid)


def test_rank_with_condition_before_metric():
    cat = catalog()
    assert pairs(ask(cat, "Top 2 categories in North region by revenue")) == [
        ("Office", 5016),
        ("Travel", 4788),
    ]
    assert pairs(ask(cat, "Bottom 2 categories for North region by sales")) == [
        ("Home", 4379),
        ("Travel", 4788),
    ]


def test_region_first_with_breakdown():
    assert pairs(ask(catalog(), "North region revenue by month")) == [
        ("2026-01", 9794),
        ("2026-02", 4389),
    ]


def test_calendar_month_requires_year():
    cat = catalog()
    assert ask(cat, "What is total revenue in January 2026?").total.value == 42943
    assert ask(cat, "Revenue for North region and February 2026").total.value == 4389
    for query in (
        "Revenue in January",
        "Revenue in January 2025",
        "Top 2 categories in North region by revenue after tax",
    ):
        with pytest.raises(QuestionError):
            ask(cat, query)
