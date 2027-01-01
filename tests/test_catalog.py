from dataclasses import replace

import pandas as pd
import pytest

from insightpilot.ai.intent import Action, Group, Intent, QuestionError, recognize
from insightpilot.analytics import interpret, profile
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.semantic.catalog import Catalog, Operation, Role


def test_sample_contract_independent_reference():
    frame = sample_orders()
    assert frame.shape == (170, 8)
    assert frame.size == 1360 and frame.isna().sum().sum() == 40
    assert frame.duplicated().sum() == 2 and frame["Order ID"].nunique() == 168
    assert frame.Revenue.sum() == 61201
    unique = frame.drop_duplicates().Revenue.sum()
    assert unique == 60390 and frame.Revenue.sum() - unique == 811
    north = frame[frame.Region == "North"]
    assert (
        north.shape == (42, 8) and north.size == 336 and north.isna().sum().sum() == 10
    )
    assert north.Revenue.sum() == 14183
    for table, expected in [(frame, [42943, 18258]), (north, [9794, 4389])]:
        assert (
            table.groupby(table["Order date"].map(lambda d: d.month))
            .Revenue.sum()
            .tolist()
            == expected
        )
        assert profile(table).duplicate_rows == table.duplicated().sum()


def test_mapping_ambiguity_and_compatibility():
    data = pd.DataFrame({"Sales": [1], "Revenue": [2], "Key": [3], "Price ($)": ["15"]})
    catalog = Catalog(data, data, fields_for(data, {}), {})
    total = recognize("total sales")
    with pytest.raises(QuestionError, match="Several"):
        catalog.plan(total)
    for invalid in ("Key", "Price ($)", "Missing"):
        catalog.mapping = {Role.REVENUE: invalid}
        with pytest.raises(QuestionError):
            catalog.plan(total)
    catalog.fields = fields_for(
        data, {"Price ($)": interpret(data["Price ($)"], "numeric")}
    )
    catalog.mapping = {Role.REVENUE: "Price ($)"}
    plan = catalog.plan(total)
    assert plan.measure == 3 and catalog.measure(plan).tolist() == [15]
    assert plan.metric.unit == "Currency unspecified"
    assert plan == catalog.plan(recognize("what is total revenue?"))


def test_forged_operations_and_identifiers_are_rejected():
    data = sample_orders()
    catalog = Catalog(data, data, fields_for(data, {}), {})
    plan = catalog.plan(Intent(Action.REVENUE, Group.MONTH))
    for change in (
        dict(operation=Operation.ROWS),
        dict(operation="Sum"),
        dict(measure=0),
        dict(measure=True),
        dict(dimension=77),
        dict(limit=121),
        dict(intent=Intent("SQL")),
    ):
        with pytest.raises(QuestionError):
            catalog.validate(replace(plan, **change))
    assert catalog.plan(recognize("row count")).measure is None
    assert catalog.plan(recognize("distinct orders")).operation is Operation.DISTINCT


@pytest.mark.parametrize(
    "text",
    [
        "profit",
        "orders",
        "by month",
        "why did revenue rise",
        "sales; DROP TABLE x",
        "sales where x=1",
        "row count limit 999",
        "revenue by region desc",
        "revenue by month by category",
    ],
)
def test_clarify_instead_of_guessing(text):
    with pytest.raises(QuestionError):
        recognize(text)


def test_confirmed_numeric_measure_and_followup_are_aligned():
    data = pd.DataFrame(
        {
            "Revenue": ["00042", "NA", "0", None, "5"],
            "Region": ["A", "B", "B", "B", "B"],
        }
    )
    original = data.copy(deep=True)
    subset = data.iloc[1:]
    catalog = Catalog(data, subset, fields_for(data, {}), {})
    with pytest.raises(QuestionError):
        catalog.plan(recognize("total revenue"))
    view = interpret(data.Revenue, "numeric")
    catalog.fields = fields_for(data, {"Revenue": view})
    plan = catalog.plan(recognize("by region", recognize("average revenue")))
    assert catalog.measure(plan).dropna().tolist() == [0, 5]
    assert catalog.dimension(plan).tolist() == ["B"] * 4
    pd.testing.assert_frame_equal(data, original)
