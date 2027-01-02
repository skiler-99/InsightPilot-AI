"""Session-only question controls. No shared caches, prompt logs or model prose."""

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from fractions import Fraction
from html import escape
from time import perf_counter

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from insightpilot.ai.intent import Action, Field, Group, QuestionError
from insightpilot.ai.interpretation import (
    MODEL,
    SAMPLE_QUESTIONS,
    approved_question,
    interpret_sample,
    local_preview,
)
from insightpilot.ai.language import inspect_question
from insightpilot.ai.providers import (
    CLOUD_MODELS,
    Engine,
    Inference,
    Provider,
    ProviderError,
    Source,
    has_key,
    local_enabled,
    preview,
    propose,
)
from insightpilot.analytics import Interpretation, profile
from insightpilot.analytics.answers import Chart, explanation, recommend, resolve
from insightpilot.database.local import Answer, execute
from insightpilot.semantic.catalog import Catalog, Plan, Role, eligible
from insightpilot.workflow import History, Permission, Route, Turn, route_question

from .context import clear_answers, clear_question, remember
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
            "Installed Ollama model:tag",
            value=MODEL,
            max_chars=97,
            key=prefix + "ollama",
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
            "Preview the legacy Gemini format for this sample. Cloud transport is disabled.",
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
        if plan.secondary is not None:
            row[plan.intent.secondary.value.title()] = result.secondary
        if plan.intent.limit:
            row = {"Rank": len(rows) + 1, **row}
        if result.start:
            row["First observed"] = result.start.isoformat()
            row["Last observed"] = result.end.isoformat()
        rows.append(row)
    return pd.DataFrame(rows)


@dataclass
class Trace:
    question: str
    engine: str = "Offline rules"
    inference: Inference = field(default_factory=Inference)
    elapsed: float = 0
    sql_seconds: float = 0
    query_seconds: float = 0
    rules_seconds: float = 0
    reuse: bool = False
    error: str = ""


def _filters(plan):
    return (
        " and ".join(
            f"{item.group.value} {binding.op.value} "
            + (" and " if binding.op.value == "between" else ", ").join(
                map(str, binding.values)
            )
            for item, binding in zip(plan.intent.filters, plan.bindings, strict=True)
        )
        or "None"
    )


def _describe(plan: Plan, catalog: Catalog):
    measure = (
        "source rows" if plan.measure is None else catalog.source.columns[plan.measure]
    )
    st.text(f"{plan.operation.value} · {measure} · {plan.intent.question}")
    st.text("Question filters · " + _filters(plan))
    st.caption("Recommended view · " + recommend(plan.intent).value)
    for item, binding in zip(plan.intent.filters, plan.bindings, strict=True):
        st.text(f"Filter {item.group.value} ← {catalog.source.columns[binding.column]}")
    for group, index in zip(
        plan.intent.groups, (plan.dimension, plan.secondary), strict=False
    ):
        st.text(f"Group by {group.value} ← {catalog.source.columns[index]}")


def _scope_profile(catalog, plan, report):
    if not plan.bindings:
        return report
    selected = catalog.filtered(plan)
    views = {
        name: Interpretation(
            view.kind, view.values.loc[selected.index], view.failed.loc[selected.index]
        )
        for name, view in st.session_state.views.items()
    }
    return profile(selected, views)


def _rank_chart(answer, plan):
    # Plain labels only. Never allow uploaded categories to become Plotly markup.
    labels = [
        escape(
            f"{rank}. {r.label}"
            + (f" / {r.secondary}" if r.secondary is not None else "")
        )
        for rank, r in enumerate(answer.groups, 1)
    ]
    fig = go.Figure(
        go.Bar(
            x=[float(r.value) for r in answer.groups],
            y=labels,
            orientation="h",
            marker_color="#087664",
            customdata=[_readable(r.value) for r in answer.groups],
            hovertemplate="%{y} · %{customdata}<extra></extra>",
        )
    )
    fig.update_layout(
        height=max(200, 42 * len(labels) + 82),
        margin=dict(l=4, r=12, t=10, b=8),
        xaxis_title=plan.intent.action.value.title(),
        yaxis=dict(autorange="reversed", type="category", automargin=True),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        "Bars use floating-point values. Equal values use ascending group labels to break ties. Groups without valid values are omitted."
    )


