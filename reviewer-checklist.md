# Reviewer checklist: Claude DocSync (KAN-31), Step 6 peer code review

Scope: `docsync/`, `run.py`, `tests/` against `requirements.md`, `architecture.md` (sections 5, 6, 9), `impl-plan.md`, `README.md`.
Result: 4 Fix verdicts (plus 1 minor note), all fixed. Nothing committed or pushed.

## 1. Review table

| Area | Review question | Verdict | Evidence | Action |
|---|---|---|---|---|
| 1 Correctness | Does every FR-1..15 behave as specified, S1-S9 hold in the code, call budget and pipeline order right? | Fix (fixed) | Pipeline order validate, fetch, render, redact, write, publish: `docsync/cli.py:62-70`. Call order repo, commit, languages, listing, README, deps and max 11 calls: `github_client.py:41-57`, `tests/test_github_files.py::test_call_budget_max_11`. Local file written before Confluence env check (S9): `cli.py:66-70`. Defect: an empty first line in a commit message gave `""` instead of `Not Found` (`github_client.py` `_parse_commit`, old line 175). | `text_or_not_found` now strips before `splitlines()[0]`. New test `test_commit_message_first_nonblank_line_or_not_found`. |
| 2 Security | Secrets out of output, errors and logs; input validated; redirects refused; README HTML neutralised; no real secrets in repo? | Fix (fixed) | Redaction on file, stdout, stderr: `cli.py:65,87-88,102`. Error messages use fixed templates only: `github_client.py:71,133,138,164`, `confluence_client.py:340,355-357`. Validation before network: `validation.py:23-31`. Confluence `allow_redirects=False` and 3xx refused: `confluence_client.py:338,356`. Raw HTML deregistered: `confluence_client.py:283-284`, tests `test_raw_html_is_escaped`. Repo grep (incl. tests, README, `.env.example`): only obviously fake values (`tests/test_github_client.py:15`, `tests/test_cli.py:10`, `tests/test_redactor.py`), `.env` is git-ignored. Defect: `RedactingFilter` was never attached, so any library log record (e.g. urllib3 warning) would reach stderr via the logging last-resort handler unredacted, contradicting architecture 6 and FR-9. | Decision (b): attach it. `cli._redacting_log_handler` adds a stderr handler with `RedactingFilter(secrets)` to the root logger for the duration of `main` and removes it in `finally` (`cli.py:79-86,97-98,112-113`). Tests `test_library_log_records_are_redacted_on_stderr`, `test_log_handler_is_removed_after_main`. Decision (c): confirmed, `owner/repo` only, no URL form, matches FR-2 (`validation.py:9`). Decision (d): confirmed, all tokens in tests, README and `.env.example` are fake or placeholders. |
| 3 Error handling | Every API failure, missing file, empty repo, bad `--out`, non-ASCII output? | Pass | 404/401/403/429/5xx/network/bad JSON: `github_client.py:66-89,130-168`. Empty repo (409 or `[]`): `github_client.py:92-99`. Missing or unusable files to `Not Found`: `github_client.py:115-126`. Bad `--out` to `OutputError`: `cli.py:39-46`, `tests/test_cli_unit.py::test_output_error_exit_1`. Non-ASCII: `_configure_streams` (`cli.py:73-76`), UTF-8 file write. Catch-all one-line error: `cli.py:109-111`. | None needed. See residual risks for a lone-surrogate edge. |
| 4 Test coverage | Happy path and Not Found edges, meaningful tests, mutation checks? | Fix (fixed) | 100% line coverage. Four mutation checks run, each caught (below). Defect: bare `pytest -q` (the command in CLAUDE.md) failed with 10 collection errors (`No module named docsync`), only `python -m pytest` worked. Also `tests/test_skeleton.py` imported `conftest` while the rest imported `tests.conftest` (two module copies). | `pytest.ini` gained `pythonpath = .`. `test_skeleton.py` now imports `tests.conftest`. Bare `pytest -q` now gives 213 passed. |
| 5 Code clarity | Names, function length under 30 lines, no needless complexity? | Pass | AST scan: longest function is `_headings` at 27 lines (`doc_generator.py:25-51`); `main` is 23; no other function reaches 20. Names are descriptive; layering `cli` to `services` to `models` respected. | None. `_headings` is the densest function but stays under the limit and is covered by 8 tests. |
| 6 DRY | Duplicated logic worth sharing? | Fix (fixed) | `_text_or_not_found` was defined twice with slightly different behaviour (`github_client.py` and `doc_generator.py`). Test helpers `file_payload`, `github_responses`, `README`, `COMMIT` duplicated or imported across test modules (`test_cli_unit.py:56` imported from `tests/test_cli.py`; `file_payload` in two files). | Shared `models.text_or_not_found` used by both services. Test helpers moved to `tests/conftest.py` (decision (a)); `test_cli.py`, `test_cli_unit.py`, `test_github_files.py` import them. `TIMEOUT = 15` stays per client on purpose (architecture 6: one constant per client). |
| 7 Dependency safety | Known-vulnerable pins in `requirements.txt`? | Pass | `pip-audit` 2.10.1 ran successfully: "No known vulnerabilities found" (details below). Runtime deps are only `requests` and `markdown` (NFR-8). | None. `requirements.txt` unchanged; `pip-audit` installed in `.venv` only. |

