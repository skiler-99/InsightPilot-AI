"""Keep transient results in the active Streamlit session only."""

import streamlit as st

from insightpilot.workflow import History, Turn


def clear_question():
    state = st.session_state
    for key in (
        "ask_trace",
        "ask_proposal",
        "ask_pending",
        "ask_plan",
        "ask_answer",
        "ask_notes",
        "evidence",
    ):
        state.pop(key, None)


def clear_answers():
    state = st.session_state
    clear_question()
    for key in (
        "study",
        "study_stop",
        "history",
        "report_bundle",
        "report_preview",
    ):
        state.pop(key, None)
    state.ask_epoch = state.get("ask_epoch", 0) + 1


def remember(turn: Turn):
    state = st.session_state
    state.history = state.get("history", History()).append(turn)


def session_panel(view, prefix, rows):
    state = st.session_state
    if state.get("last_view") != view:
        if "ask_pending" in state or "ask_proposal" in state:
            clear_question()
        state.pop("report_bundle", None)
        state.pop("report_preview", None)
        state.last_view = view
    # Streamlit discards keys for unrendered widgets. Retain only controls
    # belonging to this dataset and interpretation revision.
    if view != "Planning" and prefix + "tool" in state:
        state[prefix + "tool"] = state[prefix + "tool"]
    if view != "Explore":
        for key in list(state):
            if key.startswith(
                tuple(
                    prefix + name for name in ("chart", "distribution", "trend", "bar")
                )
            ):
                state[key] = state[key]
    if view != "Planning" or state.get(prefix + "tool") != "What-if":
        for key in list(state):
            if key.startswith(f"scenario-{state.get('ask_epoch', 0)}-"):
                state[key] = state[key]
    # Preserve widget choices on other views while cancelling any send permission.
    if view != "Investigate":
        for key in list(state):
            if key.startswith(f"window-{state.get('ask_epoch', 0)}-"):
                state[key] = state[key]
    if view != "Ask Data":
        for key in list(state):
            if key.startswith(prefix + "role") or key in {
                prefix + s for s in ("engine", "ollama", "opt", "gemini")
            }:
                state[key] = state[key]
    if view in ("Ask Data", "Knowledge", "Investigate"):
        with st.sidebar:
            st.divider()
            st.subheader("Session context")
            st.caption(
                f"{rows:,} filtered rows · {len(state.documents.documents) if 'documents' in state else 0} documents"
            )
            st.button("Clear history", on_click=clear_answers, width="stretch")


def show_history():
    history = st.session_state.get("history", History())
    with st.sidebar:
        if not history.turns:
            st.caption("No active history.")
        for turn in reversed(history.turns):
            label = (
                turn.plan.intent.question if turn.plan else ", ".join(turn.citations)
            )
            st.text(f"{turn.route.value} · {label}")
