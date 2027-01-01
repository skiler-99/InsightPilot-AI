"""Session-only question controls. No shared caches, prompt logs or model prose."""

from decimal import Decimal, localcontext
from fractions import Fraction

import pandas as pd
import streamlit as st

from insightpilot.ai.intent import Action, Group, QuestionError, recognize
from insightpilot.ai.providers import (
    CLOUD_MODELS,
    Engine,
    Provider,
    ProviderError,
    Source,
    has_key,
    local_enabled,
    preview,
    propose,
)
from insightpilot.database.local import Answer, execute
from insightpilot.semantic.catalog import Catalog, Plan, Role, eligible
from insightpilot.workflow import Permission, Route, Turn, route_question

from .context import clear_answers, remember
from .knowledge import search_notes, show_evidence


def _provider(prefix, origin):
    engines = [Engine.RULES, Engine.LOCAL]
    if origin is Source.SAMPLE:
        engines.append(Engine.CLOUD)
    engine = Engine(
        st.selectbox(
            "Question engine", [v.value for v in engines], key=prefix + "engine"
        )
    )
    model = ""
    opt_in = False
    if engine is Engine.LOCAL:
        model = st.text_input(
            "Installed Ollama model:tag", max_chars=97, key=prefix + "ollama"
        )
        if not local_enabled():
            st.info(
                "Local-only execution is unconfirmed. See the setup guide or select Offline rules."
            )
    elif engine is Engine.CLOUD:
        model = (
            st.selectbox(
                "Gemini model", CLOUD_MODELS, index=None, key=prefix + "gemini"
            )
            or ""
        )
        st.caption("Gemini key available" if has_key() else "No Gemini key configured")
        opt_in = st.checkbox(
            "Allow a Gemini preview for this sample. Requests may incur charges.",
            key=prefix + "opt",
        )
    elif origin is Source.UPLOAD:
        st.caption("Cloud disabled for uploads. Questions run offline by default.")
    return Provider(engine, model), opt_in


def _mapping(frame, fields, prefix):
    mapping = {}
    with st.expander("Field mapping"):
        st.caption(
            "Automatic matching uses approved aliases. Override a field for this session. Confirm numeric or date text above first."
        )
        columns = st.columns(2)
        for index, role in enumerate(Role):
            options = eligible(frame, fields, role)
            if options:
                selected = columns[index % 2].selectbox(
                    role.value,
                    options,
                    index=None,
                    placeholder="Automatic",
                    key=prefix + "role" + role.name,
                )
                if selected is not None:
                    mapping[role] = selected
    return mapping


def _readable(value):
    if value is None:
        return "Unavailable"
    if isinstance(value, Fraction):
        with localcontext() as ctx:
            ctx.prec = 48
            value = Decimal(value.numerator) / value.denominator
    if isinstance(value, Decimal):
        exact = format(value, ",f")
        if "." in exact:
            exact = exact.rstrip("0").rstrip(".")
        if len(exact.partition(".")[2]) > 6:
            return "≈ " + format(value, ",.6f")
        return exact
    return format(value, ",")


def _exact(value):
    return str(value) if value is not None else "Unavailable"


def _comparison(result, display):
    with localcontext() as context:
        context.prec = 40
        difference = (
            result.value - result.unique_sum if result.unique_sum is not None else None
        )
    return {
        "Excluding exact repeats": display(result.unique_sum),
        "Including all rows": display(result.value),
        "Difference": display(difference),
    }


def _table(answer: Answer, plan: Plan, *, exact=False):
    display = _exact if exact else _readable
    rows = []
    for result in answer.groups:
        row = {
            plan.intent.group.value.title(): result.label,
            **(
                _comparison(result, display)
                if plan.intent.action is Action.COMPARE
                else {"Value": display(result.value)}
            ),
            "Valid rows": result.valid,
            "Excluded measure rows": result.rows - result.valid,
        }
        if result.start:
            row["First observed"] = result.start.isoformat()
            row["Last observed"] = result.end.isoformat()
        rows.append(row)
    return pd.DataFrame(rows)


