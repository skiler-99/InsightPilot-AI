from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.semantic.catalog import Catalog
from insightpilot.simulation.revenue import simulate


def catalog(data, current=None):
    return Catalog(data, data if current is None else current, fields_for(data, {}), {})


def test_historical_and_filtered_reference():
    data = sample_orders()
    original = data.copy(deep=True)
    full = catalog(data)
    assert simulate(full, 0, 0).value == 61201
    result = simulate(full, "+10", "-5")
    assert result.factor == Decimal("1.045") and result.percent == Decimal("4.5")
    assert result.value == Decimal("63955.045") and result.change == Decimal("2754.045")
    assert result.dates[1].isoformat() == "2026-02-11"
    north = simulate(catalog(data, data[data.Region == "North"]), 10, -5)
    assert north.baseline == 14183 and north.value == Decimal("14821.235")
    pd.testing.assert_frame_equal(original, data)


@pytest.mark.parametrize("base", [0, -25, 25])
def test_decimal_changes_and_nonpositive_denominators(base):
    data = pd.DataFrame({"Sales": [base, None]})
    case = simulate(catalog(data), "-12.50", 20)
    assert case.value == Decimal(base) * Decimal("1.05")
    assert case.excluded == 1 and not case.dates
    assert case.percent == (5 if base > 0 else None)
    assert simulate(catalog(data), -100, 500).value == 0
    with pytest.raises(QuestionError, match="No valid"):
        simulate(catalog(data, data.iloc[1:]), 0, 0)
    with pytest.raises(QuestionError):
        simulate(catalog(data.rename(columns={"Sales": "Units"})), 0, 0)


@pytest.mark.parametrize(
    "bad", ["NaN", Decimal("Infinity"), True, "1.123", "1e2", -101, 501, None]
)
def test_invalid_percentages(bad):
    with pytest.raises(QuestionError):
        simulate(catalog(sample_orders()), bad, 0)


def test_interactive_assumptions_and_reset():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=25
    ).run()
    next(b for b in app.button if b.label == "Load sample data").click().run()
    app.radio[0].set_value("Planning").run()
    app.radio[1].set_value("What-if").run()

    def change(price, volume):
        next(w for w in app.text_input if w.label.startswith("Effective")).set_value(
            price
        )
        next(w for w in app.text_input if w.label.startswith("Volume")).set_value(
            volume
        ).run()
        assert not app.exception

    change("10", "-5")
    assert app.metric[-2].value == "63,955.04" and "+2,754.045" in app.text[-1].value
    change("1e2", "-5")
    assert app.warning and not any(w.label == "Scenario revenue" for w in app.metric)
    next(b for b in app.button if b.label == "Reset assumptions").click().run()
    assert app.metric[-2].value == "61,201.00"
    change("10", "-5")
    app.multiselect[0].select("North").run()
    assert app.metric[-2].value == "14,183.00"
    app.radio[0].set_value("Ask Data").run()
    next(b for b in app.button if b.label == "What is total revenue?").click().run()
    assert app.metric[-1].value == "14,183"
