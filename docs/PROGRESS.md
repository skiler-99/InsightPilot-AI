# Project progress

**Phase 0 — Project Foundation** · Completed

**Phase 1 — Environment and Dependency Management** · Completed locally

**Phase 2 — Data Ingestion and Validation** · Completed locally

**Phase 3 — Automated Data Profiling** · Completed locally

**Phase 4 — Interactive Analytics Dashboard** · Completed locally

**Phases 5–7 — Ask Data** · Offline workflow verified, live integrations pending

**Phases 8–10 — Offline evidence, session context and investigations** · Completed locally

**Phases 11–13 — Forecasting, simulation and local alerts** · Completed locally

**Phases 14–16 — Reports, evaluation and local deployment** · Verified on Windows and Linux

**Phase 17 — Portfolio and Final Documentation** · Independent review completed

**Last updated** — 2027-01-01

## Phase 0 milestones

- Established the repository layout and `insightpilot` package metadata at
  development version `0.1.0`.
- Added local data and secret exclusions, a blank environment template,
  Ruff configuration and a comment-only dependency file.
- Documented the vision, architecture, technology candidates, roadmap,
  accepted decisions and mentor-led workflow.
- Completed the mentor-led review of all eight project documents and root
  configuration files. Validated the Git exclusions.
- Published all 25 expected files to
  [Skiler-99/InsightPilot-AI](https://github.com/Skiler-99/InsightPilot-AI)
  on `main` in the [initial commit](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119).
  The developer independently verified the remote repository.

## Phase 1 milestones

- Adopted Codex-assisted implementation within approved milestones. Technical
  education continues through a separate mentor conversation.
- Verified the existing Windows environment with Python 3.13.14 and pip
  26.1.2. Activated the development requirements for Ruff 0.17.8 and pytest
  9.2.0 and kept third-party runtime requirements empty.
- Installed `insightpilot` 0.1.0 in editable mode using Flit Core. Added
  explicit package log level configuration and tests for settings, privacy,
  installed metadata and imports from outside the checkout.
- Verified `pip check`, Ruff linting and formatting and all nine pytest cases
  locally in the existing environment and a fresh temporary environment.
  A separate regular wheel installation passed dependency and import checks.
- Added the [Windows setup guide](../README.md#local-development-on-windows),
  [technical handbook](learning/01_environment_management.md) and
  [CI workflow](../.github/workflows/ci.yml).

## Phase 2 milestones

- Implemented `insightpilot.ingestion.load_table` for local CSV, XLSX and
  Parquet snapshots. The caller receives a pandas DataFrame with structural
  metadata. Correctable errors have stable codes and omit source values.
- Verified the editable install, dependency consistency, Ruff linting and
  formatting and 75 passing pytest cases, including all nine Phase 1 cases.
- Verified a regular wheel in a fresh Windows environment outside the checkout.
  The smoke test read all three formats without pytest or Ruff installed.
- Recorded the format contracts, limits and reproduction steps in the
  [Phase 2 handbook](learning/02_data_ingestion.md).
- Applied the Excel review correction. Both new selected-sheet merge cases
  passed (77 total), as did the dependency, Ruff and clean three-format checks.

## Phases 3 and 4

- Phase 3 added type-aware profiles and reversible numeric/date previews.
  The suite passed 91 tests. The four-row reference yielded one missing cell
  out of eight, one duplicate, mean 10/3 and median zero.
- Phase 4 added the local dashboard and synthetic orders. Windows Python
  3.13.14 passed `python -m pip check`, `python -m ruff check .`,
  `python -m ruff format --check .` and `python -m pytest --tb=short`
  (103 passed, including 12 dashboard cases). AppTest covered all formats.
- A fresh environment passed `python -m pip install .`, `python -m pip check`
  and `python -I <absolute-path-to-tests/smoke_install.py>` outside the
  checkout for the smoke step. The installed package imported from
  `site-packages`, profiled three file types and imported the dashboard
  without Ruff or pytest.
- The live browser showed 170 sample rows, 42 for North and 170 after reset.
  Verified Data Quality, a revenue trend and clear. The local health endpoint
  and favicon returned 200 after the [compatibility fix](DECISIONS.md).

## Phases 5–7

- Started on clean `main` at `04589fc` with all 103 baseline tests passing.
  Mocked provider checks brought the suite to 121. Phase 6 passed 134 tests
  covering metric definitions, aliases, mapping and independent references.
- Added Ask Data with source-aware scope invalidation, evidence and a
  constrained DuckDB SELECT. Windows Python 3.13.14 passed
  `python -m pip check`, `python -m ruff check .`,
  `python -m ruff format --check .` and `python -m pytest --tb=short`
  (149 passed, zero failed or skipped). The isolated regular installation
  also read CSV, XLSX and Parquet, profiled each and calculated revenue
  without provider settings or development tools.
- AppTest and a browser verified 61,201 total revenue, a monthly follow-up
  of 42,943 and 18,258, North at 14,183 (9,794 and 4,389), evidence and
  reset. Separate tests verified 168 distinct IDs and 60,390 after excluding
  exact repeats, a difference of 811. These are synthetic observations.

## Phase 7 correction and Phases 8–10

- Applied the reviewed DuckDB setup order to the working tree. All 149
  original tests passed on Windows. Added lockdown readback and failure
  checks, duplicate comparison labels and rejected question handling.
  An unfinished settings cursor initially blocked registration. Consuming
  the complete result fixed it. The corrected suite passed 155 tests.
- Phase 8 added offline lexical retrieval with citations (171 tests passed).
  Phase 9 added route permissions and session context (174 passed).
  Phase 10 added bounded comparisons (181 passed). Final conflict and
  navigation checks brought the full suite to **182 passed, 0 failed,
  0 skipped** on Windows Python 3.13.14, including Streamlit AppTest.
- Ran `python -m pip check`, `python -m ruff check .`,
  `python -m ruff format --check .` and `python -m pytest --tb=short`
  at the milestones. A fresh regular install passed dependency checks
  and `python -I <absolute path to tests/smoke_install.py>` outside the
  checkout. Verified installed imports, all three formats, profiling,
  offline SQL, routing, cited retrieval and comparison without dev tools.
- In the browser, verified total revenue, monthly follow-up and the line 3
  duplicate policy citation. Jan 1–11 to Feb 1–11, 2026 yielded 13,469
  to 18,258 (+4,789). Region and Category reconciled separately. Filtering
  to North and rerunning yielded 2,294 to 4,389. Independent pandas checks
  and additional synthetic tables cover sparse and missing observations.

## Retrieval correction and Phases 11–13

- Applied the reviewed policy qualifier patch to the working tree. Tier,
  Plan and Version regression cases passed, including an unrelated digit
  in a time limit. Windows passed 185 tests after the correction, 192
  after forecasting, 205 after simulation and 215 after monitoring.
- Final Windows Python 3.13.14 checks passed with `python -m pip check`,
  `python -m ruff check .`, `python -m ruff format --check .` (72 files)
  and `python -m pytest --tb=short` (216 passed, 0 failed, 0 skipped).
  The added CSV test covered confirmed interpretations and changing mappings.
  AppTest also exercised Planning with Python socket connections and DNS
  resolution blocked. These checks do not audit all OS network traffic.
- A fresh regular installation imported from `site-packages` outside the
  checkout without pytest or Ruff. The isolated smoke script passed for all
  formats, profiling, local SQL, retrieval, investigation and all three
  planning engines. All nine runtime pins match the installed metadata.
- On 42 synthetic days, ridge won the two validation weeks. Final-week MAE
  was 275.11 versus 820.57 for weekly repetition. See [scores and assumptions](../README.md#planning).
  Perturbing held-out revenue left prior selection and predictions unchanged.
- Browser checks reproduced the exact 63,955.045 scenario and North's
  14,183 baseline. A separate synthetic upload refused a 14-day forecast,
  triggered once at a 20% drop (700 to 560), retained acknowledgement and
  stayed quiet at 21%. Reset cleared history. The sample session stayed intact.

## Alert correction and Phases 14–16

- Verified the two new alert regressions. East and North in either order
  retained one acknowledged record. North alone changed the identity.
  A rise from 10,670 to 12,566 triggered at 17.76% and stayed quiet at
  17.77%. The display now explains the rounding. Suite total 218 passed.
- Phase 14 passed 224 tests. Parsed and rendered the sample report and
  checked its figures against JSON and independent pandas totals. The
  three-page example separates historical results, assumptions and forecasts.
- Phase 15 passed 226 tests. `python -m insightpilot.evaluation` passed
  47/47 synthetic-v1 checks, including four unsupported cases, three
  abstention cases and three mocked adapter checks. A separate augmented
  least-squares fit reproduced the chronological ridge predictions. These
  are regression outcomes on selected inputs, with no live model benchmark.
- Phase 16 passed 227 tests with no failures or skips. Windows Python
  3.13.14 passed `python -m pip check`, both Ruff checks and
  `python -m pytest --tb=short`. A temporary regular install passed
  `python -I <absolute path to tests/smoke_install.py>` from outside the
  checkout, including the PDF and JSON without the development reader.
- The loopback launcher on port 8503 returned HTTP 200. Browser checks
  covered Ask Data, Knowledge, Investigate, Planning and Reports, filters,
  review and clear at desktop and narrow widths. The downloaded North PDF
  matched regeneration from its JSON byte for byte, including 42 rows,
  10 missing cells and 14,183 revenue. Confirmed keyboard view selection
  and a 390-pixel page width without horizontal page overflow.

## Phase 17 portfolio and release review

- Applied the provenance patch with `git apply --check` and `git apply`.
  The original 227 cases and the new all-page regression passed. The final
  Windows Python 3.13.14 run passed `python -m pip check`,
  `python -m ruff check .`, `python -m ruff format --check .` and
  `python -m pytest --tb=short` (232 passed, no failures or skips).
  `python -m insightpilot.evaluation` passed 47/47 synthetic-v1 checks.
  The [case study](CASE_STUDY.md) command passed its 51 selected tests.
- Verified the [demo](DEMO.md) in a browser on loopback port 8504. Checked
  SQL, cited line 3, equal windows, forecast errors, exact scenario, both
  thresholds, review, both downloads and clear. Used Space to select the
  four optional sections. Health returned HTTP 200. The [screenshot](../assets/images/sample-forecast.jpg)
  shows only the running synthetic forecast.
- Compared the browser downloads with `python -m insightpilot.reporting.sample`.
  Only the capture timestamps differed between snapshots. Each JSON reproduced
  its own PDF byte for byte. Inspected all three rendered pages and confirmed
  the visible sample labels. Legacy JSON still renders without inferring origin.
- In Streamlit AppTest, an uploaded copy retained upload provenance. A second
  synthetic Parquet upload totaled 126 and filtered to 41 across two rows.
  The export masked the selection and invalidated the old approval.
- On 2027-01-01 two temporary environments used separate 95-file copies
  without Git internals or the existing environment. The editable install
  (`python -m pip install -r requirements-dev.txt -e .`) repeated the dependency,
  lint, format, 232-test and 47-case passes. It reproduced the generated PDF.
  `python launch.py --port 18519` returned HTTP 200 at `/_stcore/health`.
  The browser walkthrough above used the development checkout.
- The regular install (`python -m pip install .`) passed `python -m pip check`
  and `python -I <absolute path to tests/smoke_install.py>` outside the copy.
  Imports came from `site-packages`. All three formats, profiling, offline
  questions, retrieval, comparisons, Planning, reports and the sample command
  passed without pytest, Ruff or pypdf.

## Independent Linux review

The mentor independently verified the final Phase 17 revision of `0.1.0`
on Linux with Python 3.13.5. The developer reported 232 tests passed, 47/47
synthetic evaluation checks passed, and clean Ruff lint and format checks.
A clean regular installation succeeded, application health returned HTTP 200,
the business calculations reconciled and the supplied JSON reproduced the
PDF byte for byte. These results apply to the reviewed synthetic examples.

Hosted CI is a separate check. Match the exact commit SHA to a push run of
[Python checks](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml)
on Ubuntu before relying on its conclusion.

## Known issues and limitations

Provider HTTP responses and the fixed MySQL view were simulated in tests.
No compatible Ollama host was confirmed. The demonstration used offline rules
and the application's in-memory DuckDB engine. No live provider or external
database was contacted. Live Ollama, Gemini, MySQL and real-world validation
remain pending. See the
[product limits](../README.md#interpretation-and-limits) for memory,
precision and identifier caveats. Preserve the ignored modernization runtime.
Reports require private filter choices to reproduce. Aggregates can reveal
small groups. Socket checks cover Python connection and DNS entry points.
A system-wide network audit is outside their scope. Local deployment
assumes a trusted single-user computer.

## Next step

See the [publication and CI checklist](PROJECT_HANDOFF.md#release-review).
Version tags and GitHub Releases require separate authorization.
