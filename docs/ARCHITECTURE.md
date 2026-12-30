# Architecture

## Modular monolith

InsightPilot AI is planned as one Python application with explicit internal
module boundaries. A single deployment keeps local development manageable.
Streamlit pages will collect input and display results. Business rules will live
in the `insightpilot` package so they can be tested independently of the UI.

Phase 0 established `src/insightpilot/__init__.py`. Phase 1 added packaging
and `config.py` for the package log level. The diagram and module names below
describe future work. Arrows indicate calls or handoffs.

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

## Planned package responsibilities

Introduce each subpackage when its first approved use case requires it.

| Subpackage | Responsibility |
| --- | --- |
| `ingestion` | Read supported files, validate structure and report input errors. |
| `analytics` | Calculate profiles, summaries and segment comparisons. |
| `database` | Own connections, enforce query policy and execute approved reads. |
| `semantic` | Define metrics, dimensions, units and valid aggregations. |
| `visualization` | Turn analysis results into chart specifications for the UI. |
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
