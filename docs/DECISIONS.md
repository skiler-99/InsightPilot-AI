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
