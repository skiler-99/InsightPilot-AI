# Technology stack

## Selected direction

Phase 0 declares **no third-party Python dependencies**. The interpreter
version describes the developer's environment and does not set a minimum
supported Python version. Ruff has a configuration file only.

| Technology | Purpose | Adoption |
| --- | --- | --- |
| Python | Primary language for the `insightpilot` package | Phase 0 metadata, implementation in later phases |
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
| Ruff | Lint and format Python | 0 configuration, 1 tooling review |
| Pytest | Run automated checks | 1 |
| Python-dotenv | Load local environment settings when needed | 1 |
| GitHub Actions | Automate agreed checks on GitHub | 1 |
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
