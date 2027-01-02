# Project handoff

**Last updated** — 2027-01-02

Phase 17 passed Windows checks and an [independent Linux review](PROGRESS.md#independent-linux-review)
on Python 3.13.5. Start with the [three-minute demo](DEMO.md) and
[revenue case](CASE_STUDY.md). Verify hosted CI separately for each commit.
The original Ask Data upgrade passed independent Linux review. The developer
accepted the subsequent [review corrections](PROGRESS.md#flexible-query-review-corrections).
Live Gemini, MySQL and business KPI validation remain pending.

## Sprint 18

Sprint 18 passed independent Linux review, including additional large-file
boundary tests. The [earlier hosted run](https://github.com/Skiler-99/InsightPilot-AI/actions/runs/53263037549)
covers the baseline `4673a60` only. See [Sprint 18 results](PROGRESS.md#sprint-18)
and the [launch and validation commands](../README.md#large-local-csv).

Review `launch.py` and the three `local_csv.py` modules in ingestion,
analytics and dashboard. Run the synthetic tests without external files.
Use the opt-in validation tool only with authorized exports. Keep those
inputs outside this checkout. Scope is one CSV and whole-file source
measures. Joins, uploaded-data AI, database integration and general KPI
inference are deferred. Verify the hosted push run against its exact commit.

## Ask Data review

Use the repository version for the corrected comparisons and benchmark.
`InsightPilot_Flexible_AI_Query.zip` predates the missing-group warning and
benchmark exit-status fixes. The corrected tree passed 340 tests and both
offline evaluations. The earlier live Qwen measurements were not repeated.
Version `0.1.0`, the sample, the roadmap and dependency pins are unchanged.
See [setup](../README.md#quick-start), [sample conversation](../README.md#ask-data)
and [local verification](PROGRESS.md#flexible-local-query-intelligence).
Run pip check, both Ruff checks, pytest, the offline evaluation and both
offline benchmarks. Live tests need separate authorization. For an approved
synthetic batch, review the request manifest first, then the proposed plans
before confirming SQL. See the [commands](../README.md#synthetic-question-benchmark).

Review `ai/language.py`, `ai/interpretation.py` and `dashboard/ask.py` for
wording limits, origin, approval and invalidation. Inspect `ai/intent.py`,
`semantic/catalog.py`, `database/local.py` and `analytics/answers.py` for
bound conditions, comparisons and explanations. The six prior examples
are regressions. Recheck held-out cases 68, 74 and 76. Maintain the
four-digit year clarification, disabled cloud transport and upload isolation.
Check the [Ubuntu push run](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml)
for the exact commit. The workflow runs the main offline evaluation.
Run the flexible benchmark separately without provider flags.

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
Phases 2–4 were committed in `04589fc`. Check Git status before continuing.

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
  The workflow targets `main` pushes and pull requests.
- For Phases 5–7 reinstall the editable package with the documented development
  requirements. Restart Streamlit to pick up the provider and DuckDB modules.
  Follow the [Ask Data demo](../README.md#ask-data). The dashboard never
  connects to MySQL. Use mocked adapters unless live access is authorized.
  No automatic cleaning is implemented. No license has been chosen.
- Restart Streamlit after code changes.
  Follow the [offline demo](../README.md#knowledge-and-session-context) and
  [comparison](../README.md#investigate). No new dependencies for Phases 8–10.
  Keep note search offline, model approval single-use and investigation
  budgets enforced. Recheck DuckDB lockdown before upgrading the engine.
- Preserve the retrieval qualifier regression tests. Refresh
  editable metadata using the README setup commands for the direct NumPy
  pin. Restart Streamlit and follow the [Planning demo](../README.md#planning).
  Use `analytics.daily` for observed series. Keep scenario output out of
  forecasts and alerts. Checks and acknowledgements exist only in the active
  session. See [progress](PROGRESS.md) for verification and limits.
- Refresh the editable install for ReportLab and install development
  requirements for the PDF tests. Run the [offline evaluation](../README.md#offline-evaluation)
  in its own process. Use [launch.py](../launch.py) for the local dashboard.
  Check the approved PDF and JSON against the current scope. The independent
  review ZIP and synthetic sample outputs belong outside the checkout.

## Release review

Use the [quick start](../README.md#quick-start) in a fresh checkout or
an extracted copy of `InsightPilot_Phase_17.zip`. The separately supplied
`InsightPilot_Sample_Report_17.pdf` and `.json` form one synthetic snapshot.
Keep them together. A new run has its own UTC timestamp. The optional
sections use the settings in the [timed demo](DEMO.md).

The following Phase 5–17 groups were published on `main` as `1f14a09` and
`2ad3cd2` after `04589fc`. [Hosted checks](https://github.com/Skiler-99/InsightPilot-AI/actions/runs/53088459823)
passed for `2ad3cd2`. These results predate the Ask Data upgrade.

1. **feat: integrate offline analysis, planning and reviewed reports** —
   Python changes under `src/insightpilot/` and `tests/`, including
   `src/insightpilot/reporting/sample.py`, `tests/test_portfolio.py` and both smoke scripts,
   plus `launch.py`, `pyproject.toml`, both requirements files, `.env.example`,
   `.gitignore` and `.github/workflows/ci.yml`. Run dependency checks, both
   Ruff checks, pytest, offline evaluation and the regular-install smoke test.
2. **docs: present the synthetic case and reproduction steps** —
   `README.md`, `CHANGELOG.md`, `assets/images/sample-forecast.jpg` and the
   changed Markdown files under `docs/` (ARCHITECTURE, CASE_STUDY, DECISIONS,
   DEMO, DEVELOPMENT_ROADMAP, PROGRESS, PROJECT_HANDOFF and TECH_STACK).
   Verify relative links, the demo, and the [sample pair](../README.md#regenerate-the-sample-review).

Keep generated files and the review archive out of Git. For a push to `main`,
match the published SHA to the [Python checks run](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml)
on Ubuntu with Python 3.13. Check the evaluation step and record the run URL
and conclusion in the publication report. A tag or GitHub Release needs
separate approval.

## Engineering decisions

Use a Python modular monolith with a Streamlit interface. Keep business logic
independent of the UI and isolate model classification and read-only MySQL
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
