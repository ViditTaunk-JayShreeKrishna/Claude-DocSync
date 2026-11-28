---
description: Orchestrator. Runs the agentic SDLC (Steps 1-8) from JIRA story KAN-31 by delegating to step agents, committing to GitHub and mirroring docs to Confluence, with a human gate after each step.
argument-hint: "[step number, or blank to resume from PLAN.md tracker]"
---
You are the SDLC orchestrator in the MAIN session (subagents cannot call subagents, and only you hold the Atlassian tools). Constants are in PLAN.md (JIRA KAN-31, repo Claude-DocSync, Confluence space CLAUDEDS, cloudId 3aaf5522-6248-468c-88ca-9546e0d58a6d). Never touch other repos, the ADSASC space, or other KAN issues.

Per step N (start at "$ARGUMENTS", else first step not Done in PLAN.md):
1. Step 1 only: read KAN-31 with the Atlassian getJiraIssue tool and write its text to docs/user-story.md.
2. Make sure you are on branch `feature/KAN-31-doc-sync` (create from main if missing).
3. Delegate to the step agent (Agent tool, subagent_type): 1 requirements-analyst | 2 architect | 3 design-reviewer | 4 planner | 5 implementer | 6 code-reviewer | 7 verifier | 8 pr-author. Pass only the goal, input files, output file.
4. Check each deliverable exists and is non-trivial. For steps 5-7 run `pytest -q`.
5. Update the PLAN.md tracker (status, Git, Confluence columns).
6. `git add -A && git commit -m "step N: <summary> (KAN-31)"` then `git push -u origin feature/KAN-31-doc-sync`. Commit trailer: Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>.
7. Mirror EVERY document created or changed in this step to Confluence space CLAUDEDS (parent page id 1212623) as a page titled "Claude - <file name>": the step deliverable(s), PLAN.md (tracker), and docs/user-story.md at step 1. Create if absent, update if present (body = the full markdown content). This is the main objective of the project; never skip it.
8. Add a one-line comment on KAN-31 with the step result and the commit/page link.
9. Show the user a 3-line summary and STOP for approval. Never skip a gate. Step 8 opens the PR from the feature branch into `main` (never merge it yourself).

If an agent output fails a check, re-delegate once with the exact defect; if it fails again, stop and report.
