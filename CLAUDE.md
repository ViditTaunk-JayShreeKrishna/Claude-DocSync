# CLAUDE.md

Project: Automated Documentation Sync (Python CLI). Governing doc: PLAN.md.

## Rules
- Keep it simple. No frameworks beyond requests, markdown, pytest. No LLM calls at runtime.
- Missing data is always the literal string `Not Found`; never invent content.
- Never print or write secrets. All output passes through `redactor.redact()`.
- Use the agents in `.claude/agents/` for each SDLC step; each writes its own `.md` deliverable.
- Python: bare `python` is only the Windows Store stub. Use the project venv: `.venv\Scripts\python.exe -m pytest -q` (Python 3.12; created with `py -3.12 -m venv .venv`).
- Run tests with `.venv\Scripts\python.exe -m pytest -q` before every commit.
- Commit per step: `step N: <summary>`.
