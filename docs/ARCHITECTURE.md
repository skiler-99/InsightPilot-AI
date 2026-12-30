# Architecture

## Modular monolith

InsightPilot AI is one Python application with explicit internal
module boundaries. A single deployment keeps local development manageable.
Streamlit collects input and displays results. Business rules live
in the `insightpilot` package so they can be tested independently of the UI.

Phase 0 established `src/insightpilot/__init__.py`. Phase 1 added packaging
and `config.py` for the package log level. Phase 2 added a local
[ingestion API](learning/02_data_ingestion.md) that callers can use without
Streamlit. Phases 3 and 4 added profiling and the local dashboard.

The current path is `app.py` → `dashboard` → validated table → optional
interpretations → shared row mask → profile, views and JSON. A failed read
keeps the old session table. The diagram below includes future components.

```mermaid
flowchart TD
    User[Analyst or stakeholder] --> UI[Streamlit pages]
    subgraph App[Planned Python application]
        UI --> Core[Business analysis workflows]
        Core --> Ingest[Ingestion and validation]
        Core --> Metrics[Metric definitions and analytics]
        Core --> Agents[AI orchestration]
        Agents --> AI[Model services and retrieval]
        Agents --> Metrics
        Metrics --> DB[Validated database access]
        Core --> Models[Forecasting and simulation]
        Core --> Output[Visualization and reporting]
        Output --> UI
    end
    Ingest --> Files[(Local data)]
    DB --> SQL[(MySQL)]
    AI --> Index[(Document index)]
    AI --> Provider[Configured model provider]
```

## Package responsibilities

Introduce each subpackage when its first approved use case requires it.

| Subpackage | Responsibility |
| --- | --- |
| `ingestion` | Implemented in Phase 2. Read a bounded local snapshot and return a validated pandas DataFrame or an actionable error. |
| `analytics` | Implemented in Phases 3–4. Profile source data, preview interpretations, apply filters and export aggregate counts independently of Streamlit. |
| `dashboard` | Implemented in Phase 4. Handle uploads, synthetic orders, session state, Streamlit widgets and Plotly charts. |
| `database` | Own connections, enforce query policy and execute approved reads. |
| `semantic` | Define metrics, dimensions, units and valid aggregations. |
| `visualization` | Future shared chart specifications if another interface needs them. Current charts live in `dashboard`. |
| `ai` | Isolate model providers, prompts and response validation. |
| `rag` | Index documents, retrieve passages and preserve source references. |
| `agents` | Coordinate approved tools, session context and investigation limits. |
| `ml` | Train and evaluate models against suitable baselines. |
| `simulation` | Compare scenarios with explicit inputs and assumptions. |
| `monitoring` | Evaluate metric changes against configured alert rules. |
| `reporting` | Assemble evidence, charts and caveats into reports. |
| `evaluation` | Measure answer quality, grounding and adherence to safeguards. |
| `utils` | Hold small shared helpers once repeated uses justify them. |

## Planned data flow

1. A user supplies a file or asks a question about an approved source.
   File validation reports unusable inputs before analytics begins.
2. For a metric question, the semantic layer resolves definitions and filters.
   Ambiguity should trigger a request for clarification.
3. Analytics uses validated data or requests a restricted, read-only MySQL
   query through the database layer. Generated SQL is a proposal that must pass
   policy checks before execution. Model services receive no database credentials.
4. Optional retrieval supplies relevant passages with provenance. Generated
   explanations must be checked against the calculated results and sources.
5. Charts and reports present the result alongside filters, assumptions,
   limitations and evidence. Users review conclusions before acting.

Keep raw uploads, derived files, indexes and reports outside version control.
Never execute AI-generated code without appropriate validation and isolation.
See the [decision log](DECISIONS.md) for the choices already made.
