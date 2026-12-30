# Phase 2 handbook — Data ingestion and validation

Use `load_table` when a Python caller needs to inspect one local table. The
caller gets a pandas DataFrame only after structural validation succeeds.
A successful read says nothing about the business meaning or quality of
the values. No cleaning, profiling, remote access or database is involved.

## A synthetic example

Run this Python example in the installed project environment. It creates two
temporary files and checks the previous result after a failed import.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from insightpilot.ingestion import IngestionError, load_table

with TemporaryDirectory() as directory:
    good = Path(directory) / "example.csv"
    good.write_text(" ID ,units,note\n00042,0,NA\n00043,,\n", encoding="utf-8-sig")
    current = load_table(good)
    assert current.format == "csv"
    assert current.shape == (2, 3)
    assert current.columns == ("ID", "units", "note")
    assert current.data.iloc[0].tolist() == ["00042", "0", "NA"]
    assert pd.isna(current.data.loc[1, "units"])

    bad = Path(directory) / "invalid.csv"
    bad.write_text("id, ID \n1,2\n", encoding="utf-8")
    try:
        current = load_table(bad)
    except IngestionError as error:
        assert error.code == "header"
    assert current.shape == (2, 3)
```

Python evaluates the right side of the assignment before rebinding
`current`. When validation raises an exception the original binding survives.
There is no global table, input rewrite or in-place correction.

## Public API

Import from [`insightpilot.ingestion`](../../src/insightpilot/ingestion/__init__.py).
The public function accepts a string or a path-like object returning a string.

```python
load_table(path, *, delimiter=",", encoding="utf-8-sig", sheet=None)
```

| Member of `LoadResult` | Meaning |
| --- | --- |
| `format` | Lowercase `csv`, `xlsx` or `parquet` |
| `data` | Fresh pandas DataFrame owned by the caller |
| `shape` | Tuple of row count and column count |
| `columns` | Tuple of normalized names in source order |
| `dtypes` | Tuple of pandas dtype strings in the same order |

The result wrapper is frozen. The DataFrame remains mutable and the structural
properties reflect its current state. The result representation omits the
frame. Column names may themselves be sensitive. Inspect them locally and
avoid logging rows, headers, paths, exception internals or credentials.

```mermaid
flowchart TD
    Local["Local path"] --> Gate{"Regular file, format and size allowed?"}
    Gate -->|No| Fix["IngestionError with stable code"]
    Gate -->|Yes| Bytes["Read bounded snapshot"]
    Bytes --> Reader{"Select reader"}
    Reader --> CSV["CSV quoting and record widths"]
    Reader --> Excel["XLSX archive, XML and sheet"]
    Reader --> Arrow["Parquet footer and batches"]
    Reader -->|Unavailable| Install["ReaderUnavailableError"]
    CSV --> Validate{"Headers, shape and format checks pass?"}
    Excel --> Validate
    Arrow --> Validate
    Validate -->|No| Fix
    Validate -->|Yes| Success["Return fresh LoadResult"]
    Reader -->|Unexpected failure| Bug["RuntimeError"]
    Fix --> Keep["Retain previous result"]
    Install --> Keep
    Bug --> Keep
