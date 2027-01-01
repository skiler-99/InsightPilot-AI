"""Local planning views. Each calculation uses the current catalog."""

from datetime import timedelta
from decimal import ROUND_HALF_EVEN, localcontext

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import daily_revenue
from insightpilot.ml.forecast import BASELINE, RIDGE, forecast, score
from insightpilot.semantic.catalog import Catalog
from insightpilot.simulation.revenue import simulate

from .monitor import monitoring


def _history(catalog):
    series = daily_revenue(catalog)
    days = series.days
    st.text(
        f"Revenue ← {catalog.source.columns[series.measure]}   ·   Date ← {catalog.source.columns[series.dimension]}"
    )
    missing = sum(not day.rows for day in days)
    invalid = sum(day.rows > 0 and day.valid == 0 for day in days)
    excluded = sum(day.rows - day.valid for day in days)
    st.caption(
        f"{days[0].date} – {days[-1].date} inclusive · {series.repeats} exact repeats retained · {excluded} invalid or missing measures excluded · {series.undated} undated rows · {series.older} rows before the 365-day limit"
    )
    if any((missing, invalid, excluded, series.repeats, series.undated, series.older)):
        st.warning(
            f"Check coverage · {missing} missing days · {invalid} days without valid revenue. Gaps are never filled. Repeats and incomplete measures can affect totals."
        )
    return series


def _forecast(catalog):
    st.subheader("Seven-day revenue forecast")
    series = _history(catalog)
    result = forecast(series)
    history = result.history
    model = result.model
    st.caption(
        f"Training history · {history[0].date} – {history[-1].date} · {len(history)} continuous days. Earlier observations are excluded."
    )
    if len(history) < 90:
        st.info(
            "Short history. Two validation weeks and one final week offer limited evidence about future accuracy."
        )
    left, middle, right = st.columns([2, 1, 1])
    left.metric("Selected by validation MAE", model)
    middle.metric("Validation MAE", f"{score(result.validation, model).mae:,.2f}")
    right.metric("Final week MAE", f"{score((result.holdout,), model).mae:,.2f}")
    if model == BASELINE:
        st.caption(
            "The weekly baseline won or tied on validation. Estimates repeat the last observed week."
        )
    else:
        st.caption(
            "Ridge won on validation. Each estimate feeds the next day's lagged features."
        )
    fig = go.Figure()

    def line(label, dates, values, color, dash):
        fig.add_scatter(
            name=label,
            x=dates,
            y=values,
            mode="lines+markers",
            marker_size=5,
            line=dict(color=color, dash=dash, width=2.5),
        )

    line(
        "Observed",
        [d.date for d in history],
        [float(d.revenue) for d in history],
        "#176957",
        "solid",
    )
    test = result.holdout
    line(
        "Final backtest",
        [test.origin + timedelta(days=i) for i in range(1, 8)],
        test.ridge if model == RIDGE else test.baseline,
        "#8C489C",
        "dot",
    )
    line(
        "Future estimate",
        [d for d, _ in result.estimates],
        [v for _, v in result.estimates],
        "#BC530C",
        "dash",
    )
    fig.update_layout(
        height=310,
        margin=dict(t=12, b=12, l=0, r=10),
        legend=dict(orientation="h", y=-0.15),
        yaxis_title="Daily revenue",
        hovermode="x unified",
    )
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    st.caption(
        "Estimated daily revenue · Refit through the last observation. These estimates carry no guarantee."
    )
    st.dataframe(
        pd.DataFrame(
            [
                {"Date": d.isoformat(), "Estimate": f"{v:,.2f}"}
                for d, v in result.estimates
            ]
        ),
        hide_index=True,
        width="stretch",
        height="auto",
    )
    st.subheader("How accurate were the predictions?")
    rows = []
    for method in (BASELINE, RIDGE):
        val = score(result.validation, method)
        final = score((test,), method)
        rows.append(
            {
                "Method": method,
                "Validation MAE": val.mae,
                "Validation RMSE": val.rmse,
                "Final MAE": final.mae,
                "Final RMSE": final.rmse,
            }
        )
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(
        "Lower is better. MAE averages absolute daily errors. RMSE gives larger misses more weight. Both use revenue units. Ties favor the baseline. Final scores never affect selection."
    )
    with st.expander("Training and evaluation windows"):
        for stage, fold in zip(
            ("Validation 1", "Validation 2", "Final"),
            (*result.validation, test),
            strict=True,
        ):
            st.text(
                f"{stage} · {fold.history_days} days through {fold.origin} · {fold.history_days - 7} ridge examples · tested {fold.origin + timedelta(days=1)} – {fold.origin + timedelta(days=7)}"
            )
        st.caption(
            f"Refit uses {len(history) - 7} examples for ridge or the last seven observations for seasonal naive. Ridge standardizes lag 1, lag 7, trailing 3- and 7-day means and weekday sine/cosine within each training window. L2 penalty 1. No future actuals enter the recursion."
        )