## 2. Findings and fixes
1. Commit message with leading blank line produced an empty string, not `Not Found` (FR-8). Fixed via shared stripping helper; test added.
2. `RedactingFilter` existed but was not attached anywhere (FR-9, architecture 6). Now attached to a per-run stderr handler in `cli.main`; removed afterwards so repeated `main()` calls (tests) do not accumulate handlers; tests added.
3. Bare `pytest -q` failed at collection (CLAUDE.md rule broken). `pythonpath = .` added to `pytest.ini`.
4. DRY: duplicate `text_or_not_found` merged into `docsync/models.py`; shared test helpers moved to `tests/conftest.py`; inconsistent `conftest` import in `test_skeleton.py` unified.
5. Minor note, no change: GitHub requests follow redirects (requests default). Architecture only requires refusing redirects for Confluence; `requests` strips `Authorization` on a cross-host redirect and the only expected redirect (renamed repo) stays on `api.github.com`.

Files changed: `docsync/cli.py`, `docsync/models.py`, `docsync/services/github_client.py`, `docsync/services/doc_generator.py`, `pytest.ini`, `tests/conftest.py`, `tests/test_cli.py`, `tests/test_cli_unit.py`, `tests/test_github_client.py`, `tests/test_github_files.py`, `tests/test_skeleton.py`. No test was deleted or weakened.

Mutation checks (each applied temporarily, suite run, file restored from backup; `git diff` clean for the file afterwards):
| Mutation | Result |
|---|---|
| Rate limit test `X-RateLimit-Remaining == "0"` changed to `"9"` (`github_client.py`) | 3 tests failed |
| Section end rule `h[1] <= level` changed to `<` (`doc_generator.py`) | 6 tests failed |
| Confluence update `version + 1` changed to `version` (`confluence_client.py`) | 2 tests failed |
| Removed `redact()` around rendered content (`cli.py`) | `test_s3_secret_redaction_in_file_and_forced_error` failed |

## 3. pip-audit result
- Command: `.venv\Scripts\python.exe -m pip install pip-audit` (first attempt timed out on the network; retried with `--default-timeout 60 --retries 5` and succeeded, installed pip-audit 2.10.1 into the venv only), then `.venv\Scripts\python.exe -m pip_audit -r requirements.txt`.
- Pins audited: `requests==2.34.2`, `markdown==3.11.4`, `pytest==9.2.0`, `pytest-cov==7.1.0`.
- Output summary: `No known vulnerabilities found`, exit code 0, nothing skipped. Only a harmless venv path-redirect warning was printed.
- `pip list --outdated` showed only `pip` itself (25.0.1, latest 26.3) as outdated; the four pinned packages are current in this index.
- Limit: pip-audit checks the PyPI advisory database as of today (2026-11-29); it says nothing about future advisories or about transitive packages beyond what it resolved from the pins.

## 4. Final numbers
- `.venv\Scripts\pytest.exe -q` and `.venv\Scripts\python.exe -m pytest -q`: `213 passed`, coverage 100.00% (gate 85%). Baseline was 208 passed; 5 tests added.

## 5. Residual risks
- Redaction is best effort (architecture 6, README): unlabelled secrets, secrets split across lines and unknown vendor formats are not detected; README text is published as-is.
- Markdown links such as `[x](javascript:...)` in a README are converted to `href` as-is in the Confluence body; Confluence sanitises storage-format links, but the tool does not.
- Page title collision across owners and overwrite of an unrelated page with the same title (DR-4, documented in README).
- Unauthenticated GitHub limit allows about 5 runs per hour (up to 11 calls per run).
- A README or description containing a lone UTF-16 surrogate (only possible via escaped JSON) would raise `UnicodeEncodeError` on write; it is caught by the top-level handler as one `Error:` line, but a partial file may remain.
- License comes only from the SPDX id; a license with no SPDX id (name only) shows `Not Found`, per architecture 9.6.
- Tests run offline with fakes; no live GitHub or Confluence call has been made by this review.

## 6. Tick-list for the human reviewer
- [ ] Run `pytest -q` from the repo root (bare `pytest`, not only `python -m pytest`) and confirm 213 passed, coverage at least 85%.
- [ ] Read the diff of `docsync/cli.py`: logging handler is added and always removed; nothing else changed in the pipeline order.
- [ ] Confirm `docsync/models.py::text_or_not_found` is the only definition and both services import it.
- [ ] Confirm `tests/conftest.py` holds the shared helpers and no test imports from another test module.
- [ ] Grep the repo for secrets yourself (`gh[pousr]_`, `AKIA`, `ATATT`, `password =`); only fake values should appear, and `.env` is ignored.
- [ ] Check `requirements.txt` is unchanged (4 pins) and does not list `pip-audit`.
- [ ] Re-run `.venv\Scripts\python.exe -m pip_audit -r requirements.txt` if the date has moved on.
- [ ] Try one live run with a public repo and no token (`python run.py psf/requests --out %TEMP%\ds`) and eyeball the 8 sections.
- [ ] Try `--publish` against a throwaway Confluence space with real credentials; confirm create, then update with version+1, and that no token is printed.
- [ ] Decide whether the residual risks above are acceptable, in particular the `javascript:` link case.
- [ ] Confirm nothing is committed yet; commit with message `step 6: code review fixes (KAN-31)` and run `pytest -q` first (CLAUDE.md).