```

## Reading rules

All formats require at least one nonblank text header. Leading and trailing
whitespace is stripped from names. Unicode NFC normalization makes equivalent
spellings comparable. Case is preserved for display, but duplicate detection
uses case folding. For example, `ID` and ` id ` conflict. Rename the source
columns explicitly. There is no automatic suffixing. A valid header or schema
with no data rows returns a zero-row frame.

### CSV

- Save as UTF-8 with or without a BOM. Both `encoding="utf-8"` and the
  default `"utf-8-sig"` accept an initial BOM. Other encodings are rejected.
- Specify comma, semicolon, tab (`"\t"`) or pipe explicitly. Example:
  `load_table("example.csv", delimiter=";")`. There is no dialect guessing.
  A wrong delimiter can look like a valid one-column file. Check the shape.
- Python's strict CSV reader handles double-quoted fields, doubled quotes,
  embedded delimiters and quoted newlines. NUL characters are rejected.
  Each nonblank record must have exactly the header width. CSV syntax
  errors and fields exceeding the interpreter's field limit fail the read.
- All nonempty values use pandas string columns. This retains `00042`,
  literal `NA`, spaces, formula-like text and `0`. Both an empty field and
  a quoted empty string become `pd.NA`. A blank physical record after the
  header becomes one all-missing row. A final line terminator adds no row.
  Numeric parsing is left to the caller.

### Excel

- `load_table("example.xlsx")` selects the first worksheet in workbook order,
  including hidden sheets. Use `sheet="Sales"` for an exact, case-sensitive
  worksheet name. Chartsheets and numeric indexes are not selection options.
- Row one supplies names. Missing cells at the end of a data row are padded,
  gaps between stored rows remain missing and extra columns cause a width
  error. Unstored trailing worksheet space is outside the table.
- openpyxl reads stored cell types in read-only mode with external workbooks
  disabled. pandas infers nullable arrays from the values in each column.
  Text `NA` remains text. Store identifiers as text in Excel. Display formats
  such as a five-digit number mask cannot recover leading zeros from a number.
- Formula and error cells on the selected sheet require a values-only export.
  No formulas or macros are executed. Merged headers with gaps fail validation.
  Password-protected files and older `.xls` workbooks are unsupported.

### Parquet

PyArrow reads a single in-memory file. It checks the footer before decoding
and does not discover datasets or partitions. Export flat columns with no
external column chunks. Nested lists and structs require a flat export.
The loader checks repeated byte values before dictionary expansion and uses
Arrow-backed pandas dtypes to preserve nullable integers, booleans, decimals,
timestamps and binary values. Nulls remain nulls. Empty strings remain strings.

Pandas index metadata is ignored. Physical index columns are ordinary columns.
Use `index=False` when exporting a DataFrame if you do not want its index.
Checksums are verified where present. Custom extension types and unusual
codecs are outside the supported contract.

## Limits

| Resource | Phase 2 policy |
| --- | --- |
| Source | One nonempty local regular file, at most 8 MiB. Extensions are case-insensitive. |
| Dimensions | At most 50,000 data rows, 256 columns and 500,000 data cells. All three limits apply. |
| CSV | The interpreter's field size limit applies. Inspect it with `csv.field_size_limit()`. |
| XLSX | At most 512 ZIP entries and 32 MiB total declared uncompressed size. Stored or deflated entries only. XML and relationship parts reject DTDs. Selected data text is also limited to 32 MiB of UTF-8. |
| Parquet | At most 1,024 row groups, 32 MiB declared uncompressed column data and 32 MiB counted Arrow data. Reads use batches of up to 1,024 rows. Footer string, container and schema depth limits also apply. |

The path check rejects URLs, UNC paths, symbolic links and junctions. Windows
also checks drive type and rejects offline or redirected files. Use a stable
local directory. A path check cannot identify every network-backed mount,
cloud sync provider or concurrent filesystem change. The readers receive bytes
and do not fetch external resources.

File sizes and archive metadata are preflight checks. XML objects, shared
strings, codec buffers, pandas copies and native parser allocations can consume
more memory than the limits above. These checks cannot guarantee a hard memory
or CPU limit. Process unknown or hostile inputs only in separately isolated,
resource-limited environments. Split large legitimate exports before loading.

## Troubleshooting

Catch `IngestionError` and use its `code` for corrective action. Messages
exclude filenames and rejected values. A width error may include a line number.

| Code | Suggested correction |
| --- | --- |
| `path`, `missing` | Check local storage, permissions, path and file type. |
| `format`, `empty` | Export a nonempty CSV, XLSX or Parquet file. |
| `option`, `encoding` | Check format-specific arguments and export CSV as UTF-8. |
| `header`, `width` | Fix missing or colliding names and check separators, quoting and row lengths. |
| `sheet`, `cell` | Select an existing worksheet or replace formulas and Excel errors with values. |
| `schema`, `limit` | Export a flat table, fewer columns or smaller files. |
| `malformed` | Re-export the source and check the format, compression and syntax. |

`ReaderUnavailableError` is an import error. Check the interpreter, reinstall
the project and run `pip check`. All readers ship as runtime requirements.
An unexpected `RuntimeError` calls for investigation with a minimal synthetic
reproduction. Keep the original file private.

## Reader choices

Python's `csv` reader exposes headers and record widths before any pandas
header repair. openpyxl provides worksheet and cell access. defusedxml
protects the XML preflight. PyArrow exposes schema and chunk metadata and
avoids converting nullable columns through floating-point values. These four
direct runtime dependencies cover all three formats. DuckDB and SQL add no
needed capability to this single-file API. Installing all readers increases
the wheel download size but keeps regular installations usable for every format.

## Verify on Windows

Run from the repository root in PowerShell. Reuse the project interpreter.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-dev.txt -e .
& $python -m pip list --disable-pip-version-check
& $python -I -c "import insightpilot.ingestion as ing; print(ing.__file__)"
& $python -m pip check
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m pytest --tb=short
```

