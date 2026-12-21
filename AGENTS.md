# InsightPilot AI development instructions

## Scope and ownership

InsightPilot AI is a learning-oriented, mentor-led portfolio project.
The current authorization covers **Phase 0 — Project Foundation only**.
A roadmap entry does not authorize implementation. Follow the developer's
latest explicit instructions and update the phase record when scope changes.

- Inspect the workspace, applicable instructions and Git status before edits.
  Preserve user-created files and unrelated changes.
- Preserve `.github/modernize/.runtime/` and its contents. Never run or modify
  its scripts. Keep the rest of `.github/` available for future workflows.
- During Phase 0, limit work to scaffolding, metadata, configuration,
  documentation and validation. Do not create future subpackages, application
  features, dummy logic, AI integrations, models or database connections.
- Do not create environments, install dependencies, select a license, initialize
  or change remotes, commit or push during Phase 0.

## Mentor-led workflow

1. Check [progress](docs/PROGRESS.md) and [handoff](docs/PROJECT_HANDOFF.md).
   Identify the developer's requested task and authorized phase.
2. Leave core business logic and important technical exercises to the
   developer and mentor. Support scaffolding, configuration, documentation,
   reviews, test design, debugging and requested refactoring or Git work.
3. When reviewing code, explain the observed behavior, cause and trade-offs.
   Give the developer room to apply the concept.
4. Validate only what can actually be checked. Report changed files, checks,
   limitations and pending work. Stop at the authorized boundary.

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
