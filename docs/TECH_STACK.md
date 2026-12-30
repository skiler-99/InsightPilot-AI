# Technology stack

## Selected direction

The installed package has **no third-party runtime dependencies**. Build
and development tools have separate roles. See the
[environment handbook](learning/01_environment_management.md) for the setup
commands, observed transitive versions and limits of the pins.

| Technology | Purpose | Adoption |
| --- | --- | --- |
| Python | Language and standard library, including `os` and `logging` | Phase 1 minimum 3.13, tested on 3.13.14 |
| venv and pip | Isolate packages and install local builds | Phase 1, pip 26.1.2 observed in both Windows development environments |
| Flit Core | Build wheels and editable installs from `src/insightpilot` | Phase 1 build dependency, pinned to 3.12.0 |
| Ruff | Lint and check formatting | Phase 1 development dependency, pinned to 0.17.8 |
| pytest | Test package imports, distribution metadata and log configuration | Phase 1 development dependency, pinned to 9.2.0 |
| GitHub Actions | Run checks on pushes and pull requests targeting `main` | Phase 1 workflow configured, hosted run pending |
| Git | Local version control | Existing in Phase 0 |
| Windows PowerShell and VS Code | Primary local shell and editor | Developer environment |
| Streamlit | Selected frontend for dashboards and interactive pages | Planned for Phase 4 |
| MySQL | Selected relational database for analytical reads | Planned for Phase 7 |

## Candidates for evaluation

The phase indicates the first likely evaluation point. Installation, versions
and provider selection remain open. Prefer free, open-source tools that run
locally when practical.

| Technology | Intended purpose | Phase |
| --- | --- | --- |
| Python-dotenv | Load local files if a future use case needs them | Deferred, process variables suffice in Phase 1 |
| Pandas | Read and transform tabular data | 2 |
| Pydantic | Validate structured inputs and settings | 2 |
| NumPy | Support numerical calculations | 3 |
| SciPy | Support statistical analysis | 3 |
| Plotly | Render interactive charts | 4 |
| Configurable LLM providers | Supply text generation through a common interface | 5 |
| Ollama | Evaluate local model inference within hardware limits | 5 |
| LangChain | Evaluate model and tool integration helpers | 5 |
| SQLAlchemy | Manage database connections and query execution | 7 |
| SQLGlot | Parse SQL for structural checks before execution | 7 |
| Sentence Transformers | Embed documents and questions for retrieval | 8 |
| ChromaDB | Store and query a local vector index | 8 |
| LangGraph | Coordinate stateful tool workflows | 9 |
| Scikit-learn | Build baselines and evaluate predictive models | 11 |
| Forecasting libraries | Model time series after reviewing data and baselines | 11 |
| Docker | Package a reproducible deployment environment | 16 |
| FastAPI | Expose an API only if a separate client or integration warrants it | 16, conditional |

Revisit the timing during phase planning. Record adopted choices and their
trade-offs in [decisions](DECISIONS.md) and keep dependency declarations in
sync with actual usage.
