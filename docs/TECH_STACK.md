# Technology stack

## Selected direction

The runtime pins in `requirements.txt` mirror the package metadata. See the
[ingestion handbook](learning/02_data_ingestion.md) for the reader choices
and [environment handbook](learning/01_environment_management.md) for setup.

| Technology | Purpose | Adoption |
| --- | --- | --- |
| Python | Language and standard library, including `os` and `logging` | Phase 1 minimum 3.13, verified on Windows 3.13.14 and Linux 3.13.5 |
| pandas | DataFrame output, nullable text and Arrow-backed columns | Phase 2 runtime, 3.1.2 |
| Python `csv` | Strict standard uploads and opt-in streaming records | Phase 2 and Sprint 18, standard library |
| Python `hashlib`, `decimal` and `fractions` | Verify the selected file across scans and preserve exact sums and ratios | Sprint 18, standard library. No new runtime or build pins |
| openpyxl | Read-only Excel worksheets with cell types | Phase 2 runtime, 3.1.5 |
| defusedxml | Reject DTDs and XML entities in workbook parts | Phase 2 runtime, 0.7.1 |
| PyArrow | Inspect Parquet metadata and read bounded batches | Phase 2 runtime, 27.0.0 |
| NumPy | Standardization, ridge linear solve and forecast errors | Phase 11 runtime, 2.6.0 promoted from the pandas dependency tree |
| venv and pip | Isolate packages and install local builds | Phase 1, pip 26.1.2 observed in both Windows development environments |
| Flit Core | Build wheels and editable installs from `src/insightpilot` | Phase 1 build dependency, pinned to 3.12.0 |
| Ruff | Lint and check formatting | Phase 1 development dependency, pinned to 0.17.8 |
| pytest | Test package imports, distribution metadata and log configuration | Phase 1 development dependency, pinned to 9.2.0 |
| GitHub Actions | Run checks on pushes and pull requests targeting `main` | Phase 1 workflow, [hosted results by commit](https://github.com/Skiler-99/InsightPilot-AI/actions/workflows/ci.yml) |
| Git | Local version control | Existing in Phase 0 |
| Windows PowerShell and VS Code | Primary local shell and editor | Developer environment |
| Python `decimal` | Numeric profiles and linear quartile interpolation | Phase 3, standard library |
| Streamlit | Local dashboard, session state and AppTest | Phase 4 runtime, 1.59.1 |
| Starlette | Streamlit server compatibility for media responses | Phase 4 transitive pin, 1.7.0 |
| Plotly | Interactive grouped bars, histograms, trends and missingness | Phase 4 runtime, 7.3.0 |
| Python `http.client`, JSON, dataclasses and enums | Loopback requests, closed analytical proposals and locally bound conditions | Standard library. [Local Qwen checks](PROGRESS.md#flexible-local-query-intelligence). Gemini transport disabled. |
| Ollama with `qwen2.5-coder:3b` | Optional sample interpretation after rules miss | Existing host installation only. No auto-download, model SDK or new Python dependency. |
| Python enums, dataclasses and fractions | Typed metric contracts and exact means | Phases 6–7, standard library |
| DuckDB | Local scoped aggregation with bound limits | Phase 7 runtime, 2.0.1 |
| MySQL | Optional read-only reporting view through a caller-supplied Connector/Python factory | Phase 7 adapter mocked, live verification pending |
| Python standard library | BM25 scoring, SHA-256 source IDs, typed routes, deadline checks and exact change ratios | Phases 8–10, reusing DuckDB for revenue |
| Python decimal, fractions and dataclasses | Exact price and volume multipliers, inclusive rule checks and bounded records | Phases 12–13, standard library |
| ReportLab | Generate bounded vector PDF pages in memory without a browser or remote resources | Phase 14 runtime, 4.5.1 |
| pypdf | Parse generated pages, metadata and text in tests | Phase 14 development only, 7.4.2 |
| Standard library and existing NumPy / AppTest | Versioned offline evaluation and local launcher | Phases 15–16, no additional runtime packages |
| Python argparse, pathlib and existing reporting tools | Recreate the synthetic PDF and JSON pair, check provenance and rendering | Phase 17, no new dependencies |

## Candidates for evaluation

The phase indicates the first likely evaluation point. Installation, versions
and provider selection remain open. Prefer free, open-source tools that run
locally when practical.

| Technology | Intended purpose | Phase |
| --- | --- | --- |
| Python-dotenv | Load local files if a future use case needs them | Deferred, process variables suffice in Phase 1 |
| Pydantic | Validate structured inputs if justified by later requirements | Deferred |
| SciPy | Advanced statistical analysis | Deferred until needed |
| LangChain | Additional model or tool integration helpers | Deferred |
| SQLAlchemy | Additional database connection management | Deferred |
| SQLGlot | Parse SQL if a future use case goes beyond fixed templates | Deferred |
| Sentence Transformers | Embed documents and questions for retrieval | Deferred |
| ChromaDB | Store and query a local vector index | Deferred |
| LangGraph | Coordinate stateful tool workflows | Deferred |
| Scikit-learn | Evaluate additional estimators if needed | Deferred |
| Forecasting libraries | Broader model families for longer histories | Deferred |
| Docker | Package a reproducible deployment environment | Deferred, local launcher used in Phase 16 |
| FastAPI | Expose an API only if a separate client or integration warrants it | Deferred |

Revisit the timing during phase planning. Record adopted choices and their
trade-offs in [decisions](DECISIONS.md) and keep dependency declarations in
sync with actual usage.
