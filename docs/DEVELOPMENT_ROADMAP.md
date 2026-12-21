# Development roadmap

Phase 0 is the only authorized phase. The criteria below are proposed review
checks for the mentor-led workflow. Future phases require explicit authorization.
Their scope can be refined with the developer before implementation.

| Phase | Objective | Expected deliverables | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| 0 · Project Foundation | Establish a maintainable repository. | Directory scaffold, package metadata, ignore rules and project documentation. | Required paths exist, metadata parses, private paths are ignored and existing work is preserved. | Current |
| 1 · Environment and Dependency Management | Make local setup reproducible. | Windows setup guide, isolated environment and reviewed dependencies. | A clean setup follows the guide and passes the agreed import and tooling checks. | Planned |
| 2 · Data Ingestion and Validation | Accept supported business data safely. | File reader, validation rules and example test cases. | Valid inputs load and invalid inputs return actionable errors without corrupting prior data. | Planned |
| 3 · Automated Data Profiling | Describe data quality and distributions. | Column summaries, missing-value counts and duplicate checks. | Results match hand-calculated expectations on a small reviewed dataset. | Planned |
| 4 · Interactive Analytics Dashboard | Explore metrics and segments. | Streamlit views, filters and charts. | Totals agree with source calculations after filtering and empty selections are handled. | Planned |
| 5 · LLM Integration | Introduce configurable model access. | Provider interface, configuration and error handling. | A controlled prompt returns a validated response and provider failures expose no secrets. | Planned |
| 6 · Business Semantic Layer | Make metric definitions consistent. | Metric catalog, dimensions and aggregation rules. | Equivalent questions resolve to the same definition and ambiguous terms are flagged. | Planned |
| 7 · Natural Language to SQL | Translate questions into restricted analytical reads. | SQL generation, validation and read-only MySQL access. | Approved queries match reference results and disallowed statements are rejected before execution. | Planned |
| 8 · RAG Pipeline | Ground answers in approved documents. | Indexing, retrieval and source citations. | Reference questions retrieve relevant passages and unsupported answers are flagged. | Planned |
| 9 · AI Orchestration and Memory | Coordinate tools and session context. | Workflow definitions, tool permissions and session state. | Follow-up questions retain relevant context and separate sessions remain isolated. | Planned |
| 10 · Autonomous Business Investigation | Investigate a metric change within defined limits. | Investigation steps, evidence trail and stop conditions. | A reviewed case produces reproducible comparisons and stops at the configured limit. | Planned |
| 11 · Machine Learning and Forecasting | Evaluate predictive value. | Baselines, candidate models and evaluation report. | Forecasts are scored on held-out periods against a baseline without future data leakage. | Planned |
| 12 · What-If Scenario Simulation | Compare alternative assumptions. | Scenario inputs, calculations and comparison view. | Unchanged inputs reproduce the baseline and changed inputs match a worked example. | Planned |
| 13 · Proactive Business Monitoring | Detect meaningful metric changes. | Monitoring rules, alert records and duplicate handling. | Controlled cases trigger expected alerts and repeated checks respect duplicate rules. | Planned |
| 14 · Automated Reporting | Produce shareable analytical summaries. | Report templates and export workflow. | Exported figures reconcile with source results and preserve filters, dates and caveats. | Planned |
| 15 · AI Evaluation and Security Testing | Assess reliability and safeguards. | Evaluation cases, security checks and findings log. | Results are reproducible, access restrictions are tested and unresolved risks are documented. | Planned |
| 16 · UI Refinement and Deployment | Prepare the application for its target environment. | Refined interface, deployment guide and smoke checks. | Key journeys pass in the target environment using documented configuration. | Planned |
| 17 · Portfolio and Final Documentation | Present verified outcomes and lessons. | Demonstration, case study, final documentation and limitations. | A reviewer can reproduce the demonstration and trace claims to evidence. | Planned |

Use [progress](PROGRESS.md) for current tasks and [decisions](DECISIONS.md)
for accepted architectural choices.
