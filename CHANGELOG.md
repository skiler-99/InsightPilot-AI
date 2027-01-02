# Changelog

## Unreleased

### Sprint 18 · Large local CSV

- Added an opt-in loopback folder picker, full-file empty counts and a
  bounded text preview. Ordinary uploads retain their original limits.
- Added grouped row counts, exact decimal sums and averages with separate
  empty and invalid counts. Changed files invalidate results.
- Added synthetic scale, path, precision and session tests plus a separate
  read-only reconciliation and process memory command for local use.

### Flexible local query intelligence

- Fixed incomplete group comparisons so filtering out a requested group
  produces a warning before any pairwise difference. Rankings retain their limit.
- Made the flexible benchmark exit with status 1 for incorrect accepted
  answers and failed requests. Refusals and blocked proposals remain separate.
- Replaced the six-question gate with screened sample wording and typed
  proposals. Kept both approvals, disabled cloud transport and retained
  the original examples for regression checks.
- Added bound comparisons, inclusive dates and ranges, selected groups,
  contextual shares, comparison and monthly charts, and separate timings.
- Fixed the sidebar date range's repeated initialization during navigation.
- Added 77 synthetic benchmark questions, separate batch approvals, pandas
  references, offline regressions and regular installation checks.

### Ask Data upgrade

- Added regional and category rankings, per-row extremes, units averages,
  channel mapping, two-field breakdowns and named conditions. English and
  basic Hinglish follow-ups use the last successful plan.
- Accept filters before the ranking metric, region-first breakdowns and full
  English month names with a year. A month alone prompts for the year.
- Added ranked tables, horizontal bars, editable questions, reset, execution
  timings, provider call counts and separate dashboard and question evidence.
- Added opt-in Qwen proposals for six reviewed built-in sample questions.
  Sending and calculating require separate approvals. Gemini restrictions
  and dependency declarations are unchanged.
- Extended the isolated installation smoke test and added synthetic rules,
  adapter and session regressions plus a separate opt-in benchmark.

### Portfolio and reproducibility

- Independent Linux review on Python 3.13.5 confirmed 232 passing tests,
  47/47 offline checks, Ruff lint and formatting, a clean regular install,
  HTTP 200 health, matching calculations and byte-identical PDF regeneration.
- Added explicit sample, upload and unspecified report origins. Every
  built-in sample page now carries a visible **SYNTHETIC SAMPLE** label.
  Older snapshots remain readable and label masking is unchanged.
- Added `python -m insightpilot.reporting.sample`, PDF reproduction and
  upload regressions, and independent checks of the repeat sensitivity.
- Added the [timed demo](docs/DEMO.md), [business case](docs/CASE_STUDY.md),
  a running dashboard screenshot and diagrams of session and consent boundaries.

### Reports, evaluation and local launch

- Added a reviewed aggregate snapshot, a two- or three-page PDF, a matching
  JSON companion and optional investigation and planning summaries.
- Added versioned offline evaluation, a CI check, responsive navigation,
  retained chart and planning controls and a loopback-only launcher.
- Corrected alert identity across reordered categories and explained exact
  threshold decisions when percentage rounding obscures the boundary.

### Local planning

- Added daily revenue reconciliation and a seven-day forecast with two
  validation windows, a frozen final week and a weekly baseline.
- Added exact uniform price and volume scenarios and local, deduplicated
  change alerts with optional checks on scope changes.
- Promoted the existing NumPy 2.6.0 installation to a direct runtime pin.

### Offline evidence and investigations

- Added local TXT and Markdown retrieval with cited excerpts, conservative
  abstention, synthetic notes and per-session index controls.
- Added explicit question routes, bounded plan and citation history and
  invalidation when evidence or analytical scope changes.
- Added two-period revenue comparisons with coverage warnings, signed
  contributions, separate reconciliations and a bounded execution trace.

### Ask Data

- Added an offline question vocabulary, optional local Ollama classification
  and explicitly confirmed Gemini requests restricted to the built-in sample.
- Added session mappings, validated metrics and follow-ups. Local DuckDB
  answers expose filters, exclusions, exact values and SQL.
- Added a separate fixed-view MySQL reader with mocked verification. Live
  provider and MySQL checks remain pending.

### Fixed

- Keep short policy qualifiers such as Tier 2 and Plan A attached to their
  labels during retrieval. An unrelated number cannot satisfy the qualifier.

- Apply and verify DuckDB isolation settings in a portable order before any
  data registration. Close the connection on failed lockdown.
- Label both duplicate policies and the difference in totals and groups.
  Reject unsupported inline filters and clear stale follow-ups and consent.

- Rejected horizontal and vertical row-one merges on the selected Excel
  sheet while allowing unaffected worksheets in the same file.

### Changed

- Marked Phase 0 complete after mentor-led review and publication of all 25
  foundation files in [`bd777e3`](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119)
  on `main`.
- Completed Phase 1 with a verified Windows setup and adopted developer-approved
  Codex implementation milestones with separate mentor-led technical education.

### Added

- Phase 4 local Streamlit dashboard with synthetic orders, file selection,
  filters, Plotly charts, aggregate JSON and Streamlit AppTest coverage.
- Phase 3 type-aware profiling, numeric summaries and reversible text
  interpretations with separate conversion failure counts.

- Phase 2 local CSV, XLSX and Parquet ingestion with structural checks,
  privacy-safe error messages, file and table limits, synthetic tests and
  a [reader handbook](docs/learning/02_data_ingestion.md).
- Phase 0 repository structure and `insightpilot` package metadata for
  development version `0.1.0`.
- Git exclusions for local data, secrets, generated files and the existing
  GitHub modernization runtime.
- Blank environment template, Ruff configuration and dependency placeholder.
- Project vision, architecture, roadmap, technology plan, decision records,
  development logs, handoff and contributor instructions.
- Editable and regular packaging for `insightpilot` 0.1.0, pinned development
  requirements, Ruff checks and pytest coverage for installation and logging.
- Opt-in log level configuration for the package, a GitHub Actions workflow
  and a [Phase 1 technical handbook](docs/learning/01_environment_management.md).
