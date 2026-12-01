---
name: sync-docs
description: Repeatable procedure to sync the documents of one SDLC step across GitHub (commit and push to the feature branch), the Confluence space CLAUDEDS (one page per document) and JIRA KAN-31 (progress comment), with verification. Use at the end of every step of the Claude DocSync project, or whenever documents changed.
---
# sync-docs: sync every document to GitHub, Confluence and JIRA

Used by the `sync-agent` after every SDLC step. The caller gives: step number, one-line summary, and the files to sync. Nothing in this procedure is optional.

## Constants (this project only)
| Item | Value |
|---|---|
| Atlassian cloudId | `3aaf5522-6248-468c-88ca-9546e0d58a6d` |
| JIRA story | `KAN-31` |
| GitHub repo / branch | `Claude-DocSync` / `feature/KAN-31-doc-sync` (never `main`) |
| Confluence space | `CLAUDEDS` (space id `1212452`, parent page id `1212623`) |
| Page title rule | `Claude - <file name>`, e.g. `Claude - requirements.md` |
| Never touch | other GitHub repos (`automated-documentation-sync*`), Confluence space `ADSASC`, any other KAN issue |

## Procedure
1. **Git.** Confirm the branch, `git status`, make sure no `.venv`, `.env` or `output/` file is staged, `git add -A`, commit `step N: <summary> (KAN-31)` with the trailer `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, `git push -u origin feature/KAN-31-doc-sync`. Never force-push. Note the short commit hash. Run `.venv\Scripts\python.exe -m pytest -q` first only when the caller asks.
2. **Confluence, one page per file.** Find the page by exact title in CLAUDEDS (CQL `space = CLAUDEDS AND title = "Claude - <file>"`). Create it under parent `1212623` if absent, otherwise update it using the latest `snapshotToken` from `getConfluenceContent`. The body is the file's COMPLETE content, converted faithfully: tables stay tables, code blocks stay code blocks, `<`, `>`, `&` escaped in HTML. A Mermaid block becomes its PNG (see Images).
3. **Images.** If `docs/<name>.png` exists: call `createConfluenceAttachment` (executeWrite) for the page, run the returned `uploadCommand` with Bash (it holds a short-lived token: never print it), then embed with `<figure data-type="media-single" data-layout="center" data-width="80" data-width-type="percentage"><div data-type="media" data-media-type="file" data-id="<fileId>" data-collection="contentId-<pageId>" data-alt="<name>.png"></div></figure>`.
4. **JIRA.** One comment on KAN-31 starting `Claude: Step N (<name>) done.` with the commit hash and the Confluence page titles.
5. **Verify.** Re-fetch every page you wrote and confirm title, version, first line, last line and that every section, table row and list item matches the local file. Confirm `git log -1` equals the pushed commit.

## Safety rules
- Never send a placeholder, truncated or partial body as a whole-page update. For a small change use page-edit operations; otherwise send the full file.
- If you made a mistake, restore the correct content immediately and say so in the report.
- Never print tokens, auth headers or upload commands. Never read or write `.env`.
- Retry a failed platform once; then stop and report exactly which one failed.

## Report format
A compact table: file, git commit, Confluence page id and version, what was compared, failure. Then the JIRA comment id. Mention any deviation.