The [ingestion tests](../../tests/test_ingestion.py) generate synthetic
fixtures under `tmp_path`. They cover header collisions, structural and
compression limits, typed values, privacy, reader failures, source preservation
and independent results. The original package and configuration tests still run.

To repeat the regular installation check, use a disposable environment and
run the [smoke script](../../tests/smoke_install.py) with isolated imports.
The script verifies the installed path, absence of Ruff and pytest, column
order and actual values in each format.

```powershell
$root = Join-Path $env:TEMP ("insightpilot-regular-" + [guid]::NewGuid())
& $python -m venv $root
$clean = Join-Path $root "Scripts\python.exe"
& $clean -m pip install --disable-pip-version-check --only-binary=:all: .
& $clean -m pip check
& $clean -m pip list --disable-pip-version-check
$smoke = (Resolve-Path tests/smoke_install.py).Path
Push-Location $root
try { & $clean -I $smoke } finally { Pop-Location }
```

### Local verification record, 2026-12-30

- Windows Python 3.13.14, pip 26.1.2, package 0.1.0, isolated Flit Core 3.12.0.
  The sandbox initially blocked the Windows launcher. The authorized project
  interpreter ran the checks successfully. The existing environment was reused.
- Direct runtime pins resolved to pandas 3.1.2, openpyxl 3.1.5, defusedxml
  0.7.1 and PyArrow 27.0.0. The clean install also resolved NumPy 2.6.0,
  python-dateutil 4.0.0, tzdata 2026.6 and et_xmlfile 2.0.0.
- Ruff 0.17.8 passed lint and formatting. pytest 9.2.0 passed 75 cases,
  including 66 ingestion cases and the previous nine tests. No tests were
  skipped. Both dependency checks reported no broken requirements.
- Editable imports resolved under `src`. The clean regular install imported
  from `Lib/site-packages` outside the checkout and read all three formats
  with shape `(1, 2)` and the expected synthetic values. The verification
  harness used a temporary directory that was released after the check.
- These are local results. The existing CI runs pytest on Ubuntu. No hosted
  Phase 2 run was performed and the standalone wheel smoke script ran locally.

## Exercises for mentor review

1. Modify the synthetic CSV to use semicolons. Predict the shape before and
   after specifying the delimiter. Why can an incorrect choice still parse?
2. Compare an Excel numeric cell formatted as `00000` with a text cell
   containing `00042`. Which representation preserves the identifier?
3. Trace the prior-result test. Explain what would change if a reader modified
   a shared DataFrame before checking the final row.
4. Construct a small repeated-string Parquet file. Compare its file size to
   the decoded column size and explain why both checks matter.