def _reset_scenario(key):
    st.session_state[key + "price"] = "0"
    st.session_state[key + "volume"] = "0"


def _scenario(catalog):
    st.subheader("What if price or volume changes?")
    st.caption(
        "Independent, uniform multipliers on historical revenue. No elasticity is estimated. Simulations stay out of actuals, forecasts and alerts."
    )
    key = f"scenario-{st.session_state.ask_epoch}-"
    left, right = st.columns(2)
    price = left.text_input(
        "Effective price change (%)", "0", key=key + "price", max_chars=8
    )
    volume = right.text_input("Volume change (%)", "0", key=key + "volume", max_chars=8)
    st.caption(
        "Enter −100 to +500 with up to two decimal places. Press Enter to apply each field."
    )
    st.button("Reset assumptions", on_click=_reset_scenario, args=(key,))
    case = simulate(catalog, price, volume)
    span = (
        f"{case.dates[0]} – {case.dates[1]}" if case.dates else "Date range unavailable"
    )
    st.text(f"Revenue ← {catalog.source.columns[case.measure]} · {span}")
    st.caption(
        f"{case.rows} rows including repeats · {case.excluded} missing or invalid measures excluded · {case.undated} rows without a mapped date remain in scope."
    )
    with st.container(border=True), localcontext() as context:
        context.rounding = ROUND_HALF_EVEN
        a, b, c = st.columns(3)
        a.metric("Historical revenue", f"{case.baseline:,.2f}")
        b.metric("Scenario revenue", f"{case.value:,.2f}")
        c.metric(
            "Signed change",
            f"{case.change:+,.2f}",
            f"{case.percent:+.2f}%" if case.percent is not None else None,
            delta_color="off",
        )
        st.caption(
            "Display rounds to two places, ties to even. Calculations use exact decimals."
        )
        if case.percent is None:
            st.info("Percent change unavailable for a zero or negative baseline.")
    st.text(
        f"Factor · (1 + {case.price:f} / 100) × (1 + {case.volume:f} / 100) = {case.factor:f}"
    )
    st.text(
        f"Exact · {case.baseline:,f} × {case.factor:f} = {case.value:,f}  ·  Δ {case.change:+,f}"
    )


def planning(frame, current, fields, prefix):
    state = st.session_state
    mapping = dict(state.ask_context[2]) if "ask_context" in state else {}
    catalog = Catalog(frame, current, fields, mapping)
    st.caption(
        f"LOCAL PLANNING   /   {len(current):,} filtered rows · Currency unspecified · Map fields in Ask Data."
    )
    tool = st.radio(
        "Planning tool",
        ["Forecast", "What-if", "Alerts"],
        horizontal=True,
        key=prefix + "tool",
    )
    try:
        if tool == "Forecast":
            _forecast(catalog)
        elif tool == "What-if":
            _scenario(catalog)
        else:
            monitoring(catalog)
    except QuestionError as exc:
        st.warning(str(exc))
