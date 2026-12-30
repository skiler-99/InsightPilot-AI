# Phase 1 handbook — Environment and dependency management

The goal is to answer three questions with evidence. Which Python runs the
command? Which copy of InsightPilot does it import? Can another developer
repeat the setup? This chapter follows the Windows installation verified on
2026-12-30. The package is version `0.1.0`.

The dependency diagram and test counts below describe the Phase 1 baseline.
Phase 2 added runtime dependencies and ingestion tests. See the
[ingestion handbook](02_data_ingestion.md) for the current verification.

## 1. Start with the interpreter

Open PowerShell at the repository root. Check that the base interpreter is
Python 3.13 before creating a new environment. Skip creation when the existing
environment is healthy.

```powershell
Get-Command python -All
python --version
if (-not (Test-Path .venv)) { python -m venv .venv }
$python = ".\.venv\Scripts\python.exe"
& $python -c "import sys; print(sys.executable); print(sys.prefix); print(sys.base_prefix)"
& $python -m pip --version
```

`venv` creates a directory with a Python launcher, configuration and a private
installation directory called `site-packages`. The interpreter still uses the
base installation's standard library. In this project, `pyvenv.cfg` sets
`include-system-site-packages = false`. A tool installed globally can therefore
be missing inside the project environment.

```mermaid
flowchart TD
    Base["Base Python 3.13 and standard library"]
    Base -->|venv| Dev["Project .venv"]
    Base -->|venv| Clean["Temporary environment"]
    Dev --> D["Project Lib/site-packages"]
    Clean --> C["Separate Lib/site-packages"]
    D -->|editable link| Source["Checkout src/insightpilot"]
    C -->|regular installation| Copy["Installed copy of insightpilot"]
```

| Observation | Interpretation |
| --- | --- |
| `sys.executable` ends in `.venv\Scripts\python.exe` | This process uses the project interpreter. |
| `sys.prefix` points to `.venv` | The environment owns the installation paths. |
| `sys.base_prefix` points to the base Python installation | This is the interpreter installation used to create the environment. |
| `sys.prefix != sys.base_prefix` | A virtual environment is active for this process. Check the path to identify which one. |
| `python -m pip --version` shows the project's `site-packages` | pip runs under the intended interpreter. |

Ignore `.venv/` in Git. Paths inside an environment can depend on its original
location. Rebuild it from the repository files on a new machine.

## 2. Understand activation and PATH

For a bare command such as `python`, PowerShell resolves the name using its
command lookup rules, including the directories on `PATH`. Activation with
`.\.venv\Scripts\Activate.ps1` puts the environment's Scripts directory near
the front of the shell's search path. Use `deactivate` to undo activation.
Other open terminals can still resolve a different interpreter.

```mermaid
flowchart TD
    Command{"How is Python invoked?"}
    Command -->|Explicit path| Env["Project Scripts/python.exe"]
    Command -->|Bare python| Resolve["PowerShell command lookup and PATH"]
    Resolve -->|Project first| Env
    Resolve -->|Other interpreter first| Other["Different package environment"]
    Env --> Check["Inspect sys.executable and pip --version"]
    Other --> Check
    Check --> Confirm{"Correct project path?"}
    Confirm -->|Yes| Install["Install with python -m pip"]
    Confirm -->|No| Fix["Select the project interpreter explicitly"]
```

PowerShell's `&` runs the executable stored in `$python`. The explicit path
also works if script activation is unavailable. In VS Code use **Python:
Select Interpreter** and select the same executable. Confirm it again in a
fresh terminal. A prompt label alone cannot verify where pip installs files.

## 3. Read the dependency files

Run these commands from the repository root, using the variable from section 1.

```powershell
& $python -m pip install -r requirements-dev.txt -e .
& $python -m pip check
& $python -m pip list
& $python -m pip show pytest
```

The `-r` flag tells pip to read a requirements file. Inside
[`requirements-dev.txt`](../../requirements-dev.txt), `-r requirements.txt`
includes the [runtime list](../../requirements.txt). Each directive and
package pin must occupy an active line. A line starting with `#` is a comment,
even if it contains a valid-looking pin.