def _comparison_chart(answer: Answer, plan: Plan):
    kind = recommend(plan.intent)
    valid = [r for r in answer.groups if r.value is not None]
    if kind is Chart.RANK:
        _rank_chart(answer, plan)
        return
    if kind is Chart.TABLE or len(valid) < 2:
        return
    if len(answer.groups) > 30:
        st.caption(
            "Use the table for more than 30 groups. Narrow the selection to chart it."
        )
        return
    fig = go.Figure()
    if kind is Chart.TREND:
        # Leave a break when the source has no rows in an intervening month.
        points = []
        previous = None
        for row in answer.groups:
            year, month = map(int, row.label.split("-"))
            position = year * 12 + month
            if previous is not None and position != previous + 1:
                points.append((None, None))
            points.append((row.label + "-01", row.value))
            previous = position
        fig.add_scatter(
            x=[x for x, _ in points],
            y=[float(v) if v is not None else None for _, v in points],
            mode="lines+markers",
            connectgaps=False,
            customdata=[_readable(v) for _, v in points],
            hovertemplate="%{x|%Y-%m} · %{customdata}<extra></extra>",
        )
        fig.update_xaxes(type="date", tickformat="%b %Y", nticks=8)
    else:
        keys = list(dict.fromkeys(r.secondary for r in answer.groups))
        if len(keys) > 6 or any(
            len(r.label) > 45 or len(r.secondary or "") > 45 for r in answer.groups
        ):
            st.caption("Use the table for long labels or more than six series.")
            return
        for key in keys:
            rows = [r for r in answer.groups if r.secondary == key]
            fig.add_bar(
                x=[escape(r.label) for r in rows],
                y=[float(r.value) if r.value is not None else None for r in rows],
                name=escape(key or plan.intent.action.value),
                customdata=[_readable(r.value) for r in rows],
                hovertemplate="%{x} · %{customdata}<extra></extra>",
            )
        fig.update_layout(barmode="group", showlegend=len(keys) > 1)
        fig.update_xaxes(type="category")
    fig.update_layout(
        height=320,
        margin=dict(l=4, r=8, t=12, b=8),
        yaxis_title=plan.intent.action.value.title(),
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _show(catalog: Catalog, plan: Plan, answer: Answer, report, active):
    total = answer.total
    report = _scope_profile(catalog, plan, report)
    with st.container(border=True):
        st.caption("LOCAL RESULT  /  DUCKDB")
        st.subheader(plan.intent.question.capitalize())
        if st.session_state.ask_trace.reuse:
            st.text(explanation(plan, answer))
        if plan.intent.limit and answer.groups:
            first = answer.groups[0]
            st.text(
                " · ".join(x for x in (first.label, first.secondary) if x is not None)
            )
            st.metric(
                "Highest" if plan.intent.sort.value == "descending" else "Lowest",
                _readable(first.value),
            )
            st.caption(
                f"First group · {first.valid:,} valid rows · {plan.metric.unit} · Overall across eligible groups: {_readable(total.value)}"
            )
        elif plan.intent.action is Action.COMPARE:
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
        if not st.session_state.ask_trace.reuse:
            st.text(explanation(plan, answer))
        if answer.rows > total.valid:
            st.caption(
                "Missing group keys and invalid measures are excluded. Group totals use eligible rows only."
            )
        if plan.intent.limit and answer.groups and answer.first_tied:
            st.caption(
                "The leading value is tied. The result limit may hide other groups with the same value."
            )
        if report.duplicate_rows:
            st.warning(
                f"{report.duplicate_rows:,} exact repeats beyond the first in this selection. Default revenue includes repeats."
            )
        if plan.intent.action is Action.COMPARE and total.unique_sum is not None:
            st.write(
                f"Excluding exact repeats gives **{_readable(total.unique_sum)}**. Their signed contribution is **{_comparison(total, _readable)['Difference']}**."
            )
        if plan.bindings:
            st.text("Question filters · " + _filters(plan))
        if Group.MONTH in plan.intent.groups or any(
            item.group in (Group.MONTH, Field.DATE) for item in plan.intent.filters
        ):
            st.info(
                "Observed dates only. Months may be partial. Gaps are not filled with zeros."
            )
        if answer.groups:
            _comparison_chart(answer, plan)
            if plan.intent.limit:
                if answer.ranked_more:
                    st.caption(
                        f"Showing {len(answer.groups)} ranked groups. More eligible groups exist."
                    )
            st.dataframe(_table(answer, plan), hide_index=True, width="stretch")
        st.caption(plan.metric.definition)

    with st.expander("Calculation & SQL"):
        st.write("**Interpreted plan**")
        _describe(plan, catalog)
        st.write("**Dashboard filters**")
        st.caption(
            f"{len(catalog.current)} rows after dashboard filters · {answer.rows} after question filters"
        )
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
            "Dashboard filters apply first. Question predicates use bound values in SQL. The projection includes only required fields. Means use the exact sum divided by the valid row count. A leading ≈ indicates display rounding."
        )
        st.code(answer.sql, language="sql")
        st.caption(
            f"Bound LIMIT = {answer.limit}. Grouped queries reserve one total and one overflow check. Full breakdowns and exact mean rankings allow up to 120 groups. Means are ordered locally using exact ratios."
        )


