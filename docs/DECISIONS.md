# Architectural decision records

Record accepted decisions here. When a choice changes, add a new record that
references and supersedes the earlier one. Keep candidates in the
[technology plan](TECH_STACK.md) until adopted.

## ADR 001 — Use a Python modular monolith

**Date recorded** — 2026-12-21 · **Status** — Accepted

**Context** — The developer is building a portfolio project progressively.
Analytics, data access and AI services will need clear responsibilities while
the project remains practical to run locally.

**Decision** — Use one Python application with the package rooted at
`src/insightpilot/`. Add subpackages only when their phase requires them.

**Consequences** — Local setup can remain simple. Code reviews must protect
module boundaries because all components share a process and environment.

## ADR 002 — Use Streamlit for the interface

**Date recorded** — 2026-12-21 · **Status** — Accepted

**Context** — The planned dashboard needs interactive exploration and the
developer already works with Python and Streamlit.

**Decision** — Use Streamlit as the frontend. Keep page rendering and user
interaction separate from analysis, database operations and AI services.

**Consequences** — The developer can use Python throughout the application.
Business logic must remain independent of Streamlit session state so it can be
tested separately. No UI is included in Phase 0.

## ADR 003 — Use MySQL for relational analytics

**Date recorded** — 2026-12-21 · **Status** — Accepted

**Context** — The developer uses MySQL locally. Future analytical queries,
including model-generated proposals, need a restricted access boundary.

**Decision** — Use MySQL as the primary relational database. Route analytical
reads through a dedicated database module with restricted, read-only access.

**Consequences** — Future work must validate queries and provision appropriate
permissions. Credentials stay outside version control. No connection or
database user is created during initialization.

## ADR 004 — Build the existing package with Flit Core

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — The project has one pure Python package under `src/`. Local
development and CI need to exercise real installation and agree on a version.

**Decision** — Use PEP 621 project metadata and the Flit Core 3.12.0 backend.
Keep the existing literal `insightpilot.__version__` as the sole version source.
Declare Python 3.13 as the minimum to match the verified development baseline.

**Consequences** — pip can install a wheel or an editable package without
custom build scripts or test-time path changes. Metadata changes require
reinstallation. Earlier Python versions are excluded. Newer minor versions
are permitted by the metadata but remain unverified.

## ADR 005 — Separate development, build and runtime dependencies

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — CI needs the same lint and test tools as a Windows developer.
The package currently uses only the standard library.

**Decision** — Pin direct tools in `requirements-dev.txt`, include the runtime
requirements file and isolate the build backend through `[build-system]`.
Keep runtime metadata in `[project].dependencies` aligned with the runtime
file as dependencies are approved. Run the checks on Python 3.13 in CI.

**Consequences** — Regular installs omit the development tools. Transitive
versions may change between installs. Review changes using a clean environment
before updating pins. Revisit locking if exact dependency resolution is needed.

## ADR 006 — Limit configuration to the package log level

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — There is no application host yet. Configuring the root logger
at import time could interfere with test runners and future interfaces.

**Decision** — Configure the `insightpilot` logger only on explicit request.
Read one allowlisted level from the process environment, reject invalid input
without echoing its value and leave handlers to the host.

**Consequences** — No extra dependency, file access or logging side effect
is needed on import. Future callers must keep sensitive content out of log
messages. The level setting does not redact arbitrary messages.

## ADR 007 — Use one local reader per format

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — Phase 2 needs to validate original headers and row widths,
select Excel sheets and preserve typed Parquet columns for a Python caller.

**Decision** — Return pandas DataFrames. Parse CSV with Python's `csv`
module, use openpyxl for read-only XLSX with defusedxml preflight, and use
PyArrow for Parquet metadata, batches and nullable columns. Pin these direct
dependencies in both installation paths. Keep all three formats available
in a regular installation.

**Consequences** — The package now installs binary wheels even for CSV-only
users. A second Parquet backend, a SQL engine and a validation framework
would duplicate work here. Revisit DuckDB only if an approved task needs it.

## ADR 008 — Validate a bounded snapshot without implicit cleaning

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — Automatic header repair and type inference can obscure input
errors or remove leading zeros. Compressed file sizes can understate the
amount of data a reader will materialize.

