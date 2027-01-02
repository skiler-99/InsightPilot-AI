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

The standard path is `app.py` → `dashboard` → validated table → optional
interpretations → shared row mask → profile, views and JSON. A failed read
keeps the old session table.

The [large CSV workspace](../README.md#large-local-csv) is a separate
session mode. The launcher passes one approved folder and its filesystem
identity to the loopback process. The UI selects from a server-side list
of direct basenames. `ingestion/local_csv.py` verifies the opened file,
streams strict records and fingerprints the bytes. The session retains a
profile, bounded preview, selection and at most one small result.
`analytics/local_csv.py` uses column positions and fixed reductions over
a second scan. A result is usable only after the digest and file identity
checks succeed. This branch never opens DuckDB, builds a full DataFrame,
invokes a provider or uses the ordinary dashboard's session history.

Ask Data first tries a bounded grammar. A separate opt-in path lets local
Qwen interpret new, locally screened synthetic questions. The catalog resolves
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
    Local[Explicitly approved CSV folder] --> Scan
    Demo[Built-in synthetic orders] --> Load
    File[CSV / XLSX / Parquet] --> Load
    Notes[Sample notes or TXT / Markdown] --> Index
    subgraph Session[One local Streamlit session]
        Scan[Bounded CSV scan] --> Large[Empty counts and limited preview]
        Large --> Rescan[Rescan and verify identity]
        Rescan --> Groups[Count, sum or average]
        Load[Validate and retain explicit source] --> Scope[Interpretations, mapping and filters]
        Scope --> Profile[Source quality and charts]
        Scope --> Catalog[Metric catalog]
        Ask[Ask Data rules or reviewed local proposal] --> Plan[Validate typed plan]
        Catalog --> Plan
        Plan --> SQL[Isolated in-memory DuckDB SELECT]
        SQL --> Observed[Observed revenue and counts]
        Observed --> Compare[Two-window investigation]
        Observed --> Daily[Reconciled daily totals]
        Daily --> Forecast[Weekly baseline and ridge]
        Daily --> Alert[Session checks and acknowledgement]
        Observed --> Scenario[Uniform price and volume assumptions]
        Index[Bounded lexical index] --> Cite[Rank, cite lines or abstain]
        SQL --> Memory[Bounded plans and citation IDs]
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
flowchart TD
    Q[Session question] --> Route{Approved route}
    Route -->|Notes| BM[Local BM25 and original lines]
    Route -->|Calculation| Rules{Rules and validated context}
    Rules -->|Recognized| Check[Typed plan and active catalog]
    Rules -->|Share| Prior[Verified untied result and denominator]
    Rules -->|Unrecognized| Eligible{Sample and chosen Qwen}
    Eligible -->|No| Stop[Clarify or stop]
    Eligible -->|Yes| Screen{Business terms and explicit conditions}
    Screen -->|Rejected| Stop
    Screen -->|Safe| Preview[Review exact normalized request]
    Preview -->|Single approval| Model[Installed loopback Qwen]
    Model --> Parse{Strict JSON and condition checks}
    Parse -->|Rejected| Stop
    Parse -->|Valid| Propose[Resolve fields against session catalog]
    Propose --> Confirm{Review calculation}
    Confirm -->|Cancel| Stop
    Confirm -->|Approve| Check
    Check --> SQL[Locked DuckDB SELECT with bound parameters]
    SQL --> Evidence[Exact values, deterministic explanation and charts]
    Prior --> Evidence
```

`analytics/answers.py` resolves follow-ups from the last successful answer.
Only an untied, single ranked group supplies a pronoun target. An explicit
peer comparison carries both groups into a monthly breakdown. Shares reuse
the verified answer. No history goes to a model. Navigation cancels pending
approval and scope changes invalidate the previous result.

`ai/language.py` screens ASCII business vocabulary, names from the synthetic
domain, explicit calendar years and numerical predicates. It binds each
condition locally and preserves its operator and values. `ai/interpretation.py`
sends only reviewed wording, instructions and schema to the confirmed
loopback host. The JSON proposal uses stable IDs for metric, aggregation,
both dimensions, order, limit, filter references, clarification and chart.
Its filter references must exactly match the locally extracted conditions.
The validator rejects unknown keys, invalid types, conflicts and tool calls.
Field mapping and actual values are resolved locally. The chart suggestion
is advisory. Result shape, group count and data quality govern rendering.

The six original examples remain regressions. The model has no access to
SQL or tools. Gemini transport is disabled, with the legacy format retained
for previews and mocked tests. The operator remains responsible for Ollama
host isolation. No upload enters the flexible route.

The catalog resolves positions against the full source. The compiler projects
dashboard-selected rows, applies up to two bound predicates and groups
on up to two internal keys. One grouping set gives the overall value before
the ranking limit. SQL orders by aggregate then label, except for means,
which use exact ratios over at most 120 groups locally. A second check of
the typed plan precedes each fresh locked connection. The aggregate evidence
uses the same filter intersection. Lists contain at most five members. Thresholds
and ranges operate on typed source rows before aggregation. See
[ADR 026](DECISIONS.md#adr-026--flexible-local-question-planning).

Knowledge ranks terms lexically with BM25 and quotes passages. It has no
semantic embedding search or generative verification. Notes cannot change
metric definitions. Automated tests use mocked transports or fixtures.
An opt-in synthetic local Qwen benchmark runs separately. Live Gemini,
MySQL and real-world trials remain unverified. See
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
| `ai` | Offline grammar, canonical verification and restricted local sample interpretation. |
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