def _calculate(catalog, plan):
    Route.METRIC.require(Permission.SELECT)
    started = perf_counter()
    try:
        answer = execute(catalog, plan)
        st.session_state.ask_trace.query_seconds = answer.query_seconds
    finally:
        st.session_state.ask_trace.sql_seconds += perf_counter() - started
    st.session_state.ask_plan = plan
    st.session_state.ask_answer = answer
    remember(Turn(Route.METRIC, plan))


def _submit(text, catalog, provider, opt_in):
    state = st.session_state
    previous = state.get("ask_plan")
    result = state.get("ask_answer")
    clear_question()
    trace = Trace(text)
    state.ask_trace = trace
    start = perf_counter()
    try:
        route = route_question(text)
        if route is Route.NOTES:
            trace.engine = "Offline note search"
            search_notes(text.partition(":")[2] if ":" in text else text)
            state.ask_notes = True
            return
        route.require(Permission.SELECT)
        try:
            intent, reuse = resolve(text, previous, result)
        except QuestionError:
            if (
                provider.engine is not Engine.LOCAL
                or state.origin is not Source.SAMPLE
                or provider.model != MODEL
                or "profit" in text.casefold()
            ):
                raise
            inspect_question(text)
            trace.rules_seconds = perf_counter() - start
            body = local_preview(provider, state.origin, text)
            state.ask_pending = (None, body)
            trace.engine = "Waiting for local permission"
            return
        trace.rules_seconds = perf_counter() - start
        if reuse:
            catalog.validate(previous)
            state.ask_plan = previous
            state.ask_answer = result
            trace.reuse = True
            trace.engine = "Offline share from prior verified result"
            return
        plan = catalog.plan(intent)
        if provider.engine is Engine.CLOUD:
            body = preview(provider, state.origin, intent, opt_in=opt_in)
            state.ask_pending = (intent, body)
            trace.engine = "Waiting for Gemini permission"
            return
        if provider.engine is Engine.LOCAL and provider.model != MODEL:
            raise ProviderError(
                "This model is unavailable for Ask Data. Choose local Qwen or offline rules."
            )
        _calculate(catalog, plan)
    except (QuestionError, ProviderError) as exc:
        trace.error = str(exc)
    finally:
        trace.elapsed += perf_counter() - start
        state.ask_trace = trace
        state.approval_id = state.get("approval_id", 0) + 1


def _approval(catalog, provider, opt_in, key):
    state = st.session_state
    trace = state.ask_trace
    key += str(state.approval_id)
    if "ask_pending" in state:
        intent, body = state.ask_pending
        local = intent is None
        st.write(
            "**Local synthetic question**" if local else "**Exact Gemini request body**"
        )
        if local:
            st.text(approved_question(trace.question))
            st.caption(
                "Only this synthetic wording, constraints and the displayed schema go to local Qwen. Verify conditions and rank. Calculation requires separate confirmation."
            )
            with st.expander("Exact Ollama request body"):
                st.code(body.decode(), language="json", wrap_lines=True)
        else:
            st.caption(
                f"POST https://generativelanguage.googleapis.com/v1beta/models/{provider.model}:generateContent · Authentication header omitted"
            )
            st.code(body.decode(), language="json", wrap_lines=True)
        send = st.button(
            "Send once to local Ollama" if local else "Confirm and send once",
            key=key + "send",
            disabled=not local and not has_key(),
        )
    else:
        st.write("**Proposed by local Ollama · Check before calculation**")
        _describe(state.ask_proposal, catalog)
        st.text(state.ask_proposal.metric.definition)
        send = st.button("Confirm and calculate", key=key + "calculate", type="primary")
    if st.button("Cancel request", key=key + "cancel"):
        clear_question()
        st.rerun()
    if not send:
        return
    started = perf_counter()
    try:
        if "ask_proposal" in state:
            plan = state.pop("ask_proposal")
            _calculate(catalog, plan)
        else:
            state.pop("ask_pending")
            Route.METRIC.require(Permission.CLASSIFY)
            if local:
                trace.engine = "Local Ollama interpretation"
                state.ask_proposal = interpret_sample(
                    catalog,
                    provider,
                    state.origin,
                    trace.question,
                    confirmed=body,
                    inference=trace.inference,
                )
            else:
                trace.engine = "Offline rules · Gemini verification"
                intent = propose(
                    provider,
                    state.origin,
                    intent,
                    opt_in=opt_in,
                    confirmed=body,
                    inference=trace.inference,
                )
                _calculate(catalog, catalog.plan(intent))
    except (ProviderError, QuestionError) as exc:
        trace.error = str(exc)
    finally:
        trace.elapsed += perf_counter() - started
    st.rerun()