**Decision** — Read a local regular file into a bounded snapshot. Reject
ambiguous headers, validate resource limits and preserve nonempty CSV text.
Keep results caller-owned, use stable input error codes and disclose no raw
data in diagnostic messages. See the [limits](learning/02_data_ingestion.md#limits).

**Consequences** — Callers can retain the previous result on failure. Some
valid exports require splitting or re-exporting. The safeguards limit ordinary
expansion but cannot guarantee a process memory ceiling for hostile files.

## ADR 009 — Reject merges on the selected Excel header

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — Read-only iteration can hide merges extending across or below row one.

**Decision** — Record affected ZIP parts during XML preflight. Match the chosen
sheet through openpyxl 3.1.5's private `_worksheet_path` and raise `header`.

**Consequences** — Other sheets remain selectable. Run both horizontal and
vertical merge regressions before changing the openpyxl pin.

## ADR 010 — Keep source quality separate from interpretation

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — CSV preserves literal text. A parse failure must remain
distinguishable from an empty cell.

**Decision** — Compare original values by type and value, with a common missing
marker. Confirmed interpretations supply aligned values and failure flags.
Calculate finite statistics with 38-digit decimal arithmetic and interpolate
quartiles at (count − 1) × probability. Treat boolean, binary, temporal and
mixed text/numeric columns as non-measures.

**Consequences** — Repeated rows count after the first. One distinct non-null
value means constant. All-null columns have zero distinct values. Empty samples
have no percentages. Views can be removed without reconstructing source data.
The UI shows up to 12 significant digits and charts use floating-point values.

## ADR 011 — Keep the dashboard local and session-scoped

**Date recorded** — 2026-12-30 · **Status** — Accepted

**Context** — All views need the same filtered rows and ingestion policy.

**Decision** — Bind Streamlit to loopback, disable telemetry and keep tables
in session state. Pass closed temporary files to the existing reader. Apply
one mask to source and interpretations and export quality counts by position.
Pin Starlette 1.7.0 alongside Streamlit 1.59.1. With Starlette 1.11.2 the
icon request returned HTTP 500 because response headers were skipped.

**Consequences** — No shared data cache or durable workspace. Recompute on
interaction within the existing limits. Include the UI dependencies in the
regular install. Recheck the HTTP response test and browser before upgrades.

## ADR 012 — Restrict providers to classification

**2026-12-30 · Accepted.** Questions may contain personal text. Default to
offline recognition. Only an enum-derived question may reach a model via
fixed HTTP endpoints, with a 15-second socket timeout and a 64 KiB response
limit. Ollama requires local-only operator confirmation and installed weights.
Gemini requires sample provenance, an explicit model, opt-in and confirmation
of the exact body each time. Reject disagreement and unexpected fields.
This limits phrasing and avoids SDK telemetry, tools and automatic fallback.

## ADR 013 — Bind metric roles before calculating

**2026-12-30 · Accepted.** Rows may repeat and field names can conflict.
Resolve aliases or explicit session mappings to compatible column positions.
Separate counts, distinct IDs, finite sums and means. Preserve duplicates
unless displaying a separate comparison. Treat scope changes as invalidation.
Unsupported metrics require clarification. Currency remains unspecified.

## ADR 014 — Use local SQL for the filtered snapshot

**2026-12-30 · Accepted.** The dashboard needs inspectable aggregates without
server setup. Add DuckDB for Arrow projection, decimal sums and grouping sets.
Revalidate each plan before compiling a fixed SELECT. Bind the limit. Never
execute model or user SQL. Use one in-memory connection and one thread per
answer, a 128 MB engine budget, no disk spill, automatic extensions, external
access or Python replacement scans. Refuse excess precision or groups.
Native process memory can exceed the engine budget. MySQL remains a separate
deployment option with a trusted factory and a single preapproved view.

## ADR 015 — Verify isolation before registering data

**2026-12-31 · Accepted.** DuckDB 2.0.1 can process external access settings
before the temporary directory on Linux. Configure an empty path and zero
spill first, disable external access and lock configuration. Read back all
four settings before registering Arrow data. Close on failure and propagate
the error. Recheck these settings on engine upgrades.

## ADR 016 — Separate note evidence from calculations

**2026-12-31 · Accepted.** Policy text can conflict or contain instructions.
Use a bounded, immutable, per-session index, deterministic BM25 ranking and
plain-text line citations. Keep search offline even with a provider selected.
Typed routes limit permissions. Retain six recent plan or citation references
and clear context on evidence or scope changes. This avoids durable storage
and model calls at the cost of conservative abstention and limited recall.

## ADR 017 — Investigate revenue with a fixed comparison

**2026-12-31 · Accepted.** Unequal observation windows and missing groups can
mislead. Compare inclusive intervals under the same mapping, row mask and
repeat policy. Reuse validated SELECTs and reconcile each dimension against
the exact signed difference. Show residuals and unavailable measures.
Limit work to six queries with a 10-second deadline. Checkpoints between
Python stages and SQL interruption cannot guarantee a hard process timeout.

## ADR 018 — Preserve short policy qualifiers

**2026-12-31 · Accepted.** Dropping short tokens allowed a Tier 1 policy to
answer a Tier 2 question. Bind numeric and single-character qualifiers to
six explicit labels and retain standalone digits. This fixes the reviewed
cases while leaving lexical limitations for other identifiers and phrasing.

## ADR 019 — Compare two methods on ordered daily history

**2026-12-31 · Accepted.** Six weeks offer little evidence. Reconcile daily
totals against the scoped catalog, retain repeats and require a 42–365 day
continuous suffix. Use NumPy 2.6.0 directly for six standardized features
and a small ridge solve. Refit at each origin. Select by pooled validation
MAE, breaking ties toward weekly repetition. Freeze before scoring the
final week. This avoids a heavier modeling stack and future leakage.
Floating-point errors and a single holdout limit interpretation.

## ADR 020 — Isolate scenarios and session checks

**2026-12-31 · Accepted.** Hypothetical revenue must never become observed
data. Apply two bounded Decimal multipliers to the verified historical sum.
Compare observed daily windows independently using the investigation change
formula and exact fractions. Require a valid total each day and a positive
denominator. Keep at most 32 session records keyed by revision, scope,
mapping, rule and windows. Refuse overflow to preserve acknowledgements.
Opt-in checks depend on Streamlit reruns and end with the session.

## ADR 021 — Compare effective alert scopes

**2026-12-31 · Accepted.** Reordering equivalent category selections changed
the alert identity. Sort selected labels before forming the scope alongside
the row mask. Preserve acknowledgement for the same check. Continue using
exact fractions for thresholds and explain a rounded apparent tie in the UI.

## ADR 022 — Review one immutable export

**2026-12-31 · Accepted.** Two independent renderers could drift or leak
source text. Recalculate selected analyses, encode only approved aggregate
fields and reuse the frozen JSON bytes for preview, download and ReportLab
rendering. Use pypdf in tests only. Labels and filter values are withheld,
including Unicode input. Reproduction depends on the original private scope.
Small-group inference remains possible even after masking.

## ADR 023 — Separate synthetic checks and local deployment

**2026-12-31 · Accepted.** Verification needs repeatable cases without a
service or credentials. Run synthetic-v1 in its own process with Python
socket guards, mocked adapters, independent numerical references and safe
diagnostics. CI runs it alongside pytest. Launch Streamlit on IPv4 loopback
with the selected interpreter and project settings. This target assumes a
trusted single-user host. No hosting or production hardening is implied.

## ADR 024 — Carry explicit report provenance

**2026-12-31 · Accepted.** A downloaded review can lose its dashboard
context. Carry the existing source enum into the masked snapshot as
`source_kind`. Label every built-in sample page and use the same renderer
for the local sample command. Never classify an upload by name or values.
An absent field in an older snapshot makes no claim about its source.
This additive change keeps schema 1 readable. It records the load path
without authenticating the supplied data or the contents of an edited JSON.

## ADR 025 — Bounded question interpretation

**2027-01-01 · Accepted.** Canonical verification alone could never interpret
a rules miss. Keep routine questions offline and extend the same typed plan
with two groupings, two named equalities and an optional top or bottom 1–20.
Revalidate before a parameterized SELECT. Rank means by exact ratios locally
to avoid ordering by rounded floats. Large mean breakdowns require narrowing.

Permit only six fixed sample paraphrases on the confirmed loopback
`qwen2.5-coder:3b` model. Require approval of the request and separate
confirmation of the locally validated proposal. Keep Gemini's original
vocabulary and block uploads from the new route. This limits language
coverage and preserves predictable disclosure. Schema validation cannot
establish whether a valid plan matches the user's intention. Display the
plan, actual engine and evidence. No new dependency is needed.

## ADR 026 — Flexible local question planning

**2027-01-01 · Accepted.** The fixed list in ADR 025 blocked unseen phrasing.
Retain the examples as regression cases. Keep rules first and permit a new
question only after a local vocabulary and constraint check on the built-in
sample. Require separate approvals for the exact request and for calculation.
Use the installed loopback Qwen model. Disable real cloud transport.

Reuse frozen dataclasses, enums and strict JSON decoding. Bind selected
members, dates and numeric bounds locally. Let the model propose operations
and validate those against explicit conditions and the active catalog.
Only application templates produce SQL. This avoids a new dependency but
requires explicit schema maintenance. Valid paraphrases may be refused.
A structurally valid plan still needs human review.

Compute differences and shares from verified results. Resolve a pronoun
only for a single unambiguous winner or lowest group. Maintain one filtered
scope and leave source rows intact. Benchmark live requests sequentially
under a reviewed manifest, then approve calculations separately. The small
synthetic set measures these workflows only.

## ADR 027 — Stream an explicitly approved local CSV

**2027-01-02 · Accepted.** The ordinary upload and DataFrame limits protect
interactive analytics. Several local exports exceed those limits. Retain
that path intact and add a loopback launcher option for a trusted folder.
Keep the original 18-phase roadmap and version.

Use the standard CSV parser with bounded physical reads and logical records.
Validate direct regular files and check the open handle. Bind each profile to
its file identity and SHA-256 digest. Revalidate on interaction and compare
the bytes consumed during each calculation. Close handles on every exit.
Keep only session-local metadata, a bounded preview and aggregate results.

Use fixed reductions over integer column positions, exact decimal sums and
fractional means. Reject more than 120 groups. No SQL, DuckDB spill, new
dependency or persistent store is needed. Each calculation costs another
scan. Ordinary Ask Data and its locked connection remain separate. A trusted
single-user workstation and stable local files are required.
