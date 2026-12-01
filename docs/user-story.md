# KAN-31: Claude: Automated Documentation Sync CLI (Python)

Source: JIRA https://demo-capstone-github-copilot.atlassian.net/browse/KAN-31 (read by the orchestrator at Step 1).

**As a** developer, **I want** a Python command-line tool that reads a GitHub repository and generates a standard documentation page, **so that** project docs stay current without writing them by hand.

## Acceptance criteria
1. `python run.py owner/repo` fetches the repo's description, languages, license, latest commit, README and dependency files from GitHub.
2. It writes one Markdown file with fixed sections: Overview, Tech Stack, Setup, Usage, Dependencies, Tests, License, Last Updated.
3. Any field it cannot determine is written as `Not Found`. Nothing is invented.
4. Secrets (tokens, keys, passwords) never appear in the output or in error messages.
5. Invalid input, a missing repo, rate limits, network errors and empty repos give a clear one-line error, not a stack trace.
6. With `--publish`, the page is created or updated on Confluence.
7. Pytest covers the happy path and the `Not Found` and failure cases.

## Delivery
Python only. No web server. No LLM calls at runtime. Built through the 8-step agentic SDLC; each step document is committed to the GitHub repo Claude-DocSync (feature branch) and mirrored to the Confluence space CLAUDEDS.