def _show(catalog: Catalog, plan: Plan, answer: Answer, report, active):
    total = answer.total
    with st.container(border=True):
        st.caption("LOCAL RESULT  /  DUCKDB")
        st.subheader(plan.intent.question.capitalize())
        if plan.intent.action is Action.COMPARE:
            for col, (label, value) in zip(
                st.columns(3), _comparison(total, _readable).items(), strict=True
            ):
                col.metric(label, value)
            st.caption(
                "Difference = including all rows minus excluding exact repeats. Currency unspecified."
            )
        else:
            st.metric(plan.metric.unit, _readable(total.value))
        st.caption(
            f"{total.valid:,} valid of {answer.rows:,} filtered rows · {answer.rows - total.valid:,} excluded · {len(catalog.source):,} source rows"
        )
        if report.duplicate_rows:
            st.warning(
                f"{report.duplicate_rows:,} exact repeats beyond the first in this selection. Default revenue includes repeats."
            )
        if plan.intent.action is Action.COMPARE and total.unique_sum is not None:
            st.write(
                f"Excluding exact repeats gives **{_readable(total.unique_sum)}**. Their signed contribution is **{_comparison(total, _readable)['Difference']}**."
            )
        if plan.intent.group is Group.MONTH:
            st.info(
                "Observed dates only. Months may be partial. Gaps are not filled with zeros."
            )
        if answer.groups:
            st.dataframe(_table(answer, plan), hide_index=True, width="stretch")
        st.caption(plan.metric.definition)
        if total.value is None:
            st.info("No eligible values. Check the selected fields and filters.")
    with st.expander("Calculation & SQL"):
        st.write("**Source and filters**")
        st.text(" · ".join(active) if active else "All source rows")
        st.text(
            f"Missing source cells: {report.missing_cells:,} of {report.cells:,}. Repeated rows: {report.duplicate_rows:,}."
        )
        st.text(
            f"Missing group: {answer.rows - total.rows:,} · Missing, failed or non-finite measure within eligible groups: {total.rows - total.valid:,}"
        )
        if plan.measure is not None:
            summary = report.summaries[plan.measure]
            st.text(
                f"v ← {summary.name} · Source missing: {summary.missing} · Interpretation failures: {summary.failures}"
            )
        else:
            st.text("v ← one per source row")
        if plan.dimension is not None:
            st.text(
                f"Grouping: {plan.intent.group.value} ← {catalog.source.columns[plan.dimension]} · ascending"
            )
        if plan.intent.action is Action.COMPARE:
            st.text(
                "first_row ← first occurrence across all original columns within the filtered selection"
            )
        if plan.intent.action is Action.ORDERS:
            st.text("v holds local typed codes for distinct non-null identifiers.")
        st.write("**Exact result**")
        if plan.intent.action is Action.COMPARE:
            st.text(
                " · ".join(f"{k}: {v}" for k, v in _comparison(total, _exact).items())
            )
        else:
            st.text(_exact(total.value))
        if answer.groups:
            st.dataframe(
                _table(answer, plan, exact=True), hide_index=True, width="stretch"
            )
        st.caption(
            "Filters are applied before SQL. The projection includes only required fields. Means use the exact sum divided by the valid row count. A leading ≈ indicates display rounding."
        )
        st.code(answer.sql, language="sql")
        st.caption(
            f"Bound LIMIT = {answer.limit}. Grouped queries reserve one total and one overflow check. Results over 120 groups are refused."
        )


