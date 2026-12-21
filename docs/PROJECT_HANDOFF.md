# Project handoff

**Last updated** — 2026-12-22

Phase 0 passed mentor-led review and is complete. Phase 1 — Environment and
Dependency Management is ready to begin. Implementation is pending.

## Context

InsightPilot AI is a mentor-led professional portfolio project for a BCA
Artificial Intelligence and Data Analytics student. The developer will
implement and explain the core logic. The long-term goal is to help analysts
and stakeholders answer business questions with traceable evidence.

## Repository snapshot

The [GitHub repository](https://github.com/Skiler-99/InsightPilot-AI) contains
all 25 foundation files on `main`. The developer independently verified the
published repository after the initial commit
[`bd777e3b8a24502280aee2fb1af4676ac799c119`](https://github.com/Skiler-99/InsightPilot-AI/commit/bd777e3b8a24502280aee2fb1af4676ac799c119).

Preserve the ignored local directory `.github/modernize/.runtime/` and never
run or modify its scripts.

The Phase 0 scaffold includes the README, contributor instructions, design
documents, logs, Git exclusions and placeholders for assets, data, notebooks,
Streamlit pages and tests. The only Python file is
`src/insightpilot/__init__.py` with development version `0.1.0`.
`pyproject.toml` configures Ruff. `requirements.txt` contains comments only.
`.env.example` has empty values. There is no application entry point,
environment setup, active integration, test suite or chosen license.

## Engineering decisions

Use a Python modular monolith with a Streamlit interface. Keep business logic
independent of the UI and isolate future AI services and read-only MySQL
access. See [accepted decisions](DECISIONS.md), [architecture](ARCHITECTURE.md)
and [technology candidates](TECH_STACK.md).

## Developer-reported environment

| Area | Reported setup |
| --- | --- |
| Platform | Windows, PowerShell, Visual Studio Code |
| Tools | Python 3.13.14, pip 26.2.1, Git 2.56.1.windows.2 |
| Database tools | MySQL 8.0 and MySQL Workbench 8.0 CE |
| Hardware | AMD Ryzen 7 7435HS, 24 GB DDR5 RAM, NVIDIA RTX 3050A with 4 GB VRAM |

Check the active environment before relying on these details. A sandbox or a
different checkout may expose different tools.

## Continuing in another conversation

1. Read [AGENTS.md](../AGENTS.md), [progress](PROGRESS.md) and the
   [roadmap](DEVELOPMENT_ROADMAP.md). Check current developer instructions.
2. Confirm the repository root and inspect Git status and existing work.
   Treat this snapshot as historical if the working tree has changed.
3. Follow the developer's next mentor-led Phase 1 task. Wait for explicit
   instructions before setting up an environment or installing dependencies.
4. Let the developer implement core concepts with the mentor. Assist with
   requested engineering tasks, report actual checks and update the relevant
   records when work changes.
