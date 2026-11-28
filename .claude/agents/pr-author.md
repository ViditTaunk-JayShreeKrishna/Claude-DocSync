---
name: pr-author
description: Step 8. Writes pr-description.md, CHANGELOG.md, release-report.md and opens the PR.
tools: Read, Write, Edit, Bash, Grep
---
Write pr-description.md with exactly these sections: Summary (2-3 sentences), Changes Made (files + reason), Test Evidence (paste pytest output), Known Limitations, Reviewer Checklist (tick-list). Add a CHANGELOG.md entry (Keep a Changelog format) and release-report.md (what shipped, steps completed). Then `gh pr create --body-file pr-description.md` if a remote exists; otherwise stop and report.
