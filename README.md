# InsightPilot AI

**From Business Questions to Evidence-Backed Decisions.**

InsightPilot AI is a local dashboard and Python package for checking the
quality of a table and exploring patterns before making business decisions.

**Phases 0–4 are complete locally.** Load a CSV, XLSX or Parquet file, or
try the synthetic orders demo. No AI provider or database is connected.

The [initial commit](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119)
contains the project scaffold, package metadata for development version
`0.1.0` and design documents.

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

Development requirements include the runtime file and pin Ruff and pytest. See the
[Phase 1 handbook](docs/learning/01_environment_management.md) for how the
editable install works, logging options, troubleshooting and CI checks.

## Launch the dashboard

From the repository root after setup, run the following in PowerShell.
The root contains both the entry point and the local Streamlit settings.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open [localhost](http://127.0.0.1:8501). Stop with Ctrl+C and restart after
code changes. Usage telemetry and file watching are disabled.

1. Choose **Load sample data**. Overview shows 170 orders, 40 missing cells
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

### Interpretation and limits

- Use trusted local exports up to 8 MiB, 50,000 rows, 256 columns and 500,000
  cells. The 32 MiB expansion checks cannot guarantee a process memory ceiling.
  Split larger exports first. The preview shows up to 25 rows and 12 columns.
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

## Architecture and technology

A Python modular monolith keeps the Streamlit interface and Plotly charts
separate from pandas ingestion and profiling in `src/insightpilot/`.
MySQL, model services and forecasting remain future work.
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
