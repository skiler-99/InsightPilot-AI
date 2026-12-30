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
