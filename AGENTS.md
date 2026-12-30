# InsightPilot AI development instructions

## Scope and ownership

InsightPilot AI is a learning-oriented portfolio project. The developer
approves milestones and Codex may implement the engineering tasks within each
approved milestone. Follow the developer's latest explicit instructions.
The [progress record](docs/PROGRESS.md) tracks phase status. A roadmap entry
alone does not authorize implementation.

- Inspect the workspace, applicable instructions and Git status before edits.
  Preserve user-created files and unrelated changes.
- Preserve `.github/modernize/.runtime/` and its contents. Never run or modify
  its scripts. Keep the rest of `.github/` available for future workflows.
- Preserve the developer's environment. Limit dependencies and implementation
  to the current milestone. Leave future features to their agreed phases.
- Obtain the developer's authorization before selecting a license, configuring
  remotes, committing or pushing changes.

## Codex-assisted development and technical education

1. Check [progress](docs/PROGRESS.md) and [handoff](docs/PROJECT_HANDOFF.md).
   Identify the developer's requested task and authorized phase.
2. Implement the approved changes, test the behavior and update affected
   records. Explain significant design choices, limitations and trade-offs.
3. Ground technical handbooks in the actual code and verified results. The
   developer uses a separate mentor conversation for code reviews, explanations
   and practical exercises. Record learning only from the developer's account.
4. Report changed files, checks, limitations and pending work. Distinguish
   local results from hosted CI runs and stop at the milestone boundary.

## Engineering conventions

- Follow PEP 8. Use descriptive names, readable functions and type hints where
  appropriate. Keep dependencies minimal and avoid premature abstractions.
- Use the `src/insightpilot/` package layout. Keep Streamlit pages separate
  from business logic, database access and AI services. Introduce modules
  progressively using the [architecture plan](docs/ARCHITECTURE.md).
- Prefer free, open-source and locally runnable tools when practical.
  Document Windows PowerShell steps and verify the active environment.
- Keep secrets out of source control. Use empty placeholders in
  `.env.example`. Keep private datasets, uploads, reports, logs, model
  artifacts and local indexes out of Git. Review sample data before sharing.
- Require restricted read-only access for future analytical database workloads.
  Validate generated SQL. Never run AI-generated code without appropriate
  validation and isolation.

## Project records

Keep the [README](README.md), [changelog](CHANGELOG.md), progress and handoff
consistent with actual work. Record accepted choices with date, context,
decision and consequences in [decisions](docs/DECISIONS.md). Distinguish
proposed tools from dependencies. Never invent features, test results,
completed phases or [learning achievements](docs/LEARNING_LOG.md).
