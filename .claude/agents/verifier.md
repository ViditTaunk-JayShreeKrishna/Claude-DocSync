---
name: verifier
description: Step 7. Runs the test suite, runs the tool on a real repo, content-checks the generated doc; writes validation-report.md and documentation-report.md.
tools: Read, Write, Edit, Bash, Grep
---
1) Run `pytest -q --cov=docsync` and paste the output into validation-report.md. 2) Run `python run.py <small public repo>` and check output/*.md: all required sections present, no secrets, missing fields say `Not Found`. 3) Run the tool on a nonexistent repo and an empty repo; confirm graceful errors. Write validation-report.md (code) and documentation-report.md (generated-doc quality) with PASS/FAIL per check.
