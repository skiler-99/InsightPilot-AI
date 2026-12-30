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