```mermaid
flowchart LR
    Dev["requirements-dev.txt"] -->|includes| Runtime["requirements.txt"]
    Runtime --> Empty["No external runtime packages"]
    Dev --> Ruff["ruff 0.17.8"]
    Dev --> Pytest["pytest 9.2.0"]
    Pytest --> Plugin["pluggy and iniconfig"]
    Pytest --> Other["packaging and Pygments"]
    Pytest -->|Windows| Color["colorama"]
    Pip["pip install -e ."] --> Build["Isolated build with flit_core 3.12.0"]
    Build --> Package["insightpilot 0.1.0"]
```

- **Runtime dependencies** are required when using the installed package.
  The current configuration utility uses Python's standard library.
  Keep any future runtime list consistent with `[project].dependencies` so
  regular package installs receive the declared dependencies.
- **Direct development dependencies** are tools we deliberately select.
  `ruff==0.17.8` and `pytest==9.2.0` fix their versions for local work and CI.
- **Transitive dependencies** are selected to satisfy another package.
  pytest brought in pluggy 1.7.0, iniconfig 2.3.1, packaging 26.4,
  Pygments 2.21.1 and colorama 0.4.6 on Windows in this verification.
- **Build dependencies** let pip construct an installable package. The exact
  Flit Core pin lives in `[build-system]`. pip can use the backend in a
  temporary build environment without leaving it in the application environment.

Direct pins make tool versions predictable. They do not lock every transitive
version, platform wheel or Python patch. `pip check` checks declared dependency
compatibility. Run the tests to check the behavior those packages support.

## 4. Follow an import from the terminal to the source

[`pyproject.toml`](../../pyproject.toml) describes a distribution named
`insightpilot`. Its importable Python package lives under `src/`. A distribution
is what pip installs. A package is what the Python importer loads. Both have
the same name in this project.

```mermaid
flowchart TD
    Process["python -I"] --> Search["Interpreter import search path"]
    Search --> Mode{"Installation type"}
    Mode -->|Editable| Pth["site-packages/insightpilot.pth"]
    Pth --> Source["src/insightpilot/__init__.py"]
    Mode -->|Regular| Wheel["site-packages/insightpilot/__init__.py"]
    Source --> Version["Module __version__"]
    Wheel --> Version
    Metadata["Installed distribution metadata"] --> Compare{"Versions agree?"}
    Version --> Compare
```

`-e .` requests an editable install of the current checkout. Flit Core exposes
the source directory through a path file in this environment. In a new Python
process, changes to package code are visible directly. A regular
`python -m pip install .` places the packaged files in `site-packages`.

Flit reads the version from [`__init__.py`](../../src/insightpilot/__init__.py)
because `version` is dynamic in the project metadata. Reinstall after changing
metadata, including the version, so the installed record stays in sync.

```powershell
& $python -I -c "import insightpilot; print(insightpilot.__file__); print(insightpilot.__version__)"
& $python -I -c "from importlib.metadata import version; print(version('insightpilot'))"
```

`-I` runs Python in isolated mode. This probe ignores `PYTHONPATH` and avoids
relying on the current working directory. Both version queries returned
`0.1.0`. The editable path ended in `src\insightpilot\__init__.py`.

## 5. Configure logging without disclosing settings

[`configure_logging()`](../../src/insightpilot/config.py) reads only the
`INSIGHTPILOT_LOG_LEVEL` process variable when called. It trims whitespace,
normalizes case and accepts DEBUG, INFO, WARNING, ERROR or CRITICAL. Missing
or blank input selects INFO. Importing the package alone changes no log level.

An invalid value raises `ValueError` without printing the value or changing
the previous level. The host controls output handlers. This utility neither
loads a local `.env` file nor filters arbitrary application messages. Keep
credentials, raw rows and environment dumps out of logs at every level.

## 6. Run the same checks locally and in CI

```powershell
& $python -m ruff check .
& $python -m ruff format --check .
& $python -m pytest
```