def _status(trace):
    st.caption("SUBMITTED QUESTION")
    st.text(trace.question)
    model = trace.inference
    calculated = (
        "Prior DuckDB result"
        if trace.reuse
        else "DuckDB"
        if "ask_answer" in st.session_state
        else "No SQL executed"
    )
    st.caption(
        f"{trace.engine} · {calculated} · Ollama calls: {model.calls} · Rules: {1000 * trace.rules_seconds:.1f} ms · Model: {1000 * model.seconds:,.1f} ms · SELECT: {1000 * trace.query_seconds:.1f} ms · SQL path: {1000 * trace.sql_seconds:.1f} ms · Total processing: {1000 * trace.elapsed:,.1f} ms"
    )
    if trace.error:
        st.warning(trace.error)


def _reset_question():
    state = st.session_state
    clear_question()
    history = state.get("history", History())
    state.history = History(
        tuple(t for t in history.turns if t.route is not Route.METRIC)
    )
    state.question_version = state.get("question_version", 0) + 1


def ask_data(frame, current, fields, report, active, prefix):
    state = st.session_state
    st.subheader("Ask Data")
    st.caption(
        f"{len(current):,} of {len(frame):,} rows · Dashboard filters apply first. Question filters affect this answer only."
    )
    with st.expander("Engine & privacy"):
        provider, opt_in = _provider(prefix, state.origin)
        st.caption(
            "Offline rules run first. Choose Ollama with local Qwen to opt in to reviewed sample questions. Cloud transport is disabled. Timings exclude waiting and rendering."
        )
        if provider.engine is Engine.LOCAL and state.origin is Source.SAMPLE:
            st.caption(
                "Try a new synthetic business question or an example below. Use only sample terms, never personal information. Review the exact payload and then the proposed plan. Choose "
                + MODEL
                + "."
            )
            for item in SAMPLE_QUESTIONS:
                st.text(item)
    mapping = _mapping(frame, fields, prefix)
    catalog = Catalog(frame, current, fields, mapping)
    context = (provider, opt_in, tuple(mapping.items()))
    if state.get("ask_context", context) != context:
        clear_answers()
    state.ask_context = context
    key = f"ask-{state.ask_epoch}-{state.get('question_version', 0)}-"
    status, reset = st.columns([3, 1])
    status.text(
        "Selected · "
        + provider.engine.value
        + (
            " / " + (provider.model or "Select a model")
            if provider.engine is not Engine.RULES
            else ""
        )
        + " · Local DuckDB"
    )
    reset.button(
        "Reset question", key=key + "reset", on_click=_reset_question, width="stretch"
    )
    options = (
        "What is total revenue?",
        "Distinct orders",
        "Revenue without duplicates",
    )
    if "ask_plan" in state:
        options = ("By month", "By region", "What is total revenue?")
    quick = None
    for col, label in zip(st.columns(3), options, strict=True):
        if col.button(label, key=key + label, width="stretch"):
            quick = label
    if quick:
        state[key + "question"] = quick
    with st.form(key + "form", clear_on_submit=False):
        question = st.text_input(
            "Business question",
            placeholder="Which region generated the highest revenue?",
            max_chars=160,
            key=key + "question",
        )
        submit = st.form_submit_button(
            "Preview request" if provider.engine is Engine.CLOUD else "Ask",
            type="primary",
            width="stretch",
        )
    st.caption(
        "Try “Top 3 categories by revenue” or “North region ka total revenue kitna hai?” Follow with “By month”. For policy evidence use Notes: or ask How are duplicates handled?"
    )
    if submit or quick:
        _submit(quick or question, catalog, provider, opt_in)
        st.rerun()
    if "ask_trace" in state:
        _status(state.ask_trace)
    if "ask_pending" in state or "ask_proposal" in state:
        _approval(catalog, provider, opt_in, key)
    if "ask_answer" in state:
        _show(catalog, state.ask_plan, state.ask_answer, report, active)
    if state.get("ask_notes") and "evidence" in state:
        st.subheader("Knowledge")
        st.caption(
            "Offline extractive retrieval · Policy text only. No model or table calculation used."
        )
        show_evidence(state.documents, state.evidence)
