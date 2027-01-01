from datetime import date, timedelta
from decimal import Decimal
from math import sqrt
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import daily_revenue
from insightpilot.analytics.explore import fields_for
from insightpilot.dashboard.data import sample_orders
from insightpilot.ml.forecast import BASELINE, RIDGE, forecast, score
from insightpilot.semantic.catalog import Catalog


def daily(frame, current=None):
    return daily_revenue(
        Catalog(frame, frame if current is None else current, fields_for(frame, {}), {})
    )


def observations(values):
    return pd.DataFrame(
        {
            "Date": [date(2025, 1, 1) + timedelta(days=i) for i in range(len(values))],
            "Revenue": values,
        }
    )


def test_exact_sample_history_and_seasonal_reference():
    data = sample_orders()
    original = data.copy(deep=True)
    days = daily(data)
    assert days.repeats == 2 and len(days.days) == 42
    values = data.groupby("Order date").Revenue.sum().tolist()
    assert [d.revenue for d in days.days] == values and sum(values) == 61201
    assert (
        sum(d.revenue for d in daily(data, data[data.Region == "North"]).days) == 14183
    )
    result = forecast(days)
    for test, i in zip((*result.validation, result.holdout), (21, 28, 35), strict=True):
        assert test.history_days == i and test.origin == date(2026, 1, 1) + timedelta(
            days=i - 1
        )
        assert test.baseline == tuple(values[i - 7 : i])
        assert test.actual == tuple(values[i : i + 7])
    assert result.holdout.origin == date(2026, 2, 4)
    assert [d for d, _ in result.estimates] == [date(2026, 2, i) for i in range(12, 19)]
    errors = [values[i] - values[i - 7] for i in range(21, 35)]
    seasonal = score(result.validation, BASELINE)
    assert seasonal.mae == pytest.approx(sum(map(abs, errors)) / 14)
    assert seasonal.rmse == pytest.approx(sqrt(sum(e**2 for e in errors) / 14))
    assert (result.model == RIDGE) == (
        score(result.validation, RIDGE).mae < seasonal.mae
    )
    pd.testing.assert_frame_equal(data, original)


def test_frozen_selection_and_recursive_predictions():
    data = observations(list(range(42)))
    before = forecast(daily(data))
    assert before.model == RIDGE
    data.loc[35:, "Revenue"] += 10000
    after = forecast(daily(data))
    assert after.model == before.model and after.validation == before.validation
    assert after.holdout.actual != before.holdout.actual
    assert (
        after.holdout.ridge == before.holdout.ridge
        and after.holdout.baseline == before.holdout.baseline
    )
    assert after.estimates != before.estimates
    data.loc[21:, "Revenue"] *= -3
    changed = forecast(daily(data))
    assert changed.validation[0].ridge == before.validation[0].ridge
    assert changed.validation[0].baseline == before.validation[0].baseline


@pytest.mark.parametrize("value", [0, -10, 50])
def test_constant_and_tie(value):
    result = forecast(daily(observations([value] * 42)))
    assert result.model == BASELINE
    assert [v for _, v in result.estimates] == [value] * 7
    assert score((result.holdout,), RIDGE).mae == 0


def test_missing_dates_gaps_null_and_zero_are_distinct():
    frame = observations([Decimal("1.01")] * 45)
    frame.loc[0, "Date"] = None
    frame.loc[24, "Revenue"] = None
    frame.loc[25, "Revenue"] = Decimal(0)
    series = daily(frame.drop(index=23))
    assert series.undated == 1
    assert [(d.rows, d.valid, d.revenue) for d in series.days[22:25]] == [
        (0, 0, None),
        (1, 0, None),
        (1, 1, 0),
    ]
    with pytest.raises(QuestionError, match="Found 20"):
        forecast(series)
    with pytest.raises(QuestionError, match="42 consecutive"):
        forecast(daily(observations([1] * 41)))
    long = daily(observations([10] * 500))
    assert len(forecast(long).history) == 365 and long.older == 135


def test_planning_scope_and_short_history():
    app = AppTest.from_file(
        str(Path(__file__).parents[1] / "app.py"), default_timeout=25
    ).run()
    next(b for b in app.button if b.label == "Load sample data").click().run()
    app.radio[0].set_value("Planning").run()
    assert not app.exception and app.get("plotly_chart")
    assert app.dataframe[0].value.Date.tolist() == [
        f"2026-02-{i}" for i in range(12, 19)
    ]
    full = app.dataframe[0].value
    app.multiselect[0].select("North").run()
    assert app.metric[0].value == "42" and not app.dataframe[0].value.equals(full)
    app.date_input[0].set_value((date(2026, 1, 1), date(2026, 1, 20))).run()
    assert not app.get("plotly_chart") and "42 consecutive" in app.warning[-1].value
    next(b for b in app.button if b.label == "Reset filters").click().run()
    pd.testing.assert_frame_equal(app.dataframe[0].value, full)