Ruff's lint rules cover common Python errors, unused imports, import order,
likely bugs and syntax modernization. Its formatter checks layout with an
88-character target, double quotes and spaces. Both commands above are
read-only checks. Review any suggested changes before applying them.

pytest discovers tests under `tests/` using importlib mode. Strict configuration
and marker checks help catch misspellings. The suite exercises two contracts.

| Test file | Failure it can reveal |
| --- | --- |
| [test_package.py](../../tests/test_package.py) | Stale metadata or a package that imports only when run from the checkout. A subprocess starts in a temporary directory with `-I`. |
| [test_config.py](../../tests/test_config.py) | Incorrect defaults or level parsing, unintended logger changes, duplicate handlers, or a rejected input that appears in logs or errors. |

The configuration tests use `monkeypatch` for temporary environment changes,
`caplog` for captured records and a fixture to restore the logger level.
Parameterization checks several inputs without duplicating the test body.

```mermaid
flowchart TD
    Trigger["Push to main or pull request targeting main"] --> Runner["Ubuntu runner with Python 3.13"]
    Runner --> Install["Install development requirements and editable package"]
    Install --> Verify["pip check and isolated import"]
    Verify --> Lint["Ruff lint"]
    Lint --> Format["Ruff format check"]
    Format --> Tests["pytest"]
    Tests --> Result["Report the job result on GitHub"]
    Local["Windows PowerShell"] --> Same["Repeat the same checks locally"]
    Same --> Review["Compare local output with the hosted job"]
    Result --> Review
```

The [workflow](../../.github/workflows/ci.yml) grants read-only repository
contents permission and disables credential persistence during checkout.
It uses pinned revisions of [checkout](https://github.com/actions/checkout)
and [setup-python](https://github.com/actions/setup-python). A failed step
stops subsequent normal checks. Review action revisions when updating tooling.

## 7. Reproduce the milestone

To repeat the clean check, choose a fresh directory outside the checkout
for the environment. Run from the repository root with Python 3.13.

```powershell
$clean = Join-Path $env:TEMP ("insightpilot-" + [guid]::NewGuid())
python -m venv $clean
$check = Join-Path $clean "Scripts\python.exe"
& $check -m pip install -r requirements-dev.txt -e .
& $check -m pip check
& $check -I -c "import insightpilot; print(insightpilot.__file__, insightpilot.__version__)"
& $check -m ruff check .
& $check -m ruff format --check .
& $check -m pytest
```

The verification used separate temporary environments with no previous
InsightPilot installation. pip could reuse cached downloads. Both temporary
environments were released after the checks.

| Environment | Observed result on 2026-12-30 |
| --- | --- |
| Existing Windows `.venv` | Python 3.13.14, pip 26.1.2, editable import, dependency check and both Ruff checks passed, 9 tests passed. |
| Fresh Windows development environment | Same Python and pip versions and direct pins. Editable import and all checks passed, including 9 tests. |
| Separate Windows regular install | `pip install .` built a wheel. Only pip and InsightPilot were installed. Dependency check, package import and logging configuration succeeded. |
| GitHub-hosted Ubuntu | Workflow reviewed locally. No hosted result was available for this milestone. |

If a command fails, start with the first failure. For a missing module,
compare `sys.executable` with `pip --version` and reinstall using the selected
interpreter. For a version mismatch, inspect the installed distribution and
repeat the editable install. For a CI-only failure, compare the operating
systems, interpreter versions and resolved dependencies before changing pins.

## Questions for mentor review

1. Why could the existing environment pass tests even when every line of a
   requirements file is commented out? Which clean check would catch this?
2. Predict the two import paths before comparing editable and regular installs.
   Why can a source edit appear immediately while version metadata stays stale?
3. Which test protects against an invalid log level exposing its contents?
   What information is still the responsibility of the caller?
4. Which additional controls would you need to reproduce exact transitive
   versions across machines? When would those controls be worth maintaining?

For further reading, see the [Python venv guide](https://docs.python.org/3.13/library/venv.html),
[pip local installs](https://pip.pypa.io/en/stable/topics/local-project-installs/)
and [Flit project metadata](https://flit.pypa.io/en/stable/pyproject_toml.html).
