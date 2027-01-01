"""Controls for the current local session. No worker, timer or external destination."""

from decimal import Decimal
from hashlib import sha256

import pandas as pd
import streamlit as st

from insightpilot.ai.intent import QuestionError
from insightpilot.analytics.daily import daily_revenue
from insightpilot.monitoring.revenue import (
    MAX_ALERTS,
    Alerts,
    Direction,
    Rule,
    Scope,
    evaluate,
)
from insightpilot.semantic.catalog import Catalog


def reset_monitor(keep_rule=False):
    state = st.session_state
    for key in (
        "last_check",
        "checked_scope",
        "check_error",
        "alerts",
        "check_quality",
    ):
        state.pop(key, None)
    if not keep_rule:
        state.pop("auto_check", None)
        state.pop("rule", None)
    state.control_version = state.get("control_version", 0) + 1


def _acknowledge(check):
    st.session_state.alerts = st.session_state.alerts.acknowledge(check)


def _controls():
    state = st.session_state
    rule = state.get("rule", Rule())
    key = f"monitor-{state.get('control_version', 0)}-"
    a, b, c = st.columns(3)
    direction = a.selectbox(
        "Revenue direction",
        ["Drop", "Rise"],
        index=list(Direction).index(rule.direction),
        key=key + "direction",
    )
    threshold = b.number_input(
        "Threshold (%)",
        min_value=0.01,
        max_value=1000.0,
        value=float(rule.threshold),
        step=1.0,
        key=key + "threshold",
    )
    days = c.number_input(
        "Days per window", min_value=1, max_value=28, value=rule.days, key=key + "days"
    )
    st.caption(
        "Compare consecutive equal windows ending on the latest filtered date. Both endpoints count. A change exactly at the threshold triggers."
    )
    enabled = state.get("auto_check", False)
    state.auto_check = st.checkbox(
        "Check automatically in this session", value=enabled, key=key + "auto"
    )
    if state.auto_check and not enabled:
        state.pop("checked_scope", None)
    st.caption(
        "When enabled, check on activation and after a new table, interpretation, mapping, filter or rule change on any view. No polling or checks after closure. New datasets clear records. Reset disables automatic checks."
    )
    run, clear = st.columns(2)
    manual = run.button("Check now", type="primary", width="stretch")
    clear.button("Reset monitoring", on_click=reset_monitor, width="stretch")
    try:
        state.rule = Rule(Direction(direction), Decimal(str(threshold)), days)
    except QuestionError:
        state.auto_check = False
        state.pop("last_check", None)
        state.pop("checked_scope", None)
        raise
    return manual


def _run(catalog: Catalog, manual: bool):
    state = st.session_state
    rule = state.get("rule", Rule())
    _, _, active, mask = state.ask_scope
    digest = sha256(mask + repr(active).encode("utf-8")).hexdigest()
    scope = Scope(state.generation, state.revision, digest)
    token = (scope, tuple(catalog.mapping.items()), rule)
    changed = state.get("checked_scope") != token
    if changed or manual:
        for key in ("last_check", "check_error", "check_quality"):
            state.pop(key, None)
    if not manual and not (changed and state.get("auto_check", False)):
        return
    state.checked_scope = token
    try:
        series = daily_revenue(catalog)
        check = evaluate(series, rule, scope)
        state.last_check = check
        state.check_quality = (series.undated, series.repeats)
        state.alerts = state.get("alerts", Alerts()).record(check)
    except QuestionError as error:
        state.check_error = str(error)


def _percent(check):
    return (
        f"{float(check.percent):+.2f}%" if check.percent is not None else "Unavailable"
    )


