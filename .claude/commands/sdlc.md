---
description: Orchestrator. Runs the agentic SDLC (Steps 1-8) from JIRA story KAN-31 by delegating the work to agents (step agent + sync-agent) with a human gate after each step.
argument-hint: "[step number, or blank to resume from PLAN.md tracker]"
---
You are the SDLC orchestrator in the MAIN session. You COORDINATE; the agents do the work. Constants are in PLAN.md. Never touch other repos, the ADSASC space, or other KAN issues. Hand-off between agents is only through repo files.

Per step N (start at "$ARGUMENTS", else the first step not Done in PLAN.md):
1. Step 1 only: read KAN-31 with the Atlassian getJiraIssue tool (the one thing you do yourself, since it is the input) and save its text to docs/user-story.md.
2. Ensure branch `feature/KAN-31-doc-sync` (create from main if missing).
3. DELEGATE the step to its agent (Agent tool, subagent_type): 1 requirements-analyst | 2 architect | 3 design-reviewer | 4 planner | 5 implementer | 6 code-reviewer | 7 verifier | 8 pr-author. Pass only the goal, input files and output file.
4. CHECK each deliverable exists and is non-trivial; for steps 5-7 delegate/run `pytest -q`. On a defect, re-delegate once with the exact defect, else stop and report.
5. Update the PLAN.md tracker row, and append this step's user prompts and outcome to docs/prompt-log.md (you are the only one who sees the conversation).
6. DELEGATE the sync to `sync-agent` (Agent tool): step number, one-line summary, and the files to sync = the step deliverable(s), PLAN.md, docs/prompt-log.md (plus docs/user-story.md at step 1, any new image). It commits and pushes to the feature branch, creates or updates one Confluence page per file in CLAUDEDS, and comments on KAN-31. Check its report table; if a platform failed, re-delegate once.
7. Give the user a 3-line summary and STOP for approval. Never skip a gate.
8. Step 8: the pr-author agent writes pr-description.md, CHANGELOG.md, release-report.md and opens the PR from the feature branch into `main` (never merge it). Before the final sync, finalize docs/prompt-log.md (every user prompt of the session, verbatim, with purpose and outcome) and sync it too.