def ask_data(frame, current, fields, report, active, prefix):
    state = st.session_state
    st.subheader("Ask Data")
    st.caption(
        f"{len(current):,} of {len(frame):,} rows · Calculations stay on this computer · Changing scope clears the answer."
    )
    with st.expander("Engine & privacy"):
        provider, opt_in = _provider(prefix, state.origin)
        st.caption(
            "Rules must succeed first. Optional models only check that canonical intent. Document searches always run offline. No raw text, records, filters or history are sent."
        )
    mapping = _mapping(frame, fields, prefix)
    catalog = Catalog(frame, current, fields, mapping)
    context = (provider, opt_in, tuple(mapping.items()))
    if state.get("ask_context", context) != context:
        clear_answers()
    state.ask_context = context
    engine_status = provider.engine.value
    if provider.engine is not Engine.RULES:
        engine_status += " · " + (provider.model or "Select a model")
    st.text(f"{engine_status}   /   DuckDB in memory")
    key = f"ask-{state.ask_epoch}-"
    options = (
        "What is total revenue?",
        "Distinct orders",
        "Revenue without duplicates",
    )
    if "ask_plan" in state:
        options = ("By month", "By region", "What is total revenue?")
    quick = None
    cols = st.columns(3)
    for col, label in zip(cols, options, strict=True):
        if col.button(label, key=key + label, width="stretch"):
            quick = label
    with st.form(key + "form", clear_on_submit=True):
        question = st.text_input(
            "Business question", placeholder="What is total revenue?", max_chars=160
        )
        submit = st.form_submit_button(
            "Preview request" if provider.engine is Engine.CLOUD else "Ask",
            type="primary",
            width="stretch",
        )
    st.caption(
        "Try total revenue, distinct orders or revenue without duplicates. Follow with by month or by region. For offline policy evidence ask How are duplicates handled? or prefix a search with Notes:."
    )
    try:
        run = None
        consent = None
        if submit or quick:
            state.pop("ask_answer", None)
            state.pop("ask_pending", None)
            state.pop("ask_notes", None)
            state.pop("evidence", None)
            previous = state.pop("ask_plan", None)
            text = quick or question
            route = route_question(text)
            if route is Route.NOTES:
                search_notes(text.partition(":")[2] if ":" in text else text)
                state.ask_notes = True
                st.rerun()
            route.require(Permission.SELECT)
            intent = recognize(text, previous.intent if previous else None)
            catalog.plan(intent)
            if provider.engine is Engine.CLOUD:
                body = preview(provider, state.origin, intent, opt_in=opt_in)
                state.approval_id = state.get("approval_id", 0) + 1
                state.ask_pending = (intent, body)
            else:
                run = intent
        if "ask_pending" in state:
            intent, body = state.ask_pending
            st.write("**Exact Gemini request body**")
            st.caption(
                f"POST https://generativelanguage.googleapis.com/v1beta/models/{provider.model}:generateContent · Authentication header omitted"
            )
            st.code(body.decode(), language="json", wrap_lines=True)
            if st.button(
                "Confirm and send once",
                key=key + "send" + str(state.approval_id),
                disabled=not has_key(),
            ):
                run, consent = state.pop("ask_pending")
            elif st.button("Cancel request", key=key + "cancel"):
                state.pop("ask_pending")
                st.rerun()
        if run is not None:
            Route.METRIC.require(Permission.CLASSIFY)
            intent = propose(
                provider, state.origin, run, opt_in=opt_in, confirmed=consent
            )
            plan = catalog.plan(intent)
            answer = execute(catalog, plan)
            state.ask_plan = plan
            state.ask_answer = answer
            remember(Turn(Route.METRIC, plan))
            st.rerun()
    except (QuestionError, ProviderError) as exc:
        state.pop("ask_pending", None)
        state.pop("ask_plan", None)
        st.warning(str(exc))
    if "ask_answer" in state:
        _show(catalog, state.ask_plan, state.ask_answer, report, active)
    if state.get("ask_notes") and "evidence" in state:
        st.subheader("Knowledge")
        st.caption(
            "Offline extractive retrieval · Policy text only. No model or table calculation used."
        )
        show_evidence(state.documents, state.evidence)