def _result(catalog, check):
    rule = check.rule
    measure, dimension = check.mapping
    st.text(
        f"Revenue ← {catalog.source.columns[measure]} · Date ← {catalog.source.columns[dimension]}"
    )
    st.caption(
        f"{rule.direction.value} ≥ {rule.threshold:f}% · {rule.days} days per window · Scope {check.scope.filters[:8]} · Data revision {check.scope.dataset}.{check.scope.revision}"
    )
    a, b, c = st.columns(3)
    for col, label, period in ((a, "Before", check.before), (b, "After", check.after)):
        col.metric(
            label, f"{period.value:,f}" if period.value is not None else "Unavailable"
        )
    c.metric("Revenue change", _percent(check))
    if check.triggered is None:
        st.warning("Unavailable · " + check.reason)
    elif check.triggered:
        st.error("Triggered · " + check.reason)
    else:
        st.success("No alert · " + check.reason)
        directed = check.percent if rule.direction is Direction.RISE else -check.percent
        if f"{float(directed):.2f}" == f"{rule.threshold:.2f}":
            st.info(
                f"Rounding only · The exact {rule.direction.value.lower()} is below "
                f"{rule.threshold:.2f}% (about {float(directed):.6f}%). "
                "The displayed percentage rounds up. The rule uses the exact ratio."
            )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Inclusive dates": f"{w.interval.start} – {w.interval.end}",
                    "Rows": w.rows,
                    "Observed days": w.observed,
                    "Valid days": w.valid_days,
                    "Excluded measures": w.excluded,
                }
                for w in (check.before, check.after)
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    undated, repeats = st.session_state.check_quality
    st.caption(
        f"Daily history · {undated} undated rows excluded · {repeats} exact repeats retained. Each day requires at least one finite value. Percent = 100 × (after − before) / positive baseline. The rule uses the unrounded ratio."
    )
    if check.before.excluded or check.after.excluded:
        st.warning("Incomplete measures. Valid daily totals use only available values.")


def _records():
    records = st.session_state.get("alerts", Alerts()).records
    st.subheader(f"Session alerts · {len(records)} of {MAX_ALERTS}")
    st.caption(
        "Includes earlier scopes on this dataset. Acknowledging keeps the record and prevents repeat notifications for the same check."
    )
    for i, alert in reversed(list(enumerate(records))):
        check = alert.check
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.write(
                f"**{_percent(check)}** · {check.rule.direction.value} ≥ {check.rule.threshold:f}% · {check.rule.days} days"
            )
            left.caption(
                f"{check.before.interval.start} – {check.before.interval.end} vs {check.after.interval.start} – {check.after.interval.end} · {check.before.value:,f} → {check.after.value:,f}"
            )
            left.caption(
                f"Revision {check.scope.dataset}.{check.scope.revision} · Scope {check.scope.filters[:8]} · Revenue / date columns {check.mapping[0] + 1} / {check.mapping[1] + 1}"
            )
            if alert.acknowledged:
                right.success("Acknowledged")
            else:
                right.button(
                    "Acknowledge", key=f"ack-{i}", on_click=_acknowledge, args=(check,)
                )


def monitoring(catalog: Catalog):
    st.subheader("Revenue alerts")
    state = st.session_state
    manual = _controls()
    _run(catalog, manual)
    if "last_check" in state:
        _result(catalog, state.last_check)
    elif "check_error" not in state:
        st.info("No current check. Choose Check now to evaluate this scope.")
    if "check_error" in state:
        st.warning(
            ("Unavailable · " if "last_check" not in state else "") + state.check_error
        )
    _records()


def automatic_check(frame, current, fields):
    state = st.session_state
    enabled = state.get("auto_check", False)
    if not enabled and "checked_scope" not in state:
        return
    mapping = dict(state.ask_context[2]) if "ask_context" in state else {}
    # In manual mode a scope change still invalidates the previous result.
    _run(Catalog(frame, current, fields, mapping), False)
    if not enabled:
        return
    if "check_error" in state or state.last_check.triggered is None:
        status = "Review required"
    else:
        status = "Triggered" if state.last_check.triggered else "No alert"
    st.sidebar.caption(f"Planning · Automatic revenue checks on · {status}")
