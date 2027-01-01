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
keeps the old session table.

Ask Data recognizes a closed question locally. An optional provider may
propose an action and grouping from the same vocabulary. The catalog resolves
approved fields against the source schema, then projects only the filtered
rows into Arrow. A fresh DuckDB connection runs one compiled SELECT. Streamlit
displays the result and evidence. Knowledge only extracts text from the
session's in-memory index. Investigate compares date slices of the same
filtered table using the catalog and SELECT compiler. Neither path calls a model.

Planning reads the same catalog. Daily totals reconcile to a bounded, dated
SQL sum before forecasting or monitoring. What-if uses the full filtered
historical sum. Only observations feed the daily series. Planning requires
no provider, persistent model, background worker or remote connection.

Reports rebuilds selected calculations from the active catalog. The immutable
snapshot contains only approved aggregates, fixed labels, column positions,
dates and version metadata. Review and downloads share its JSON bytes.
ReportLab draws the PDF from that same snapshot in memory. Changing views
discards download approval. The evaluation command runs separately, without
real adapters, on synthetic inputs.

```mermaid
flowchart TD
    Demo[Built-in synthetic orders] --> Load
    File[CSV / XLSX / Parquet] --> Load
    Notes[Sample notes or TXT / Markdown] --> Index
    subgraph Session[One local Streamlit session]
        Load[Validate and retain explicit source] --> Scope[Interpretations, mapping and filters]
        Scope --> Profile[Source quality and charts]
        Scope --> Catalog[Metric catalog]
        Ask[Ask Data: closed vocabulary] --> Plan[Validate typed plan]
        Catalog --> Plan
        Plan --> SQL[Isolated in-memory DuckDB SELECT]
        SQL --> Observed[Observed revenue and counts]
        Observed --> Compare[Two-window investigation]
        Observed --> Daily[Reconciled daily totals]
        Daily --> Forecast[Weekly baseline and ridge]
        Daily --> Alert[Session checks and acknowledgement]
        Observed --> Scenario[Uniform price and volume assumptions]
        Index[Bounded lexical index] --> Cite[Rank, cite lines or abstain]
        Plan --> Memory[Bounded plans and citation IDs]
        Cite --> Memory
        Observed --> Review[Masked snapshot with source kind]
        Profile --> Review
        Compare --> Review
        Scenario --> Review
        Forecast --> Review
        Alert --> Review
        Review --> Approve[Review and approve]
    end
    Approve --> Export[Matching PDF and JSON]
```

The loopback launcher serves a trusted single-user session. Replacing the
table resets its analysis state. A failed replacement leaves the last valid
selection intact. Alerts run on request or eligible session reruns when
enabled. There is no background monitoring. Scenarios and predictions have
no path back to the observed series.

The [sample command](../src/insightpilot/reporting/sample.py) constructs the
same catalog and export directly from the built-in generator with explicit
`Source.SAMPLE`. It accepts no input table. In the dashboard the load action
sets the origin. An uploaded copy stays an upload. The renderer reads
`source_kind` and labels each synthetic page. Older JSON without that field
remains readable without a claim of origin.

## Question and consent boundaries

```mermaid
flowchart LR
    Q[Local question] --> Route{Approved route}
    Route -->|Notes| BM[Local BM25 and original lines]
    Route -->|Unsupported| Stop[Clarify or abstain]
    Route -->|Calculation| Rules[Recognized canonical intent]
    Rules -->|Default| Check[Validate against local catalog]
    Rules -. Optional .-> Mode{Selected engine}
    subgraph Consent[Explicit operator or user permission]
        Mode -->|Ollama| Local[Confirmed local host and model]
        Mode -->|Gemini| Gate{Built-in sample only}
        Gate -->|Yes| Preview[Opt in and approve exact body once]
    end
    Gate -->|Upload| Stop
    Local --> Loop[Loopback classifier]
    Preview --> Cloud[Cloud classifier]
    Loop --> Match{Matches local intent}
    Cloud --> Match
    Match -->|Yes| Check
    Match -->|No| Stop
    Check --> Compile[Template SELECT with bound values]
```

Rules recognize a small question grammar. The optional classifier checks
an already recognized intent. It cannot supply SQL, invent a metric or write
a conversational answer. The app keeps raw questions, rows, history, notes
and calculations local. Changing scope or leaving the view cancels pending
consent. Local-only operation of the Ollama daemon still requires the host
operator's verification. No automatic cloud fallback exists.

Knowledge ranks terms lexically with BM25 and quotes passages. It has no
semantic embedding search or generative verification. Notes cannot change
metric definitions. Provider and MySQL tests use mocked transports or
fixtures. Live integrations and real-world trials remain unverified. See
[Windows and independent Linux results](PROGRESS.md), the separate
[hosted workflow](../.github/workflows/ci.yml) and [limits](../README.md#interpretation-and-limits).

## Package responsibilities

Introduce each subpackage when its first approved use case requires it.

| Subpackage | Responsibility |
| --- | --- |
| `ingestion` | Implemented in Phase 2. Read a bounded local snapshot and return a validated pandas DataFrame or an actionable error. |
| `analytics` | Profile source data, preview interpretations, apply filters, export aggregate counts and investigate revenue independently of Streamlit. |
| `dashboard` | Implemented in Phase 4. Handle uploads, synthetic orders, session state, Streamlit widgets and Plotly charts. |
| `database` | Phase 7 local template compiler and separate optional fixed-view MySQL reader. |
| `semantic` | Phase 6 metric definitions, session mapping and validated plans. |
| `visualization` | Future shared chart specifications if another interface needs them. Current charts live in `dashboard`. |
| `ai` | Phase 5 offline recognition and isolated optional structured classifiers. |
| `rag` | Phase 8 immutable index, keyword ranking and plain-text citations. |
| `workflow.py` | Phase 9 closed permissions and bounded history of validated plans and passage IDs. |
| `agents` | Deferred. The bounded Phase 10 workflow needs no general tool execution. |
| `ml` | Phase 11 weekly baseline, recursive ridge forecast and chronological scoring. |
| `simulation` | Phase 12 exact comparison for uniform hypothetical price and volume assumptions. |
| `monitoring` | Phase 13 consecutive windows, inclusive rules and immutable alert records. |
| `reporting` | Phase 14 immutable export contract, scope masking, optional recalculation and vector PDF layout. |
| `evaluation` | Phase 15 synthetic requirements, offline runner, per-case results and failure exit status. |
| `utils` | Hold small shared helpers once repeated uses justify them. |

## Evidence flow

1. A user supplies a file or asks a question about an approved source.
   File validation reports unusable inputs before analytics begins.
2. For a metric question, the semantic layer resolves definitions and filters.
   Ambiguity should trigger a request for clarification.
3. The dashboard uses validated local data. The restricted MySQL reader
   remains separate. Only application-owned SQL templates may execute.
4. Document questions retrieve original lines with provenance. The metric
   catalog never reads notes. Investigation evidence comes from table rows.
5. Charts and tables present the result alongside filters, assumptions,
   limitations and evidence. Users review conclusions before acting.

Keep raw uploads, derived files, indexes and reports outside version control.
Never execute AI-generated code without appropriate validation and isolation.
See the [decision log](DECISIONS.md) for the choices already made.
