# Project progress

**Phase 0 — Project Foundation** · Completed

**Phase 1 — Environment and Dependency Management** · Completed locally

**Phase 2 — Data Ingestion and Validation** · Completed locally

**Phase 3 — Automated Data Profiling** · Completed locally

**Phase 4 — Interactive Analytics Dashboard** · Completed locally

**Phases 5–7 — Ask Data** · Offline workflow verified

**Phases 8–10 — Offline evidence, session context and investigations** · Completed locally

**Phases 11–13 — Forecasting, simulation and local alerts** · Completed locally

**Phases 14–16 — Reports, evaluation and local deployment** · Verified on Windows and Linux

**Phase 17 — Portfolio and Final Documentation** · Independent review completed

**Last updated** — 2027-01-02

## Sprint 18

**2027-01-02 · Verified locally on Windows, Python 3.13.14.** This is a
post-roadmap sprint based on `4673a60`. Version `0.1.0`, the original 18
phases, standard upload caps and dependency pins are unchanged.

- [Large local CSV](../README.md#large-local-csv) streams a single approved
  export. The Windows pilot identified different change-time values on path
  and handle queries. Change time is now compared path to path. Both checks
  still require matching device, file ID, size and modification time.
- Ten processed Olist exports were read separately in place. All 194 column
  definitions matched. An independent chunked pandas C reader matched every
  field, its order and each empty count, including ZIP padding, identifiers,
  multiline text, accents and timestamps. Metadata empty counts matched.
- Distinct nonempty order IDs, item price, freight, payments by type, orders
  by status and geolocation by state reconciled against independent sets,
  counters and Decimal sums. The validation used all source records. The
  dictionary, KPI definitions and cross-platform records describe other
  populations including delivered orders. This check does not establish
  revenue or KPI equivalence. No rows or local exports are distributed.
- Fresh process, largest input (87.39 MiB) · 1.830 s for the profile and
  1.830 s for grouped counts, 3.660 s combined. Windows
  `GetProcessMemoryInfo` reported a peak working set of 94.06 MiB. This
  includes the interpreter and imports. Wall time uses `perf_counter` after
  folder selection, excludes Streamlit and reference checks, and may benefit
  from the OS file cache. One measurement is not a performance guarantee.
- `python -m pip check`, both Ruff checks (103 files) and
  `python -m pytest --tb=short` passed. 383 passed in 89.62 s with no failures
  or skips, including 340 prior tests and 43 new tests. A generated 55,001-row
  test exceeded 8 MiB and verified the final contribution. AppTest covered
  launch scope, session isolation, invalidation and failed replacement.
- `python -m insightpilot.evaluation` passed 47/47. The flexible offline
  command returned 25 correct plans, 30 refusals, 22 clarifications and
  25/25 correct calculations with zero model calls. An isolated regular
  installation from local wheels passed pip check and `tests/smoke_install.py`
  from outside the checkout, including CSV streaming and prior workflows.
- A real loopback browser run (health HTTP 200) showed 55,004 generated
  rows and a grouped sum of 673.45, separate zero and unavailable groups,
  and a ten-row preview. An invalid replacement preserved the result.
  Clearing restored ordinary uploads. Browser inputs were synthetic.
- The developer reported that independent Linux review passed all 383 tests,
  the offline evaluation, the flexible benchmark, a clean installation and
  additional large-file boundary checks. See the
  [Python checks workflow](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml)
  for the hosted result of each push to `main`.

## Flexible query review corrections

**2027-01-02 · Windows, Python 3.13.14, version 0.1.0.** Applied the review
patch to the working tree. Streamlit AppTest confirmed that requesting
North, South and West with West filtered out warns about the missing group,
including after a monthly breakdown. A direct comparison showed South
16,183 minus North 14,183 equals +2,000. Top 1 and top 2 retained the
requested limits without a false warning.

- Simulated incorrect accepted answers and request failures each returned
  exit code 1. A safe refusal and a blocked invalid proposal appeared in
  separate counters and returned 0 together.
- `python -m pip check`, `python -m ruff check .` and
  `python -m ruff format --check .` passed (97 files).
  `python -m pytest --tb=short` passed 340 tests in 45.06 s, including
  three new regression cases. No failures or skips.
- `python -m insightpilot.evaluation` passed 47/47.
  `python -m insightpilot.evaluation.flexible` matched the offline baseline
  across 77 cases with 25/55 supported plans correct, 30 refusals,
  22/22 appropriate clarifications and 25/25 calculations correct.
  No provider calls. The developer accepted the independent review
  corrections and authorized publication to `main`.

## Flexible local query intelligence

**2027-01-01 · Windows, Python 3.13.14, version 0.1.0.** This local milestone
supersedes the six-phrase restriction below. The 18-phase roadmap remains
intact. The [review corrections](#flexible-query-review-corrections) above
record the follow-up checks.

- `python -m pip check`, `python -m ruff check .` and
  `python -m ruff format --check .` passed (97 formatted files).
  `python -m pytest --tb=short` passed 337 tests in 43.36 s, including
  the previous 282 and 55 new checks. Zero failures and skips. A focused
  run caught a missing single-winner bar. Restoring it fixed the regression.
- `python -m insightpilot.evaluation` passed 47/47. The legacy
  `python -m insightpilot.evaluation.ask_benchmark` gave 16 correct plans,
  two appropriate clarifications, zero incorrect or failed cases and no
  calls. Mean parsing was 0.314 ms and mean processing 38.082 ms.
- A temporary environment installed the regular package with
  `pip install --no-index --find-links <cached-wheels> .`. Dependency
  checks and `python -I <checkout>/tests/smoke_install.py` passed from outside
  the checkout, including prior formats, reporting, comparison and share
  checks. The four calendar and ranking review targets also passed.
- AppTest covered consent cancellation, stale state, isolated sessions and
  modified synthetic values. Jan 1–11 retained 13,469 across navigation.
  Reset returned an empty range. Initializing the range only on first render
  resolved the prior default/session warning in this run.
- Browser on `127.0.0.1:8521`, health HTTP 200. The five-question sequence
  gave 61,201, South at 16,183, 26.44%, then +2,000 over North. The monthly
  chart retained both regions and the SQL showed two bound list members.
  A separate Hinglish comparison showed zero calls at preview, one model
  call without SQL at proposal and one SELECT after confirmation. Model
  time was 1,861.8 ms and processing took 1,950.5 ms. Clearing removed state.

### Synthetic v2 benchmark

[Cases and expected plans](../src/insightpilot/evaluation/questions.py) and
[approval commands](../README.md#synthetic-question-benchmark) reproduce
the 77-case evaluation. The model never receives the reference plan or
answer. The 12 held-out wordings were excluded from prompt examples.
They were evaluated across development runs, so these are regression results
rather than an independent estimate of general model performance.

| Final run | Correct plans / 55 | Expected clarifications / 22 | Refusals | Invalid proposals | Incorrect accepted | Request failures | Numerical checks | Model calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Offline rules | 25 | 22 | 30 | 0 | 0 | 0 | 25/25 | 0 |
| Rules plus local Qwen | 52 | 22 | 1 | 2 | 0 | 0 | 52/52 | 29 |

The hybrid run used 25 rules answers and 27 correct proposals from 29
requests. All six original examples passed. All 21 unsupported cases and
one ambiguous question stopped. “Best” without a metric needs clarification.
Held-out results were 1/12 offline and 9/12 hybrid. Case 68 used wording
outside the vocabulary. Cases 74 and 76 failed proposal validation. These
three requests produced no answer. Numerical checks used independent pandas
calculations for every confirmed result. One successful interpretation
does not establish support for every equivalent phrasing.

| Final hybrid wall time (ms) | N | Median | P95 |
| --- | ---: | ---: | ---: |
| Rules parsing | 77 | 0.077 | 0.114 |
| Warm loopback chat | 29 | 1,675.913 | 1,826.598 |
| Ollama prompt and token evaluation | 29 | 1,648.524 | 1,803.357 |
| DuckDB SELECT and fetch | 52 | 2.212 | 3.278 |
| Complete SQL path with projection, connection and validation | 52 | 35.147 | 40.963 |
| Rules through calculation | 25 | 32.301 | 40.572 |
| Model route through confirmed calculation | 27 | 1,746.098 | 1,893.043 |
| All cases including early stops | 77 | 33.290 | 1,827.069 |

P95 uses nearest rank. Timings exclude human review, reference scoring,
rendering and process startup. The standalone offline run took 33.415 ms
median and 39.980 ms P95 for its 25 successful calculations. The final
model was already resident. A separate first development request with no
resident model measured 5,938.833 ms, including 3,962.563 ms reported load.

Three earlier batches yielded 12, 25 and 27 accepted correct proposals
out of 30 each. The remaining proposals failed validation. Restricting
unused fields, numeric limits and grouping options improved acceptance.
A general ranking verb change then routed one additional case to rules.
There were 119 sequential benchmark chat requests plus one browser request.
The final reviewed request manifest SHA-256 was
`f9c2238bb03c6bcbfb06de7e4a451b8ae87c8a2796a7b0c3204530966096023b`.
All model runs used only the installed local `qwen2.5-coder:3b`. No live
cloud integration, personal database or real-world data was tested.

## Ask Data upgrade

The original post-Phase 17 upgrade added bounded rankings, two dimensions,
named equality filters, basic Hinglish and follow-ups. Local Qwen initially
supported six approved sample questions. The
[workflow](../README.md#optional-model-access) requires separate approval
to send and calculate. Independent Linux review of the original upgrade
passed 279 tests and 47/47 synthetic checks.
The [successful Ubuntu run](https://github.com/Skiler-99/InsightPilot-AI/actions/runs/53088459823)
covers the earlier published commit `2ad3cd2`.

### Offline phrasing corrections

On 2027-01-01 the review patch added three regressions for filtered rankings,
region-first breakdowns and named months with a year. A bare month explicitly
asks for a four-digit year. On Windows with Python 3.13.14, pip and both Ruff
checks passed, pytest passed 282 tests in 44.83 s and synthetic-v1 passed
47/47 checks. Streamlit AppTest verified five answers using bound filters
and seven clarifications without SQL. The offline benchmark produced 16
correct plans, two expected clarifications, zero errors and zero model calls.
A regular installation from cached wheels with `--no-index` passed
`tests/smoke_install.py` and all four review targets outside the checkout.
The live Qwen measurements below predate these corrections.

### Original upgrade verification

Windows, Python 3.13.14, existing development environment, 2027-01-01.

- `python -m pip check`, `python -m ruff check .` and
  `python -m ruff format --check .` passed (91 formatted files).
- `python -m pytest --tb=short` passed 279 tests in 48.88 s, including
  the previous 232 and 47 new tests. No failures or skips. Streamlit AppTest
  covered the six-turn conversation, rejected questions, session isolation,
  mocked consent, upload restrictions and stale results.
- `python -m insightpilot.evaluation` passed the original 47/47 offline checks.
  In a temporary venv, `python -m pip install .`, `python -m pip check` and
  `python -I <checkout>/tests/smoke_install.py` passed with the last two
  commands outside the checkout. The regular install used site-packages.
- In the browser, the top category was Office at 21,645. A Hinglish North
  question gave 14,183 across 42 rows. **By month** retained North. The
  SQL used a bound condition. Switching engines cleared the old answer.
  Loopback health returned HTTP 200. Streamlit logged a non-blocking
  default/session value warning for the sidebar date range during navigation.

### Synthetic benchmark

Run `python -m insightpilot.evaluation.ask_benchmark` for the first row.
With the [local setup](../README.md#optional-model-access) and permission,
append `--approve-local-sample-prompts` for the second. Times are means
in milliseconds, including clarifications. The two runs end at different steps.

| Run | Correct plans | Incorrect | Clarifications | Failed | Model calls | Rules | Model | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules through SQL or clarification | 16/18 | 0 | 2 expected | 0 | 0 | 0.190 | 0 | 33.607 |
| Qwen through validated proposal | 6/6 | 0 | 0 | 0 | 6 | 0.463 | 981.135 | 1,009.968 |

The rules cases include ambiguous order count and an unnamed North condition.
The live cases all missed the grammar. Only the approved loopback
`qwen2.5-coder:3b` model ran. Each of three earlier six-prompt development
runs produced five correct plans. The first added an unwanted grouping.
The next two each rejected one invalid response. Narrowing region choices
and refining the prompt preceded the final run. No benchmark proposal ran SQL.

One additional live browser question, “Which territory brought in the most
sales?”, showed zero calls before sending and one call with no SQL before
confirmation. After confirmation DuckDB returned South at 16,183. Reset
cleared the result. The model took 7,397.9 ms and processing through calculation
took 7,528.7 ms, excluding human waiting and rendering. There were 25 live
chat requests across development, final benchmark and browser combined.
Model time measures the chat request, excluding the installed-model check.
These curated, prompt-tuned examples give no estimate of general accuracy
or guaranteed latency.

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

Automated adapter tests use mocked transports and a simulated MySQL view.
Only synthetic local Qwen questions have separate live verification.
Live Gemini, MySQL and business KPI validation remain pending. See the
[product limits](../README.md#interpretation-and-limits) for memory,
precision and identifier caveats. Preserve the ignored modernization runtime.
Reports require private filter choices to reproduce. Aggregates can reveal
small groups. Socket checks cover Python connection and DNS entry points.
A system-wide network audit is outside their scope. Local deployment
assumes a trusted single-user computer.

## Next step

Use the [Sprint 18 handoff](PROJECT_HANDOFF.md#sprint-18) to reproduce the
checks. Further implementation requires separate developer approval.
