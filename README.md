# InsightPilot AI

**From Business Questions to Evidence-Backed Decisions.**

InsightPilot AI is a planned business intelligence and decision support platform
for data analysts, business analysts and business stakeholders.

**Phases 0 and 1 are complete.** The Python package can be installed and
tested locally. Phase 2 (data ingestion and validation) is pending approval.

The [initial commit](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119)
contains the project scaffold, package metadata for development version
`0.1.0` and design documents. There is no runnable application, database
connection or AI service yet.

## Local development on Windows

Use Python 3.13 (verified with 3.13.14) and PowerShell at the repository root.
Check the interpreter before creating an environment. Reuse an existing
project `.venv` if present.

```powershell
python --version
if (-not (Test-Path .venv)) { python -m venv .venv }
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt -e .
& $python -m pip check
& $python -I -c "import insightpilot; print(insightpilot.__version__, insightpilot.__file__)"
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m pytest
```

Expect version `0.1.0` and a path under `src/insightpilot`. Select the same
interpreter in VS Code. No activation, credentials or database are required.
Use `& $python -m pip install .` for a regular installation in a separate
environment without the development tools.

The package has no third-party runtime dependencies. Development requirements
include the runtime file and pin Ruff and pytest. See the
[Phase 1 handbook](docs/learning/01_environment_management.md) for how the
editable install works, logging options, troubleshooting and CI checks.

## The problem

A sales dashboard might show a drop in revenue. To explain the change, an
analyst still needs to check data quality, reconcile the definition of revenue,
compare segments and communicate uncertainty. When these steps live in separate
tools, a stakeholder can struggle to verify how the analyst reached a conclusion.

## Objectives and planned capabilities

| Business question | Planned support |
| --- | --- |
| What changed? | Validate incoming data, profile columns and compare metrics in a dashboard. |
| Where did the change occur? | Break down a metric by segment using shared business definitions and traceable queries. |
| What might happen next? | Evaluate forecasts against historical baselines and communicate uncertainty. |
| What options do we have? | Compare scenarios with explicit assumptions and report the evidence behind each option. |

The [project vision](docs/PROJECT_VISION.md) describes how users would check
the evidence, including when the available data cannot answer a question.

## Proposed architecture and technology

A Python modular monolith will keep Streamlit pages separate from business
logic in `src/insightpilot/`. Dedicated modules will handle MySQL access and
AI services. Pandas, Plotly, retrieval tools and forecasting libraries are
candidates for later phases. See the [architecture diagram](docs/ARCHITECTURE.md)
and [technology adoption plan](docs/TECH_STACK.md).

## Development roadmap

| Phases | Focus |
| --- | --- |
| 0–1 | Repository foundation, then environment and dependencies |
| 2–4 | Ingestion, profiling and interactive analytics |
| 5–9 | Language models, metric definitions, SQL, retrieval and orchestration |
| 10–14 | Investigation, forecasting, simulation, monitoring and reporting |
| 15–17 | Evaluation, security testing, deployment and portfolio documentation |

The [full roadmap](docs/DEVELOPMENT_ROADMAP.md) lists each phase's status,
deliverables and acceptance criteria.

## Working in this repository

- Read [AGENTS.md](AGENTS.md) for the Codex-assisted workflow and scope limits.
- Check [progress](docs/PROGRESS.md) and the [handoff](docs/PROJECT_HANDOFF.md)
  before continuing work.
- Keep private files under the ignored data directories. Review sample data
  before making any exception to the ignore rules.
- Record accepted decisions in the [decision log](docs/DECISIONS.md), changes
  in the [changelog](CHANGELOG.md) and developer reflections in the
  [learning log](docs/LEARNING_LOG.md).
