# Development roadmap

The portfolio covers all 18 phases. Windows checks and the independent
[Linux review](PROGRESS.md#independent-linux-review) cover the synthetic
workflows through Phase 17. The [Ask Data upgrade](PROGRESS.md#ask-data-upgrade)
adds Windows checks with local Qwen. Live Gemini, MySQL and real-world validation remain pending.
See the [review checklist](PROJECT_HANDOFF.md#release-review) for hosted CI.

| Phase | Objective | Expected deliverables | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| 0 · Project Foundation | Establish a maintainable repository. | Directory scaffold, package metadata, ignore rules and project documentation. | Required paths exist, metadata parses, private paths are ignored and existing work is preserved. | Completed |
| 1 · Environment and Dependency Management | Make local setup reproducible. | Windows setup guide, isolated environment and reviewed dependencies. | A clean setup follows the guide and passes the agreed import and tooling checks. | Completed |
| 2 · Data Ingestion and Validation | Accept supported business data safely. | File reader, validation rules and example test cases. | Valid inputs load and invalid inputs return actionable errors without corrupting prior data. | Completed |
| 3 · Automated Data Profiling | Describe data quality and distributions. | Column summaries, missing-value counts and duplicate checks. | Results match hand-calculated expectations on a small reviewed dataset. | Completed |
| 4 · Interactive Analytics Dashboard | Explore metrics and segments. | Streamlit views, filters and charts. | Totals agree with source calculations after filtering and empty selections are handled. | Completed |
| 5 · LLM Integration | Introduce configurable model access. | Provider interface, configuration and error handling. | A controlled prompt returns a validated response and provider failures expose no secrets. | Mocked checks passed, local Qwen sample verified, live Gemini pending |
| 6 · Business Semantic Layer | Make metric definitions consistent. | Metric catalog, dimensions and aggregation rules. | Equivalent questions resolve to the same definition and ambiguous terms are flagged. | Completed locally |
| 7 · Natural Language to SQL | Translate questions into restricted analytical reads. | SQL generation, validation and read-only MySQL access. | Approved queries match reference results and disallowed statements are rejected before execution. | DuckDB verified, live MySQL pending |
| 8 · RAG Pipeline | Ground answers in approved documents. | Offline extractive retrieval and citations. | Relevant passages support answers and weak or conflicting evidence prompts abstention. | Completed locally |
| 9 · AI Orchestration and Memory | Coordinate approved operations and session context. | Typed routes, permissions and session history. | Follow-ups retain relevant context and separate sessions remain isolated. | Completed locally |
| 10 · Autonomous Business Investigation | Compare revenue within defined limits on explicit request. | Two-period comparisons, contribution tables, trace and stop conditions. | Signed changes reconcile by dimension and the workflow respects its limits. | Completed locally |
| 11 · Machine Learning and Forecasting | Evaluate predictive value. | Weekly baseline, ridge forecast and backtest scores. | Forecasts are scored on held-out periods against a baseline without future data leakage. | Completed locally |
| 12 · What-If Scenario Simulation | Compare alternative assumptions. | Scenario inputs, calculations and comparison view. | Unchanged inputs reproduce the baseline and changed inputs match a worked example. | Completed locally |
| 13 · Proactive Business Monitoring | Detect meaningful metric changes. | Session rules, alert records and duplicate handling. | Controlled cases trigger expected alerts and repeated checks respect duplicate rules. | Completed locally |
| 14 · Automated Reporting | Produce shareable analytical summaries. | Reviewed PDF and JSON snapshot. | Aggregate figures reconcile and disclose scope, redactions, dates and caveats. | Completed locally |
| 15 · AI Evaluation and Security Testing | Assess reliability and safeguards. | Versioned cases, offline checks and findings log. | Results are reproducible, access restrictions are tested and unresolved risks are documented. | Completed locally |
| 16 · UI Refinement and Deployment | Prepare a local single-user installation. | Responsive interface, local launcher and smoke checks. | Key journeys pass in the target environment using documented configuration. | Windows demo verified, Linux install and health confirmed |
| 17 · Portfolio and Final Documentation | Present reproducible results. | Demo, synthetic case study, labeled exports, architecture and review archive. | A reviewer can reproduce the demonstration and trace claims to evidence. | Independent review completed |

Use [progress](PROGRESS.md) for current tasks and [decisions](DECISIONS.md)
for accepted architectural choices.
