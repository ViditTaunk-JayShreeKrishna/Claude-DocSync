# CLAUDE.md

Project: Automated Documentation Sync (Python CLI). Governing doc: PLAN.md.

## Rules
- Keep it simple. No frameworks beyond requests, markdown, pytest. No LLM calls at runtime.
- Missing data is always the literal string `Not Found`; never invent content.
- Never print or write secrets. All output passes through `redactor.redact()`.
- Use the agents in `.claude/agents/` for each SDLC step; each writes its own `.md` deliverable.
- Run tests with `pytest -q` before every commit.
- Commit per step: `step N: <summary>`.
