"""Session-local report review. Only explicit selections can add analytical sections."""

import streamlit as st

from insightpilot.ai.intent import QuestionError
from insightpilot.reporting import Options, capture, render_pdf
from insightpilot.reporting.snapshot import number, summary
from insightpilot.semantic.catalog import Catalog


def reports(frame, current, fields, views, descriptors):
    state = st.session_state
    catalog = Catalog(
        frame,
        current,
        fields,
        dict(state.ask_context[2]) if "ask_context" in state else {},
    )
    st.subheader("Business review")
    st.caption(
        "Offline aggregates · Currency unspecified · Historical figures include exact repeats."
    )
    st.write("**Include optional analyses**")
    study = state.get("study")
    key = f"scenario-{state.ask_epoch}-"
    changes = (
        (state[key + "price"], state[key + "volume"])
        if key + "price" in state and key + "volume" in state
        else None
    )
    rule = state.get("rule")
    a, b = st.columns(2)
    compare = a.checkbox("Investigation", disabled=study is None)
    estimates = b.checkbox("Forecast")
    hypothetical = a.checkbox("What-if scenario", disabled=changes is None)
    alert = b.checkbox("Alert rule", disabled=rule is None)
    st.caption(
        "Run Investigate or open What-if and Alerts in Planning to enable those options. Each chosen calculation runs again on this selection."
    )
    options = Options(
        (study.before.window, study.after.window) if compare and study else None,
        estimates,
        changes if hypothetical else None,
        rule if alert else None,
    )
    identity = (state.ask_epoch, descriptors, options)
    if "report_bundle" in state and state.report_bundle[0] != identity:
        state.pop("report_bundle")
    try:
        with st.spinner("Reconciling the selection…"):
            if "report_preview" not in state or state.report_preview[0] != identity:
                state.report_preview = (
                    identity,
                    capture(
                        catalog,
                        options,
                        origin=state.origin,
                        filters=descriptors,
                        views=views,
                    ),
                )
            snap = state.report_preview[1]
        data = snap.read()
        with st.container(border=True):
            st.caption("EXECUTIVE SUMMARY   /   " + data["generated_utc"] + " UTC")
            st.write(summary(data))
            m = data["metrics"]
            a, b, c = st.columns(3)
            a.metric("Revenue", number(m["revenue"]))
            b.metric("Distinct orders", number(m["distinct_orders"]))
            c.metric("Repeat difference", number(m["repeat_difference"], True))
            span = data["coverage"]
            if span["start"]:
                st.caption(
                    f"{span['start']} – {span['end']} · {span['observed']} observed days · Coverage may be partial."
                )
            for note in data["omissions"]:
                st.info(note)
            for name, section in data["sections"].items():
                with st.expander(name.title() + " summary"):
                    st.json(section)
            with st.expander("Review calculations and masked JSON"):
                st.json(data)
        st.warning(
            data["privacy"]
            + " Review before sharing. Downloads contain no source records."
        )
        if st.button("Approve this snapshot", type="primary"):
            state.report_bundle = (identity, snap, render_pdf(snap))
        if "report_bundle" in state:
            _, approved, pdf = state.report_bundle
            a, b = st.columns(2)
            a.download_button(
                "Download business PDF",
                pdf,
                "InsightPilot_Report.pdf",
                "application/pdf",
                on_click="ignore",
                width="stretch",
            )
            b.download_button(
                "Download report JSON",
                approved.json,
                "InsightPilot_Report.json",
                "application/json",
                on_click="ignore",
                width="stretch",
            )
    except QuestionError as error:
        state.pop("report_bundle", None)
        st.warning(str(error))
