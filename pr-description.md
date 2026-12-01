# KAN-31: Claude DocSync

Process: built agent-driven by 9 agents (`.claude/agents/`) coordinated by the `/sdlc` orchestrator, with `sync-agent` following the `sync-docs` skill to sync every step to GitHub, Confluence (space CLAUDEDS) and JIRA.

## Summary
Claude DocSync is a Python CLI (`python run.py <owner/repo> [--publish] [--out DIR]`) that reads a GitHub repository and writes a deterministic 8-section Markdown document, using the literal `Not Found` for missing data and redacting secrets from all output. With `--publish` it creates or updates a Confluence page. It implements JIRA story [KAN-31](https://demo-capstone-github-copilot.atlassian.net/browse/KAN-31) with no LLM calls at runtime.

## Changes Made
Docs per SDLC step (repo root unless noted):
- `requirements.md`, `docs/user-story.md`: Step 1, requirements (FR/NFR, scenarios S1-S9) and a copy of KAN-31.
- `architecture.md`, `docs/architecture-flow.png`: Step 2, architecture and flow diagram image (hardened in Step 3).
- `design-review.md`: Step 3, design review (9 accepted, 1 rejected).
- `impl-plan.md`: Step 4, 10-task plan; its Results table records the Step 5-7 outcome.
- `reviewer-checklist.md`: Step 6, peer code review (4 fixes) and the reviewer tick-list.
- `validation-report.md`, `documentation-report.md`: Step 7, test and live-run evidence, and a fact check of generated docs against GitHub.
- `pr-description.md`, `CHANGELOG.md`, `release-report.md`: Step 8, PR documents.
- `README.md`: install, usage, variables, limitations, example output (psf/requests).
- `PLAN.md`: governing plan and step tracker. `docs/agents.md`: agents overview. `docs/prompt-log.md`: log of session prompts.

Agents, orchestrator and skill under `.claude/`:
- `.claude/agents/` (9 agents: requirements-analyst, architect, design-reviewer, planner, implementer, code-reviewer, verifier, pr-author, sync-agent): one agent per SDLC step, each writes its own deliverable.
- `.claude/commands/sdlc.md`: `/sdlc` orchestrator that coordinates the steps and waits for human approval.
- `.claude/skills/sync-docs/SKILL.md`: repeatable git, Confluence and JIRA sync procedure used by `sync-agent`.

`docsync/` source:
- `cli.py`: argument handling, pipeline order (validate, fetch, render, redact, write, publish), redacted error lines, exit codes.
- `errors.py`, `models.py`, `validation.py`: error types, shared data and `text_or_not_found`, `owner/repo` validation.
- `services/github_client.py`: GitHub REST client (max 11 calls, timeouts, rate-limit handling).
- `services/doc_generator.py`: deterministic Markdown generation.
- `services/redactor.py`: secret redaction applied to all output.
- `services/confluence_client.py`: Markdown to Confluence storage format, create or update with version + 1, redirects refused.

`tests/` (213 tests):
- `test_cli.py` (scenarios S1-S9), `test_cli_unit.py`, `test_github_client.py`, `test_github_files.py`, `test_doc_generator.py`, `test_confluence_client.py`, `test_redactor.py`, `test_validation.py`, `test_models.py`, `test_errors.py`, `test_skeleton.py`: unit and scenario tests with a fake session, no network.
- `conftest.py`: shared fakes and helpers.

Root config:
- `run.py`: entry point. `requirements.txt`: 4 pinned packages. `pytest.ini`: coverage gate 85% and `pythonpath = .`.
- `.env.example`: placeholder variable names only. `CLAUDE.md`: project rules.

## Test Evidence
Command: `.venv\Scripts\python.exe -m pytest -q` (Python 3.12.10, run just before writing this file).

```
........................................................................ [ 33%]
........................................................................ [ 67%]
.....................................................................    [100%]
=============================== tests coverage ================================
______________ coverage: platform win32, python 3.12.10-final-0 _______________

Name                                    Stmts   Miss  Cover   Missing
---------------------------------------------------------------------
docsync\__init__.py                         0      0   100%
docsync\cli.py                             80      0   100%
docsync\errors.py                          17      0   100%
docsync\models.py                          23      0   100%
docsync\services\__init__.py                0      0   100%
docsync\services\confluence_client.py      69      0   100%
docsync\services\doc_generator.py         145      0   100%
docsync\services\github_client.py         134      0   100%
docsync\services\redactor.py               31      0   100%
docsync\validation.py                      34      0   100%
---------------------------------------------------------------------
TOTAL                                     533      0   100%
Required test coverage of 85% reached. Total coverage: 100.00%
213 passed in 0.47s
```

Live runs (validation-report.md, unauthenticated GitHub): 15 PASS, 0 FAIL, 2 NOT DONE.
- `octocat/Hello-World` and `psf/requests`: exit 0, file written; facts cross-checked against GitHub, all match.
- Determinism: `psf/requests` run twice into two folders is byte-identical (same SHA-256, `cmp` identical).
- 404: `octocat/this-repo-does-not-exist-claude-docsync` prints `Error: repository not found or not accessible (HTTP 404)`, exit 1, no file.
- Invalid input: `not-a-repo` prints `Error: repository must be in the form owner/repo`, exit 2.
- `--publish` without Confluence variables: local file written first, then `Error: CONFLUENCE_BASE_URL is not set`, exit 1.
- No Traceback in any live run; secrets grep found only fake test values and pattern definitions.
- pip-audit 2.10.1 on `requirements.txt`: "No known vulnerabilities found" (reviewer-checklist.md, 2026-11-29).

## Known Limitations
- Live Confluence publish (create then update) was NOT run: no Confluence credentials exist on the machine. Confluence behaviour is proven only against mocks. To reproduce (PowerShell, real values, do not paste the token elsewhere):
  ```
  cd "c:\Users\ViditRajanikanttaunk\Code Folders\claude capstone"
  $env:CONFLUENCE_BASE_URL = "https://demo-capstone-github-copilot.atlassian.net"
  $env:CONFLUENCE_EMAIL = "<your Atlassian account email>"
  $env:CONFLUENCE_API_TOKEN = "<your API token>"
  $env:CONFLUENCE_SPACE_KEY = "CLAUDEDS"
  .venv\Scripts\python.exe run.py octocat/Hello-World --publish --out output
  echo $LASTEXITCODE
  .venv\Scripts\python.exe run.py octocat/Hello-World --publish --out output
  echo $LASTEXITCODE
  ```
  Expected: run 1 creates page `Hello-World Documentation` (version 1) and prints its URL, exit 0; run 2 prints the same URL and updates to version 2 with no duplicate, exit 0. Then clear the variables with `Remove-Item Env:CONFLUENCE_*`.
- Live empty-repo run not done (no suitable public empty repo); covered offline by S7 only.
- README links such as `[x](javascript:...)` pass through into the Confluence body; the tool does not strip them.
- Same-title collision (DR-4): the page title is fixed as `<repo> Documentation`, so an unrelated page with that title in the space would be overwritten.
- Unauthenticated GitHub allows 60 calls per hour, and a run uses up to 11, so about 5 runs per hour.
- Redaction is best effort (pattern based plus exact known values).
- Usage and Tests sections are `Not Found` when the README has no matching heading, even if a `tests/` folder exists.
- Only Python 3.12 on Windows was tested; the token path and 403/429/network paths were not exercised live.
- On Confluence the Mermaid diagram is an image (`docs/architecture-flow.png`), not a live diagram.

## Reviewer Checklist
- [ ] `.venv\Scripts\python.exe -m pytest -q` passes and coverage is at least 85%.
- [ ] Read the diff of `docsync/cli.py` (pipeline order, redaction, exit codes, log handler).
- [ ] Run the secrets grep (`gh[pousr]_|github_pat_|AKIA|ATATT|password ?=`) and confirm only fake values and pattern definitions match.
- [ ] `requirements.txt` has 4 pins and `pip-audit -r requirements.txt` is clean.
- [ ] Run the live publish steps above with real credentials and confirm create (version 1) then update (version 2, no duplicate).
- [ ] Try one live run, for example `python run.py octocat/Hello-World`.
- [ ] Confirm each step document matches its Confluence page in space CLAUDEDS.
- [ ] Confirm the KAN-31 progress comments exist.
- [ ] Decide whether the residual risks above are acceptable (`javascript:` links, DR-4 title collision, best-effort redaction).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
