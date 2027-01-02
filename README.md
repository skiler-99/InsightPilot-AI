# InsightPilot AI

**Did revenue rise, or did the way we count orders change?** InsightPilot AI
helps analysts check a sales export, trace totals to their definitions and SQL,
and share a reviewed PDF with matching JSON. It runs locally with Python,
Streamlit, pandas and DuckDB. The default workflow needs no account or model.

[Three-minute demo](docs/DEMO.md) · [Revenue case study](docs/CASE_STUDY.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Limits](#interpretation-and-limits) ·
[Verification record](docs/PROGRESS.md)

**Try it** — Choose **Load sample data → Ask Data → Distinct orders**.
The [synthetic sample](src/insightpilot/dashboard/data.py) has **170 rows**
and **168 distinct orders**. Ask `Revenue without duplicates` to see why
two exact repeats account for **811** of **61,201** revenue units.

## Quick start

From a fresh source folder with Python 3.13, choose one setup. Package
installation requires access to the dependencies. The demo runs offline.

**Windows PowerShell**

```powershell
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -e .
.\.venv\Scripts\python.exe launch.py
```

**Linux**

```bash
test -d .venv || python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -e .
.venv/bin/python launch.py
```

Open [127.0.0.1:8501](http://127.0.0.1:8501). Stop with Ctrl+C.
See [Windows checks](#local-development-on-windows), [Linux checks](#local-setup-on-linux)
and [port overrides and troubleshooting](#launch-the-dashboard).

### What you can verify locally

- Load CSV, XLSX or Parquet. Inspect missing data, confirm text interpretations
  and compare segments under the same filters.
- [Open a large local CSV](#large-local-csv) to check every row and group a
  count, sum or average without raising the ordinary upload limits.
- Use a small set of [supported questions](#ask-data) and inspect the calculation.
  [Knowledge](#knowledge-and-session-context) retrieves cited lines by keyword.
  The default engine runs offline. Optional [local Qwen](#optional-model-access)
  can propose a plan for new English or Hinglish questions on the sample.
- [Compare equal windows](#investigate), backtest a seven-day forecast, model
  price and volume assumptions, and check a threshold in the active session.
- [Approve a masked review](#reports) or [regenerate the sample pair](#regenerate-the-sample-review).

![Planning on 42 synthetic days showing observed revenue, final backtest and seven future estimates](assets/images/sample-forecast.jpg)

*Running dashboard, Planning → Forecast. The validation weeks selected ridge.
The short synthetic history limits what the final week's error can tell us.*

**Phase 17 baseline** — Windows (Python 3.13.14) and an independent
Linux review (Python 3.13.5) each passed 232 tests and 47/47 offline checks.
The [verification record](docs/PROGRESS.md#independent-linux-review) covers
installation, report reproduction and the scope of the synthetic checks.
See [Python checks](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml)
for hosted CI results by commit. The subsequent [Ask Data update](docs/PROGRESS.md#flexible-local-query-intelligence)
has separate Windows and local Qwen results. [Sprint 18](docs/PROGRESS.md#sprint-18)
checks ten local processed exports for source-level agreement. Live Gemini,
MySQL and business KPI validation remain open.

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

Development requirements include the runtime file and pin Ruff, pytest and
the PDF test reader pypdf. See the
[Phase 1 handbook](docs/learning/01_environment_management.md) for how the
editable install works, logging options, troubleshooting and CI checks.

## Local setup on Linux

Use a checkout with CPython 3.13 and venv support. At the repository root run

```bash
test -d .venv || python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -e .
.venv/bin/python -m pip check
.venv/bin/python -m pytest
.venv/bin/python launch.py --port 8501
```

## Launch the dashboard

From the repository root after setup, run the following in PowerShell.
The root contains both the entry point and the local Streamlit settings.

```powershell
.\.venv\Scripts\python.exe launch.py --port 8501
```

Open [localhost](http://127.0.0.1:8501). Stop with Ctrl+C and restart after
code changes. Usage telemetry and file watching are disabled. The launcher
sets the repository as the working directory and binds to `127.0.0.1`.
This is a single-user local installation. It has no public deployment,
authentication or multi-user access control. Keep the offline default.

- If the port is busy, change `--port 8501` to `--port 8503` and open
  [port 8503](http://127.0.0.1:8503). Check `/_stcore/health` on the same
  address. A healthy server alone says nothing about calculations.
- To recreate a clean installation, choose an unused environment directory
  such as `.venv-review`, run `python -m venv .venv-review` on Windows or
  `python3.13 -m venv .venv-review` on Linux, then substitute that directory
  for `.venv` throughout. For an installed package without development tools
  replace the install arguments with `-m pip install .` and omit pytest.
  Launch from the checkout, which supplies the app and local configuration.
- For missing imports, check the interpreter with `-c "import sys; print(sys.executable)"`
  and rerun installation with the same interpreter. Package installation
  needs access to the pinned packages or a populated local cache. On Linux
  use a Python distribution with venv and matching binary wheels available.

### Large local CSV

This optional workspace reads one trusted, comma-separated export directly
from the computer running Streamlit. Approve a dedicated folder containing
only files you intend to make available to **every local browser session**
on this port. There is no login. Without the option the launcher exposes no
folder picker. Stop the server with Ctrl+C to revoke access.

From the checkout in PowerShell, after the [quick start](#quick-start) setup,
run the following and enter the absolute folder name when prompted.

```powershell
$python = ".\.venv\Scripts\python.exe"
$folder = Read-Host "Trusted local CSV folder"
& $python launch.py --local-csv-dir "$folder"
```

On Linux use `.venv/bin/python launch.py --local-csv-dir "$folder"` with a
local absolute directory. Open [the local app](http://127.0.0.1:8501).

1. In **Large local CSV**, choose a basename and **Open large CSV**. From an
   existing table, use **Select local CSV** in the sidebar. Use **Refresh CSV
   list** after creating or replacing files. A failed load keeps the previous
   valid selection.
2. Inspect **Column quality**. Each percentage uses all data rows. Header-only
   files have no percentage. **Show text preview** reveals only the first
   10 rows and 12 columns, shortened to 120 characters per value.
3. Choose **Row count**, **Sum** or **Average**, then **Group by** or leave
   **All rows** selected. For arithmetic explicitly select a measure. Click
   **Run calculation**. Every calculation rescans the entire file. Repeat
   rows count, and an empty group key has its own flag.
4. Use **Clear dataset** to discard the selection or **Replace dataset** for
   the ordinary dashboard. Switching sources clears previous filters,
   answers, approvals and reports. Large CSV mode has no joins, filters,
   model access, automatic metric mapping, forecasting or reports.

**Limits and interpretation**

- At most 128 MiB, 1,250,000 data rows, 64 columns and 25 million cells.
  Use UTF-8 with an optional BOM, a header, double-quoted fields and doubled
  internal quotes. Multiline fields are supported. Limits are 256 characters
  per header, 16,384 per field and 65,536 per record including line endings.
  The reader trims and normalizes header names and rejects blank or duplicate
  names, NULs, invalid quoting, malformed UTF-8 and inconsistent widths.
- A blank record is an all-empty row. Only zero-length fields are empty.
  Spaces, leading zeros, timestamps and literal `NA` stay text. Select
  measures carefully. Arithmetic accepts a sign, 1–24 integer digits and
  optionally a point and 1–12 fractional digits. No exponent, currency
  symbol, thousands separator or surrounding whitespace is accepted.
  Empty and invalid numbers are counted separately. Sums are exact decimals.
  Averages divide by valid rows and display six decimals. A group with no
  valid numbers has no sum or average.
- Results stop above 120 groups or 256 characters per key. No partial totals
  are shown. Use a smaller folder if it exceeds 2,000 direct entries or
  250 eligible CSVs. Hidden dot files, links, special files, nested files,
  URLs and network shares are excluded. Use a trusted local disk. Network
  mounts that the OS presents as ordinary local paths cannot always be detected.
- There is no imported database or temporary dataset. Each interaction
  rechecks the selected file, so slower disks can add latency. A changed
  source invalidates results on the next interaction. This is not a file
  watcher. Closing a handle or clearing session state does not guarantee
  immediate memory erasure or eviction from OS caches.

**Optional local reconciliation**

For the matching ten processed exports, supply the separate project root
containing `data/processed` and `reports/processed_schema_metadata.csv`.
The [validation command](tools/validate_local_csv.py) reads files in place
and prints aggregate diagnostics in the order defined by `TABLES`. It is
separate from CI. Run the benchmark as a new process.

```powershell
$python = ".\.venv\Scripts\python.exe"
$project = Read-Host "Local E-Commerce project root"
& $python -I -B tools/validate_local_csv.py --project "$project"
& $python -I -B tools/validate_local_csv.py --project "$project" --benchmark
```

The independent reference compares every decoded field with pandas in
4,096-row chunks, then checks source counts and monetary sums with Python
Decimal. Peak process memory includes Python and imported libraries.
See the [verification record](docs/PROGRESS.md#sprint-18) for scope and limits.

### Sample workflow

1. Choose **Load sample data**. Overview shows 170 rows, 40 missing cells
   out of 1,360 and two repeated rows.
2. In the sidebar select **North** under Categories. Data Quality now shows
   42 rows and 10 missing cells. Sort the table or download the aggregate JSON.
3. Reset filters. In Explore choose **Date trend**, **Measure · Revenue**
   and **Sum**. Clear the dataset to return to the start.

To use a file, pick the CSV delimiter or Excel worksheet and click **Load file**.
Replacement succeeds only after validation. Files use a temporary directory
during loading. The table, filters and interpretations stay in this session.
The JSON contains filtered counts and flags by column position, without source
names or records. Review aggregates for sensitivity before sharing.

### Ask Data

1. Load sample data and choose **Ask Data**. Leave **Offline rules** selected.
2. Ask **What is total revenue?** Expect **61,201**, including two repeats.
   Follow with **Break that down by month**. January and February contribute
   42,943 and 18,258 over the six-week observation window. Avoid comparing
   these as two full months.
3. Filter Region to **North**. The old answer clears. Ask **total revenue by
   month** to see 14,183 across 42 rows. Open **Calculation & SQL** to inspect
   the field, filters, valid rows, exact values and bound query. Reset filters
   and ask again to restore the full scope.

| Question | Calculation |
| --- | --- |
| Row count | All filtered source rows, including repeats |
| Distinct orders | Unique non-null order IDs, preserving source type |
| Total revenue or total sales | Sum of finite revenue values, currency unspecified |
| Average revenue | Revenue sum divided by the count of valid revenue rows |
| Total units | Sum of finite units |
| Maximum revenue or minimum units | Extreme value on a single valid row |
| Which region generated the highest revenue? | Rank regional sums, with South first at 16,183 on the sample |
| Show me the top 3 categories by revenue. | Office 21,645, Travel 19,824 and Home 19,732 |
| Bottom 2 channels by average units | Lowest two means of valid unit values |
| North region ka total revenue kitna hai? | North only, 14,183 across 42 rows |
| Revenue by month and category for South region and channel Online | Two grouping fields and two named conditions |
| Revenue without duplicates | Both totals and their difference, comparing exact source rows |

Try this sequence in **Offline rules** with the sidebar filters reset.
Ask `What is total revenue?` → `Break it down by region` → `Show the highest one`
→ `Now show the top 3` → `What about North?` → `Break that down by month`.
The last step keeps North and shows 9,794 for January and 4,389 for February.
**Reset question** clears the question, answer, pending approvals and metric
history. A new metric starts fresh. After rejection, edit the retained text
and name the metric again.

- Questions allow 160 characters. Matching ignores case. Basic Hinglish,
  sales/turnover and quantity are supported. For filters name the field,
  e.g. `revenue for North region` or `units for month 2026-01`. An unqualified
  `Revenue for North` requires clarification. Use the sidebar for ranges.
- Try `Top 2 categories in North region by revenue` or `North region revenue by month`.
  For a specific month, use the full English month name and a four-digit year,
  as in `What is the total revenue in January 2026?`. Ask Data never assumes a year.
- Choose up to two of region, category, channel and calendar month for a
  breakdown and up to two named conditions on different fields joined by **and**.
  Dashboard filters apply first. Question conditions affect only the answer
  and its follow-ups. Resolve ambiguous fields in **Field mapping** after
  confirming numeric and date text. A change of data, mapping, interpretation,
  scope or engine clears stale results.
- Top and bottom rankings accept 1–20 groups. Equal values use ascending
  labels. Missing keys are excluded and groups without valid values are
  omitted from rankings. Zero counts as a value. Empty measures show
  unavailable. All-group breakdowns and exact mean rankings allow 120 groups.
  Means use exact ratios and decimal sums have a conservative 38-digit budget.
- Check the submitted question, engine, model calls and elapsed time.
  **Calculation & SQL** shows both filter scopes, the plan and exact values.
  Profit, causes, custom SQL and open-ended chat remain unsupported.

**Compare groups and check contributions**

Ask **What is total revenue?** → **Which region contributed the most?**
→ **What percentage did it contribute?** → **Compare it with North.**
→ **Break that down by month.** South contributed 16,183 of 61,201
(26.44%) and exceeded North by 2,000. The last answer groups both regions
by calendar month. A tie, missing context or a multi-group reference
requires clarification. Share calculations need an additive metric and
a positive denominator. The denominator covers eligible groups before
the ranking limit. Open **Calculation & SQL** for exact results.

If you compare North, South and West with West filtered out, Ask Data warns
that a requested group is missing. Ask for North and South alone to see
their difference. Top-N rankings can intentionally omit groups.

| More offline examples | Scope |
| --- | --- |
| `Revenue for region in North, South` | Combined revenue for two members |
| `Compare revenue by category in Office, Travel` | Separate totals for the selected categories |
| `Revenue where units > 3` | Source rows with strictly more than 3 units |
| `Revenue where units between 2 and 5 and North region` | Both endpoints included, intersected with North |
| `Row count where revenue less than 150` | Rows matching a strict upper bound |
| `Revenue where date between 2026-01-01 and 2026-01-11` | Inclusive ISO dates |
| `Revenue in 2026` | Observations within the named calendar year |

Lists accept 2–5 distinct names. Use `above`, `below`, `equals` or
`between` for row-level revenue or units. Dates accept `before`, `after`,
`on` and `between`. Use at most nine integer and six fractional digits
in offline numeric conditions. Ranges exclude missing values. Use the table
for high-cardinality comparisons. Charts omit gaps and use approximate
plot positions. These summaries describe observed values and establish no cause.

**Revenue without duplicates** shows 60,390 excluding exact repeats, 61,201 including them and a difference
of 811 on the full sample. The source remains intact.

### Knowledge and session context

With the sample loaded, open **Knowledge** and choose **Add sample notes**.
In **Ask Data**, try **Total revenue**, **By month**, then **How are duplicates
handled?** The first two answers have SQL evidence. The third opens a plain
text excerpt from line 3 of `Order policy.md`. Use **Notes:** before another
document question or search directly in Knowledge. A refund policy question
has insufficient support in the sample.

- Select local UTF-8 TXT, MD or Markdown files and click **Index documents**.
  Up to 8 documents, 64 KiB each, 256 KiB and 256 passages in total. Keep
  lines within 800 characters. Failed batches leave the index intact.
  Identical bytes share an ID and cannot be added twice. Different documents
  may have the same name. Remove one by ID or use **Clear documents**.
- Blank lines, 8 lines or 800 characters delimit passages. Search accepts
  200 characters. BM25 ranks matches covering all normalized keywords.
  A minimum normalized best score of 0.30 gates up to three 800-character
  excerpts and a single extract of at most 240 characters. Different accounts
  can trigger abstention even when compatible. Lexical matching can miss
  paraphrases and contradictions. Short codes after tier, plan, level,
  version, grade and class stay attached to that word. "Within 2 days"
  cannot satisfy "Tier 2". Other identifiers and complex conditions can
  still be ambiguous. Inspect the original lines.
- Notes stay in session memory and never reach a provider or change a metric.
  **Clear history** removes answers, approvals and up to six recent plan or
  citation references while keeping documents. Scope, mapping, interpretation,
  provider, model and index changes invalidate context. Navigation cancels
  pending approval. **Clear dataset** also removes documents.

### Investigate

With all sample rows selected, click **Compare Jan 1–11 with Feb 1–11, 2026**.
Revenue rises from 13,469 to 18,258 (+4,789). Both windows cover 11 observed
days. The baseline includes two exact repeats. Filter to North and rerun for
2,294 to 4,389. Open **Investigation trace** to inspect the scope, calculations,
SQL and stop reason. **Reset investigation** clears the comparison.

For custom periods, select two inclusive, ordered, non-overlapping ranges.
The current filters and mapped revenue and date columns apply throughout.
Compare observed days and excluded measures before interpreting the change.
Gaps do not imply zero sales. Percentages require a positive baseline.
Region and Category each reconcile separately to the same change. Never sum
across dimensions or infer causation. Missing keys have a separate bucket.
Absent groups contribute zero recorded revenue. Groups with observations but
no valid revenue remain unresolved. Review residuals for hidden or unresolved
groups. Each dimension shows at most 20 groups. The run allows six SELECTs
and a 10-second deadline checked between stages and during SQL execution.

### Planning

Load the synthetic orders and open **Planning**. All three tools use the
same filtered rows, confirmed interpretations and Ask Data field mappings.
Revenue includes exact repeats and excludes missing or non-finite amounts.
Currency is unspecified. For CSV, confirm numeric revenue and ISO dates via
**Interpret text columns**. Resolve ambiguous fields in **Ask Data**.

**Forecast** plots observed daily revenue, a final backtest and seven future
estimates. Daily totals reconcile to the validated SQL sum over at most
365 calendar days ending on the latest usable filtered date. Undated rows
are excluded. A day needs at least one finite measure. A missing day or a
day with no valid amount breaks the series. Zero and negatives remain valid.
Forecasting needs a recent run of at least 42 days.

On the sample, train through Jan 21 and Jan 28 to predict the following seven
days each time. Lowest mean absolute error (MAE) across these 14 predictions
wins, with ties going to the weekly baseline. Freeze that choice before
scoring Feb 5–11 using data through Feb 4. Refit through Feb 11 for Feb 12–18.
Longer histories use the same three trailing weeks and expanding training sets.

| Sample method | Validation MAE | Validation RMSE | Final MAE | Final RMSE |
| --- | ---: | ---: | ---: | ---: |
| Repeat the prior week | 627.71 | 728.78 | 820.57 | 892.38 |
| Ridge regression (selected) | 223.49 | 268.59 | 275.11 | 328.61 |

Errors are in daily revenue units. Root mean square error (RMSE) gives
larger misses more weight. Ridge uses lags of 1 and 7 days, trailing 3- and
7-day means and weekday sine/cosine. Each origin fits scaling and weights
anew (L2 penalty 1, unpenalized intercept). Its seven steps feed predictions
back into later features. The sample provides 14, 21 and 28 training examples
at evaluation and 35 at refit. Short synthetic history limits conclusions.
Forecast calculations use floating point. No confidence bounds are inferred.

**What-if** starts with historical revenue across the entire selection,
including undated rows. Enter independent uniform price and volume changes
from −100% to +500% with up to two decimal places. Press Enter for each.
On the sample, +10% and −5% multiply 61,201 by 1.045 for 63,955.045,
a change of +2,754.045. Exact decimals remain visible beside amounts rounded
to two places with ties to even. Percent change requires a positive baseline.
Use **Reset assumptions** for identity. No estimated elasticity, feedback
into actuals, training or alerts, or inferred profit.

**Alerts** compares the latest two consecutive windows of 1–28 days each,
including both endpoints. Choose Rise or Drop and a threshold of 0.01–1000%.
**Check now** uses the unrounded change divided by a positive baseline.
Equality triggers. Missing daily totals or nonpositive denominators make the
check unavailable. On the sample try **Rise**, **15%**, **7 days** for
10,670 → 12,566 (+17.77%). Acknowledge and check again to see one record.

Automatic checks are off by default. When enabled they run on activation
and on a new table, interpretation, mapping, rule or scope change during
dashboard reruns, including on other views. They never poll files, send
messages or run after closure. Each session retains at most 32 alerts.
The table revision, filters, mapped columns, rule and dates identify a check.
Acknowledgement keeps that identity. At capacity the app warns instead of
evicting older records. Replacing the table clears history and keeps enabled
rules. **Reset monitoring** clears records and disables automatic checks.

Selection order does not change an alert's identity. A rise from 10,670 to
12,566 rounds to 17.77% for display. It triggers at 17.76% and falls below
17.77% when compared exactly.

### Reports

Open **Reports** with any loaded table. No previous question is needed.
Check the current selection, executive summary and masked JSON. Add a
forecast directly or first run **Investigate**, configure **What-if** or open
**Alerts** to select those sections. Each uses current observations and
settings. The alert section recalculates the rule without recording an alert.
Choose **Approve this snapshot** to enable both downloads. Changing scope,
options or view requires fresh review. Clearing data removes the snapshot
from the session. Previously downloaded files remain on the local device.

The report includes a UTC timestamp, package version, historical KPIs,
quality counts and a calculation appendix. It uses the latest six observed
months when available, with cell coverage as a fallback. Partial periods,
missing measures and unavailable sections need review. JSON stores exact
decimal amounts as strings, estimates as decimal representations of floats
and unavailable results as null. PDF values may use grouped or rounded
display formats. Limits are three pages, 512 KiB PDF and 64 KiB JSON.

Source names, custom labels, category and filter values, raw records,
documents and questions are excluded. Column positions, filter types and
counts remain. To reproduce the selection, retain the original data and
filter choices privately. Review small groups and dates for inference risks.

### Regenerate the sample review

Run this from the project root with the installed interpreter. Use
`.\.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on Linux
in place of `python` if the environment is inactive.

```console
python -m insightpilot.reporting.sample
```

This writes `InsightPilot_Sample_Report_17.pdf` and the matching `.json`
under ignored `outputs/`. Use `--output-dir ../review-17` for a fresh
destination. Existing files are protected. Each run records a new UTC
snapshot with the [demo settings](docs/DEMO.md), including the final 17.77%
rule. The same JSON bytes reproduce the same PDF in the tested environment.
Run `python -m pytest -q tests/test_portfolio.py` to check the command,
regeneration, business figures, upload provenance and legacy compatibility.

The dashboard and command explicitly mark built-in data as
`source_kind: synthetic_sample` with **SYNTHETIC SAMPLE** on every page.
Uploaded copies retain `upload`. Unspecified and older snapshots receive no
sample label. Provenance follows how the data entered the app.

### Offline evaluation

After installation run `python -m insightpilot.evaluation` with the project
interpreter (`.\.venv\Scripts\python.exe` or `.venv/bin/python`).
The command prints JSON with expected and actual outcomes, group totals
and safe failure descriptions. A failed requirement produces exit code 1.
If saving output, use the ignored `outputs/` directory. The
[synthetic-v1 cases](src/insightpilot/evaluation/synthetic_v1.py) separate
answers, unsupported requests, abstentions, retrieval, routing, calculations,
session behavior, safeguards, isolation and mocked adapters. These selected
regressions measure only their stated requirements. They provide no general
AI accuracy estimate. Run in a separate process as the checks temporarily
block Python socket connections and DNS and install synthetic settings.

### Optional model access

The default **Offline rules** engine requires no model. For new sample
wording, opt in under **Ask Data → Engine & privacy → Ollama**. The app
tries rules first, even in Ollama mode. The flexible route accepts only the
built-in synthetic sample and installed `qwen2.5-coder:3b`. Uploads stay
offline. Cloud transport is disabled. The legacy Gemini preview remains
for compatibility with mocked adapter checks. No key is required.

1. Use a trusted daemon on `127.0.0.1:11434` with [cloud features off](https://docs.ollama.com/faq).
   Verify local-only operation independently. Only then set
   `$env:INSIGHTPILOT_LOCAL_ONLY = "1"` in PowerShell before launching
   (Linux uses `export INSIGHTPILOT_LOCAL_ONLY=1`). This attests to the host
   configuration. The app cannot control daemon telemetry or egress.
2. Try `Which geographical region performed best in terms of revenue?`,
   `Show January 2026 sales for the North region.` or
   `North aur South region ka revenue compare karo.`. Use **synthetic wording only**.
   The local checker accepts a restricted business vocabulary, sample labels,
   dates and bounded numbers. Unknown words, ambiguous measures, unsupported
   conditions and unsafe text can require rephrasing. A request for the
   “best” category needs a metric such as revenue.
3. Review the **Exact Ollama request body**. It contains normalized question
   wording, instructions, a closed schema and references to conditions.
   Keep private details out of prompts. No table rows, actual column names,
   files, credentials, notes or chat history are supplied. **Send once to local
   Ollama** authorizes one inference. Check the metric, fields, rank and scope.
   **Confirm and calculate** authorizes the local query. Cancel any wrong plan.
   The app computes explanations and charts from verified results.
4. Submitting a different question, navigating away before approval or
   changing the data, field mapping, interpretation, filters or provider
   cancels pending approvals. No automatic provider fallback occurs.

### Synthetic question benchmark

Run `python -m insightpilot.evaluation.ask_benchmark` for the legacy offline
cases and `python -m insightpilot.evaluation.flexible` for the 77-case rules
baseline. Use the [reviewed cases](src/insightpilot/evaluation/questions.py)
and [measurements](docs/PROGRESS.md#flexible-local-query-intelligence) to
interpret outcomes. Refusal counts include supported wording outside rules.
The flexible benchmark exits with status 1 for an incorrect accepted plan,
a failed request, a numerical mismatch or a missed required clarification.
It counts safe refusals and blocked invalid proposals separately.

For a separately authorized live run, use the confirmed loopback setup above.
Run each PowerShell step separately. Review every synthetic request and its
destination before supplying the manifest digest. Keep output in memory.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m insightpilot.evaluation.flexible --manifest
```

After approving the exact payloads, replace the first placeholder with the
printed SHA-256. Inference runs sequentially. Only rules answers execute
immediately. Review the proposed plans and the second digest.

```powershell
$result = & $python -m insightpilot.evaluation.flexible --approve-local-batch <manifest-sha256>
($result | ConvertFrom-Json).rows | Where-Object calls | ConvertTo-Json -Depth 12
($result | ConvertFrom-Json).sha256
```

After approving those calculations, use the second digest. This last step
revalidates matching proposals, runs local SQL and compares against pandas.
It makes no model requests.

```powershell
$result | & $python -m insightpilot.evaluation.flexible --confirm-calculations <proposal-sha256>
```

### Interpretation and limits

- Standard uploads accept trusted exports up to 8 MiB, 50,000 rows, 256 columns and 500,000
  cells. The 32 MiB expansion checks cannot guarantee a process memory ceiling.
  Split larger exports or use [large local CSV](#large-local-csv) for one CSV.
  The standard preview shows up to 25 rows and 12 columns.
- In **Interpret text columns**, preview and confirm plain decimals (up to 15
  significant digits) or ISO dates (`YYYY-MM-DD`). Leading-zero codes,
  ambiguous dates and literal `NA` fail conversion. Source cells stay intact.
  Reset interpretations to discard all conversions and dependent filters.
- Quality counts use the filtered source. Failed conversions are counted
  separately. Missing percentages use source cells overall and rows per column.
  Numeric statistics exclude booleans, mixed text, timestamps and infinities.
  NaN is missing. Empty denominators display a dash.
- Common ID names are excluded from measures by a heuristic. Verify the
  selected metric before summing. Charts use floating-point values. Groups
  support up to 50 categories of 120 characters each. Bars show the highest
  15 groups and missingness shows the 12 most affected columns. Trends allow
  up to 366 observed days or months. Charts omit incomplete selected fields.

## Load a local table

After installation, pass a local file of at most 8 MiB. The loader returns a
fresh pandas DataFrame. A failed read leaves earlier results untouched.

```python
from insightpilot.analytics import profile
from insightpilot.ingestion import IngestionError, load_table

try:
    result = load_table("orders.csv")
except IngestionError as error:
    print(error.code, str(error))
else:
    report = profile(result.data)
    print(result.format, result.shape, report.missing_cells, report.duplicate_rows)
```

CSV keeps nonempty fields as text, including identifiers and literal `NA`.
For Excel, use `sheet="Sales"` to choose a worksheet. Unmerge any range
touching row 1 of that sheet and give each column its own name. Merges on
other sheets do not block the selection. Parquet requires a flat,
self-contained file. See the [Phase 2 handbook](docs/learning/02_data_ingestion.md)
for a runnable synthetic example, error categories and format limits.

The [project vision](docs/PROJECT_VISION.md) describes the business problems
and long-term goals behind the dashboard.

## Architecture and technology

A Python modular monolith keeps the Streamlit interface and Plotly charts
separate from pandas ingestion and profiling in `src/insightpilot/`.
Ask Data uses a new in-memory DuckDB connection for each calculation.
The optional Python-only MySQL reader requires an externally supplied,
trusted Connector/Python connection factory, timeouts, TLS and SELECT-only
access to a fixed reporting view. It is disconnected from dashboard uploads.
See the [architecture diagram](docs/ARCHITECTURE.md)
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
