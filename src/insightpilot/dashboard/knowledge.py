"""Knowledge stays local. Render untrusted text only through plain text elements."""

import streamlit as st

from insightpilot.ai.intent import QuestionError
from insightpilot.rag.retrieval import SAMPLE_NOTES, DocumentError, Index, check_sizes
from insightpilot.workflow import Permission, Route, Turn

from .context import clear_answers, remember


def _replace_index(index):
    state = st.session_state
    state.documents = index
    clear_answers()
    state.doc_version = state.get("doc_version", 0) + 1
    st.rerun()


def search_notes(question):
    Route.NOTES.require(Permission.SEARCH)
    state = st.session_state
    for key in ("evidence", "ask_pending", "ask_plan", "ask_answer", "ask_notes"):
        state.pop(key, None)
    index = state.setdefault("documents", Index())
    if not index.documents:
        raise QuestionError(
            "Open Knowledge and add sample notes or local documents first."
        )
    try:
        state.evidence = index.search(question)
    except DocumentError as exc:
        raise QuestionError(str(exc)) from None
    if state.evidence.passages:
        remember(
            Turn(Route.NOTES, citations=tuple(p.id for p in state.evidence.passages))
        )


def show_evidence(index, evidence):
    if evidence.reason:
        st.info(evidence.reason)
    else:
        st.caption("Extract from source 1")
        st.text(evidence.answer)
    names = {d.id: d.name for d in index.documents}
    for i, p in enumerate(evidence.passages, 1):
        with st.expander(
            f"Source {i} · Lines {p.first}–{p.last} · {p.source_id}", expanded=i == 1
        ):
            st.text(names[p.source_id])
            st.text(p.text)


def knowledge(prefix):
    state = st.session_state
    index = state.setdefault("documents", Index())
    key = f"{prefix}notes-{state.get('doc_version', 0)}"
    st.subheader("Knowledge")
    st.caption(
        "Offline extractive retrieval · Session only · Notes describe policy. Use Ask Data to verify figures."
    )
    docs = index.documents
    with st.container(border=True):
        left, right = st.columns([3, 2])
        left.write(
            f"**{len(docs)} of 8 documents** · {sum(d.size for d in docs) / 1024:.1f} of 256 KiB"
        )
        with st.expander("Add or remove documents", expanded=not docs):
            try:
                if right.button(
                    "Add sample notes", width="stretch", key=key + "sample"
                ):
                    _replace_index(index.add(SAMPLE_NOTES))
                st.caption(
                    "UTF-8 TXT or Markdown · 64 KiB per file · 800 characters per line · 256 passages total. Text is never executed or sent to a provider."
                )
                uploads = st.file_uploader(
                    "Local notes",
                    type=["txt", "md", "markdown"],
                    accept_multiple_files=True,
                    max_upload_size=1,
                    key=key + "files",
                )
                if uploads and st.button("Index documents", key=key + "add"):
                    check_sizes(docs, [u.size for u in uploads])
                    _replace_index(
                        index.add(tuple((u.name, u.getvalue()) for u in uploads))
                    )
            except DocumentError as exc:
                st.error(str(exc))
            for doc in docs:
                label, button = st.columns([3, 1])
                label.text(f"{doc.name} · {doc.id}")
                if button.button("Remove", key=key + doc.id):
                    _replace_index(index.remove(doc.id))
            if docs and st.button("Clear documents", key=key + "clear"):
                _replace_index(Index())
    if not docs:
        st.info(
            "Add the synthetic policy, observation window and warehouse notes, or index your own files."
        )
        return
    example = st.button("How are duplicates handled?", key=key + "example")
    with st.form(key + "search", clear_on_submit=True):
        question = st.text_input(
            "Search notes", max_chars=200, placeholder="What are the observed periods?"
        )
        submit = st.form_submit_button("Find evidence", type="primary")
    if submit or example:
        try:
            search_notes("How are duplicates handled?" if example else question)
        except QuestionError as exc:
            st.warning(str(exc))
    if "evidence" in state:
        show_evidence(index, state.evidence)
