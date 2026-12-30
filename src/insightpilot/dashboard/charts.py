"""Aggregate Plotly figures. Never interpolate input into HTML or hover templates."""

from html import escape
from math import isfinite

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from insightpilot.analytics.explore import Fields


def label(value) -> str:
    return escape(str(value)[:120]).replace("$", "&#36;")


def _draw(trace, x_title: str, y_title: str, *, category=False) -> None:
    figure = go.Figure(trace)
    figure.update_layout(
        height=340,
        margin=dict(l=65, r=20, t=16, b=64),
        showlegend=False,
        font=dict(color="#274960"),
        paper_bgcolor="white",
        plot_bgcolor="white",
        xaxis_title=label(x_title),
        yaxis_title=label(y_title),
        colorway=["#087664"],
        bargap=0.25,
    )
    figure.update_xaxes(automargin=True, title_standoff=14)
    figure.update_yaxes(
        gridcolor="#e4edef", rangemode="tozero", automargin=True, title_standoff=14
    )
    if len(x_title) > 120 or len(y_title) > 120:
        st.caption("Axis titles are shortened to 120 characters.")
    if category:
        figure.update_xaxes(type="category")
    st.plotly_chart(
        figure,
        width="stretch",
        theme=None,
        config={"displaylogo": False, "scrollZoom": False},
    )


def missingness(report) -> None:
    missing = sorted(
        (s for s in report.summaries if s.missing), key=lambda c: -c.missing
    )
    if not missing:
        st.info("There are no missing source values in these rows.")
        return
    if len(missing) > 12:
        st.caption(
            f"Showing the 12 most affected columns of {len(missing)} with missing data."
        )
    top = missing[:12]
    if any(len(s.name) > 120 for s in top):
        st.caption(
            "Column labels are shortened to 120 characters and prefixed by position."
        )
    names = {s.name: i for i, s in enumerate(report.summaries, 1)}
    _draw(
        go.Bar(
            x=[f"{names[s.name]} · {label(s.name)}" for s in top],
            y=[s.missing for s in top],
            marker_color="#b45c21",
        ),
        "Source column",
        "Missing rows",
        category=True,
    )


def _distribution(series: pd.Series) -> None:
    values = [float(v) for v in series.dropna()]
    if not values or not all(map(isfinite, values)):
        st.info("No plottable finite values. Try another metric or reset filters.")
        return
    if not isfinite(max(values) - min(values)):
        st.info("This range exceeds chart precision. Use the numeric summary.")
        return
    st.caption(
        f"Distribution of {len(values):,} finite values. The vertical axis counts rows."
    )
    _draw(
        go.Histogram(x=values, nbinsx=20, marker_color="#087664"), series.name, "Rows"
    )


def explore(fields: Fields, mask: pd.Series, prefix: str) -> None:
    choice = st.radio(
        "Chart",
        ["Grouped bar", "Distribution", "Date trend"],
        horizontal=True,
        key=prefix + "chart",
    )
    numbers = fields.numbers
    if choice == "Distribution":
        if not numbers:
            st.info(
                "Choose a numeric interpretation for a measure first. IDs are excluded."
            )
            return
        name = st.selectbox("Metric", list(numbers), key=prefix + "distribution")
        _distribution(numbers[name][mask].rename(name))
        return

    trend = choice == "Date trend"
    groups = fields.dates if trend else fields.categories
    if not groups:
        st.info(
            "Use a date column or interpret ISO dates first."
            if trend
            else "Choose a text or boolean column with at most 50 distinct values and labels up to 120 characters. IDs are excluded."
        )
        return
    left, middle, right = st.columns(3)
    key = prefix + ("trend" if trend else "bar")
    group = left.selectbox(
        "Date field" if trend else "Group by", list(groups), key=key + "group"
    )
    measure = middle.selectbox(
        "Metric",
        [None, *numbers],
        format_func=lambda n: "Rows" if n is None else "Measure · " + n,
        key=key + "measure",
    )
    agg = right.selectbox(
        "Aggregation",
        ["Count"] if measure is None else ["Sum", "Mean"],
        key=key + str(measure is None) + "agg",
    )
    axis = groups[group][mask]
    if trend:
        period = st.radio(
            "Interval", ["Day", "Month"], horizontal=True, key=key + "period"
        )
        if period == "Month":
            axis = axis.map(lambda v: v.replace(day=1) if pd.notna(v) else None)
    grouped = pd.DataFrame({"group": axis})
    if measure is not None:
        grouped["value"] = numbers[measure][mask]
    grouped = grouped.dropna()
    if grouped.empty:
        st.info("No complete values for the selected fields in this view.")
        return
    st.caption(
        f"Using {len(grouped):,} of {len(axis):,} filtered rows with valid selected fields. Missing values are excluded."
    )
    by = grouped.groupby("group", observed=True)
    if measure is None:
        result = by.size()
    else:
        result = by.value.sum()
        if agg == "Mean":
            result = result / by.size()
    if not all(isfinite(float(v)) for v in result):
        st.info("This aggregate exceeds chart precision. Select a different metric.")
        return
    title = "Row count" if measure is None else f"{agg} of {measure}"
    if trend:
        if len(result) > 366:
            st.info("More than 366 intervals. Select Month or narrow the date filter.")
            return
        _draw(
            go.Scatter(
                x=[d.isoformat() for d in result.index],
                y=[float(v) for v in result],
                mode="lines+markers",
                line=dict(color="#087664", width=3),
            ),
            group,
            title,
        )
    else:
        if len(result) > 15:
            st.warning(
                f"Showing the highest 15 of {len(result)} groups by the selected aggregation."
            )
        result = result.sort_values(ascending=False).head(15)
        _draw(
            go.Bar(
                x=[label(v) for v in result.index],
                y=[float(v) for v in result],
                marker_color="#087664",
            ),
            group,
            title,
            category=True,
        )
