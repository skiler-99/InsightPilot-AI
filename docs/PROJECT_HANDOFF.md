# Project handoff

**Last updated** — 2026-12-30

Phases 0–4 are complete locally. Phase 5 awaits a new approved milestone.

## Context

InsightPilot AI is a BCA Artificial Intelligence and Data Analytics portfolio
project. Codex implements engineering tasks within developer-approved milestones.
The developer studies handbooks, code reviews, explanations and practical
exercises with a separate mentor. The long-term goal is to help analysts and
stakeholders answer business questions with traceable evidence.

## Repository snapshot

The [GitHub repository](https://github.com/Skiler-99/InsightPilot-AI) contains
all 25 foundation files on `main`. The developer independently verified the
published repository after the initial commit
[`bd777e3b8a24502280aee2fb1af4676ac799c119`](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119).

Preserve the ignored local directory `.github/modernize/.runtime/` and never
run or modify its scripts.

Phase 0 closure was recorded in `a5aab23` and Phase 1 in `0b3ba4b`.
Check Git status and history before assuming Phases 2–4 have been published.

- The existing Windows `.venv` has an editable install. Follow the
  [setup commands](../README.md#local-development-on-windows) for a new checkout.
- Flit Core reads version `0.1.0` from `src/insightpilot/__init__.py`.
  Development dependencies are pinned in `requirements-dev.txt`. Current
  runtime pins in `requirements.txt` mirror `pyproject.toml`.
- `insightpilot.config.configure_logging()` reads only the optional
  `INSIGHTPILOT_LOG_LEVEL` process variable. No credentials are needed.
- In Phase 1 both Windows development environments passed the import check, `pip check`,
  Ruff lint and formatting checks and nine pytest cases. A separate wheel
  install imported from `site-packages` without development dependencies.
  See the [handbook](learning/01_environment_management.md) for details.
- Phase 2 exposes `load_table`, `LoadResult`, `IngestionError` and
  `ReaderUnavailableError` from `insightpilot.ingestion`. Read the
  [ingestion handbook](learning/02_data_ingestion.md) for CSV text handling,
  worksheet selection, flat Parquet support and resource limits. Keep private
  data out of diagnostics and use only synthetic fixtures.
- Phase 2 local checks passed on Windows, including Ruff, 75 pytest cases and
  an isolated regular installation reading all three formats without dev tools.
  The selected-sheet merged-header correction raised the count to 77.
- Phase 3 exposes `profile` and `interpret` in `insightpilot.analytics`.
  Quality counts always refer to source cells in the current row selection.
- Phase 4 runs from [app.py](../app.py) with the
  [local launch instructions](../README.md#launch-the-dashboard).
  The existing CI commands passed locally with 103 tests. The regular wheel
  smoke test and browser checks are recorded in [progress](PROGRESS.md).
  The workflow targets `main` pushes and pull requests. Hosted results
  for this work remain unverified.
- No automatic cleaning, database or AI integration is implemented.
  Provider research remains exploratory. No license has been chosen.

## Engineering decisions

Use a Python modular monolith with a Streamlit interface. Keep business logic
independent of the UI and isolate future AI services and read-only MySQL
access. See [accepted decisions](DECISIONS.md), [architecture](ARCHITECTURE.md)
and [technology candidates](TECH_STACK.md).

## Developer-reported environment

| Area | Reported setup |
| --- | --- |
| Platform | Windows, PowerShell, Visual Studio Code |
| Reported tools | Python 3.13.14, pip 26.2.1, Git 2.56.1.windows.2 |
| Verified project environment | Python 3.13.14, pip 26.1.2, Ruff 0.17.8, pytest 9.2.0 |
| Database tools | MySQL 8.0 and MySQL Workbench 8.0 CE |
| Hardware | AMD Ryzen 7 7435HS, 24 GB DDR5 RAM, NVIDIA RTX 3050A with 4 GB VRAM |

Check the active environment before relying on these details. A sandbox or a
different checkout may expose different tools.

## Continuing in another conversation

1. Read [AGENTS.md](../AGENTS.md), [progress](PROGRESS.md) and the
   [roadmap](DEVELOPMENT_ROADMAP.md). Check current developer instructions.
2. Confirm the repository root and inspect Git status and existing work.
   Treat this snapshot as historical if the working tree has changed.
3. Review any available CI result separately from local checks. Preserve the
   existing environment and confirm the active interpreter before installing.
4. Await the developer's next approved scope. Implement only the authorized
   tasks, report actual checks and update the records. Educational materials
   are paused until requested again.
