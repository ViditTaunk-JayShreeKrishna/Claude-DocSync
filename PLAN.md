# PLAN.md: Claude DocSync (Agentic SDLC Capstone)

Governing document: the Capstone brief (Steps 1-8). Nothing more, nothing less.

## Source of truth
| Platform | Resource |
|---|---|
| JIRA story | KAN-31 "Claude: Automated Documentation Sync CLI (Python)" https://demo-capstone-github-copilot.atlassian.net/browse/KAN-31 |
| GitHub repo | https://github.com/ViditTaunk-JayShreeKrishna/Claude-DocSync (`main` = merge target, work branch `feature/KAN-31-doc-sync`) |
| Confluence space | `CLAUDEDS` "Claude DocSync" https://demo-capstone-github-copilot.atlassian.net/wiki/spaces/CLAUDEDS |

Do NOT touch: GitHub repos `automated-documentation-sync*`, Confluence space `ADSASC`, any other KAN issue.

## Product
`python run.py <owner/repo> [--publish] [--out DIR]` reads a GitHub repo, writes `output/<repo>-documentation.md` (unknown = `Not Found`, secrets redacted), optionally publishes it to Confluence.
Stack: Python 3.11+, `requests`, `markdown`, `pytest`. No LLM calls at runtime.

## Orchestrator
`/sdlc` (`.claude/commands/sdlc.md`) runs in the main session and only coordinates: per step it delegates the work to the step agent, checks the result, updates this tracker and docs/prompt-log.md, then delegates the sync (git + Confluence + JIRA) to `sync-agent`, then waits for human approval. Step 8 finalizes docs/prompt-log.md (every user prompt of the session).

## Agents (`.claude/agents/`)
| Agent | Step | Output |
|---|---|---|
| requirements-analyst | 1 | requirements.md |
| architect | 2 | architecture.md |
| design-reviewer | 3 | design-review.md |
| planner | 4 | impl-plan.md |
| implementer | 5 | code + tests |
| code-reviewer | 6 | reviewer-checklist.md |
| verifier | 7 | validation-report.md, documentation-report.md |
| pr-author | 8 | pr-description.md, CHANGELOG.md, release-report.md, PR to `main` |
| sync-agent | every step | git commit and push, Confluence page per document, KAN-31 comment (follows skill `sync-docs`, `.claude/skills/sync-docs/SKILL.md`) |

## Step tracker
| # | Step | Deliverable | Git | Confluence | Status |
|---|---|---|---|---|---|
| 0 | Setup | PLAN.md, agents, CLAUDE.md | main | Home page | Done |
| 1 | Requirements | requirements.md | pushed | Claude - requirements.md | Done |
| 2 | Architecture | architecture.md, docs/architecture-flow.png | pushed | Claude - architecture.md | Done |
| 3 | Design review | design-review.md, architecture.md (updated) | pushed | Claude - design-review.md | Done |
| 4 | Impl plan | impl-plan.md | pushed | Claude - impl-plan.md | Done |
| 5 | Implementation | docsync/, tests/, run.py, README.md (T1-T10 done, 208 tests, 100% cov) | pushed | Claude - impl-plan.md | Done |
| 6 | Review | reviewer-checklist.md (4 fixes, 213 tests, pip-audit clean) | pushed | Claude - reviewer-checklist.md | Done |
| 7 | Verify | validation-report.md, documentation-report.md (15 PASS, 0 FAIL, 2 NOT DONE: live Confluence publish needs user credentials, live empty-repo run) | pushed | Claude - validation-report.md | Done (live publish pending) |
| 8 | PR | pr-description.md, CHANGELOG.md, release-report.md; PR opened by pr-author from feature/KAN-31-doc-sync into main | pushed | Claude - pr-description.md | Done (PR open, not merged; live publish pending) |

## Target layout
```
PLAN.md CLAUDE.md README.md requirements.md architecture.md design-review.md impl-plan.md
reviewer-checklist.md validation-report.md documentation-report.md
pr-description.md CHANGELOG.md release-report.md
run.py requirements.txt pytest.ini .env.example .gitignore
.claude/agents/*.md  .claude/commands/sdlc.md
docs/user-story.md   (copy of KAN-31, written in step 1)
docsync/{models,errors,validation,cli}.py  docsync/services/{github_client,redactor,doc_generator,confluence_client}.py
tests/...
```
