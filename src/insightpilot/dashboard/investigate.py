"""Explicit, local-only comparison controls and evidence."""

from datetime import date
from decimal import Decimal, localcontext

import pandas as pd
import streamlit as st

from insightpilot.ai.intent import Action, Group, Intent, QuestionError
from insightpilot.ai.providers import Source
from insightpilot.analytics.investigation import (
    MAX_SECONDS,
    MAX_STEPS,
    Interval,
    Study,
    investigate,
)
from insightpilot.semantic.catalog import Catalog
from insightpilot.workflow import History, Route, Turn

from .context import remember


def _value(value, signed=False):
    if value is None:
        return "Unavailable"
    return format(value, "+,f" if signed else ",f")


def _bucket(bucket):
    return _value(bucket.value) if bucket.rows else "Absent"


def _reset():
    state = st.session_state
    state.pop("study", None)
    state.history = History(
        tuple(
            t
            for t in state.get("history", History()).turns
            if t.route is not Route.STUDY
        )
    )
    state.study_version = state.get("study_version", 0) + 1


def _show(study: Study, catalog: Catalog, active):
    first, last = study.before, study.after
    with st.container(border=True):
        st.caption("REVENUE  /  LOCAL COMPARISON  ·  Currency unspecified")
        left, mid, right = st.columns(3)
        left.metric("Baseline", _value(first.revenue))
        mid.metric("Comparison", _value(last.revenue))
        with localcontext() as ctx:
            ctx.prec = 80
            percent = study.percent
            pct = (
                Decimal(percent.numerator) / percent.denominator
                if percent is not None
                else None
            )
        right.metric(
            "Signed change",
            _value(study.change, True),
            f"{pct:+.2f}%" if pct is not None else None,
            delta_color="off",
        )
        rows = []
        for period in (first, last):
            rows.append(
                {
                    "Inclusive interval": f"{period.window.start} – {period.window.end}",
                    "Rows": period.rows,
                    "Days observed": f"{period.observed} / {period.window.days}",
                    "Missing revenue": period.missing,
                    "Other exclusions": period.excluded - period.missing,
                    "Exact repeats": period.repeats,
                }
            )
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption(
            "Exact repeats are included. Missing revenue and failed or non-finite measures are excluded. An empty interval has no observed rows."
        )
    for message in study.warnings:
        st.warning(message)
    if study.breakdowns:
        st.subheader("Contributions to the change")
        st.caption(
            "Each dimension explains the same difference. Never add across dimensions. These are comparisons, not evidence of causation."
        )
        for part in study.breakdowns:
            st.write(f"**{part.group.value.title()}**")
            items = []
            for c in part.contributions:
                items.append(
                    {
                        "Group": ("Value · " + c.label)
                        if c.label is not None
                        else "Missing group",
                        "Baseline": _bucket(c.before),
                        "Comparison": _bucket(c.after),
                        "Contribution": _value(c.change, True),
                        "Status": c.status,
                    }
                )
            st.dataframe(pd.DataFrame(items), hide_index=True, width="stretch")
            with localcontext() as ctx:
                ctx.prec = 80
                shown = study.change - part.residual
            st.text(
                f"Shown {_value(shown, True)}  +  residual {_value(part.residual, True)}  =  {_value(study.change, True)}"
            )
            if part.omitted or part.unresolved:
                st.warning(
                    f"Limited breakdown · {part.omitted} groups hidden · {part.unresolved} unresolved. Residual includes all unassigned change."
                )
        st.caption(
            "New groups have no baseline rows. Absent groups have no comparison rows. Absence contributes zero recorded revenue. A group with rows but no valid measure remains unresolved."
        )
    st.info(study.stop)
    with st.expander("Investigation trace"):
        st.text("Filters · " + (" | ".join(active) or "All rows"))
        monthly = catalog.plan(Intent(Action.REVENUE, Group.MONTH))
        st.text(
            f"Revenue ← {catalog.source.columns[study.plan.measure]} · Date ← {catalog.source.columns[monthly.dimension]}"
        )
        st.text(
            f"{len(catalog.current)} filtered rows · {study.undated} unusable dates · {len(catalog.current) - study.undated - first.rows - last.rows} dated rows outside both windows"
        )
        for part in study.breakdowns:
            st.text(f"{part.group.value.title()} ← {part.column}")
        st.text(
            f"Baseline {first.window.start} through {first.window.end} · Comparison {last.window.start} through {last.window.end}"
        )
        st.text(
            f"Comparison minus baseline · {_value(last.revenue)} minus {_value(first.revenue)} = {_value(study.change, True)}"
        )
        st.text(
            f"Percent change · 100 × change / positive baseline = {str(study.percent) + '%' if study.percent is not None else 'Unavailable'}"
        )
        st.caption(
            "The displayed percentage is rounded to two places. Each query uses the filtered interval. Missing dimension buckets are recovered by subtraction from the interval total."
        )
        for i, step in enumerate(study.trace, 1):
            st.text(f"{i}. {step}")
        for sql in study.templates:
            st.code(sql, language="sql")
        st.text(
            f"Stop · {study.stop} Budget: {MAX_STEPS} selects / {MAX_SECONDS} seconds."
        )


def investigation_view(frame, current, fields, active):
    state = st.session_state
    mapping = dict(state.ask_context[2]) if "ask_context" in state else {}
    catalog = Catalog(frame, current, fields, mapping)
    st.subheader("Investigate revenue")
    st.caption(
        "Offline · Compare two inclusive periods within the current filters. Adjust mapped columns in Ask Data."
    )
    example = False
    if state.origin is Source.SAMPLE:
        example = st.button("Compare Jan 1–11 with Feb 1–11, 2026", width="stretch")
    if example:
        state.study_version = state.get("study_version", 0) + 1
    key = f"window-{state.ask_epoch}-{state.get('study_version', 0)}"
    a, b = st.columns(2)
    periods = []
    for month, col, label in [(1, a, "Baseline dates"), (2, b, "Comparison dates")]:
        default = (date(2026, month, 1), date(2026, month, 11)) if example else ()
        periods.append(
            col.date_input(
                label,
                value=default,
                key=key + str(month),
                min_value=date(1900, 1, 1),
                max_value=date(2200, 12, 31),
            )
        )
    run, reset = st.columns([2, 1])
    submit = run.button("Run investigation", type="primary", width="stretch")
    reset.button("Reset investigation", on_click=_reset, width="stretch")
    if "study" in state:
        windows = (state.study.before.window, state.study.after.window)
        if periods != [(w.start, w.end) for w in windows]:
            state.pop("study", None)
    if example or submit:
        for name in (
            "study",
            "ask_pending",
            "ask_plan",
            "ask_answer",
            "ask_notes",
            "evidence",
        ):
            state.pop(name, None)
        try:
            if any(len(p) != 2 for p in periods):
                raise QuestionError("Select a start and end date for both intervals.")
            result = investigate(catalog, Interval(*periods[0]), Interval(*periods[1]))
            state.study = result
            remember(Turn(Route.STUDY, result.plan))
        except QuestionError as exc:
            st.warning(str(exc))
    if "study" in state:
        _show(state.study, catalog, active)
