# Implementation Plan: Claude DocSync (KAN-31)

Source: architecture.md (incl. sections 9 and 10), requirements.md. 10 tasks, one commit each, each with its own tests.

## Task table
| Task ID | Description | Files | Depends on | Covers | Blocked until | Status |
|---|---|---|---|---|---|---|
| T1 | Skeleton: pinned deps, pytest with cov gate 85, placeholder env file, check `.gitignore` covers `.env`, `output/`, caches; package dirs; `FakeSession` + canned `Response` helper (records `timeout`) with a self-test | `requirements.txt`, `pytest.ini`, `.env.example`, `.gitignore`, `docsync/__init__.py`, `docsync/services/__init__.py`, `tests/conftest.py`, `tests/test_skeleton.py` | - | NFR-6, NFR-7, NFR-8, NFR-9, NFR-1 | Not blocked | Done |
| T2 | Errors, models, validation: `DocSyncError` tree with exit codes, frozen dataclasses defaulting to `Not Found`, FR-2 regex plus 9.5 rejections (`.`, `..`, trailing dot), Confluence env check (names only), base URL normalisation (9.4), reserved-name filename helper | `docsync/errors.py`, `docsync/models.py`, `docsync/validation.py`, `tests/test_errors.py`, `tests/test_models.py`, `tests/test_validation.py` | T1 | FR-2, FR-8, FR-10, FR-13 | Blocked until T1 done | Done |
| T3 | Redactor: all patterns in section 6, exact-value `extra_secrets` (6+ chars), logging filter; tests per pattern and exact-value path | `docsync/services/redactor.py`, `tests/test_redactor.py` | T1 | FR-9, NFR-1, NFR-2 | Blocked until T1 done | Done |
| T4 | GitHub client core: injectable session, bearer header, `TIMEOUT=15`, repo then commit order (409/empty -> `EmptyRepoError`), languages, license from repo field, status mapping (404, 401, 403/429 rate limit with UTC reset, other), exception-class-only messages | `docsync/services/github_client.py`, `tests/test_github_client.py` | T2 | FR-3, FR-4, FR-10, NFR-3 | Blocked until T2 done | Done |
| T5 | GitHub client files: root listing, README, dependency files fetched only if listed, base64 decode, 512 KB cap, non-file types, optional 404 -> `Not Found`, call budget test (max 11) | `docsync/services/github_client.py`, `tests/test_github_files.py` | T4 | FR-3, FR-8, NFR-3 | Blocked until T4 done (same file) | Done |
| T6 | Doc generator: 8 fixed sections, README extraction per 9.6 (fences, setext, nesting, 20,000 char cap with `[truncated]`), dependency parsing for 6 file types (cap 200, sorted, parse failure -> `Not Found`), determinism test | `docsync/services/doc_generator.py`, `tests/test_doc_generator.py` | T2 | FR-5, FR-6, FR-7, FR-8, NFR-5 | Blocked until T2 done | Done |
| T7 | Confluence client: converter without raw HTML (9.3), find by exact title with dict params, POST create, PUT version+1, `allow_redirects=False`, status mapping to `PublishError`, URL from `_links` with fallback, `auth=` tuple, timeout | `docsync/services/confluence_client.py`, `tests/test_confluence_client.py` | T2 | FR-11, FR-12, NFR-2, NFR-3 | Blocked until T2 done | Done |
| T8 | CLI and entry: argparse (SystemExit remapped to 2), pipeline order, redact then write UTF-8 LF file, `OutputError`, local file before publish env check, final `except Exception`, stdout/stderr `errors="replace"`, `run.py` | `docsync/cli.py`, `run.py`, `tests/test_cli_unit.py` | T3, T5, T6, T7 | FR-1, FR-2, FR-5, FR-9, FR-10, FR-13, FR-14, NFR-1, NFR-4, NFR-9 | Blocked until T3, T5, T6, T7 all done | Done |
| T9 | End-to-end scenario tests S1-S9 via `cli.main(argv, env, session_factory)`: secrets absent from file/stdout/stderr, no-traceback checks, timeout kwarg on every call, run with coverage gate | `tests/test_cli.py` | T8 | FR-15, NFR-1, NFR-3, NFR-4, NFR-6, NFR-7 | Blocked until T8 done | Done |
| T10 | README: install, usage, env vars, test command; known limitations: DR-4 (same title collision and overwrite of hand-written page, 9.4), GitHub rate limits (60/hr, about 5 runs/hr), best-effort redaction limit (section 6) | `README.md` | T9 | NFR-1, NFR-8 | Blocked until T9 done (limits confirmed by tests) | Done |

## Execution order and blocked tasks
- T1 first; nothing else can start.
- After T1: T2 and T3 run in parallel.
- After T2: T4 (then T5), T6 and T7 run in parallel with each other and with T3.
- T5 is blocked by T4 (same file, extends it). T8 is blocked by T3, T5, T6, T7 (the integration point).
- Then strictly sequential: T8 -> T9 -> T10.
- Critical path: T1 -> T2 -> T4 -> T5 -> T8 -> T9 -> T10.

## Definition of done per task
- `pytest -q` passes, with the task's own tests included in the commit.
- Coverage of `docsync/` is not below the gate (85%) at the end (`pytest --cov=docsync --cov-fail-under=85` after T9; earlier tasks should not lower it).
- No secrets in code, fixtures, output or messages (fake tokens only); all output goes through `redactor.redact()`.
- Missing data is the literal `Not Found`; no invented content; no LLM calls; no new dependency beyond requests, markdown, pytest, pytest-cov.
- Committed as `step 4: T<n> <summary>`; updates this table's Status to Done.

## Requirement-to-task traceability
| Req | Tasks | Req | Tasks |
|---|---|---|---|
| FR-1 | T8 | NFR-1 | T1, T3, T8, T9 |
| FR-2 | T2, T8 | NFR-2 | T3, T7 |
| FR-3 | T4, T5 | NFR-3 | T4, T5, T7, T9 |
| FR-4 | T4 | NFR-4 | T8, T9 |
| FR-5 | T6, T8 | NFR-5 | T6 |
| FR-6 | T6 | NFR-6 | T1, T9 |
| FR-7 | T6 | NFR-7 | T1, T9 |
| FR-8 | T2, T5, T6 | NFR-8 | T1, T10 |
| FR-9 | T3, T8 | NFR-9 | T1, T8 |
| FR-10 | T2, T4, T8 | | |
| FR-11 | T7 | | |
| FR-12 | T7 | | |
| FR-13 | T2, T8 | | |
| FR-14 | T8 | | |
| FR-15 | T9 (plus tests in every task) | | |

Scenarios: S1, S2, S3, S4, S5, S6, S7, S8, S9 are all implemented in T9; unit-level pieces are in T2 to T7.

## Results (actual outcome per task, recorded after Steps 5-7)
All 10 tasks were built by the `implementer` agent; the orchestrator re-ran the full suite after every batch. Test counts are the current numbers (`pytest --collect-only`); 213 in total, 100% line coverage of `docsync/`, gate 85%.

| Task | Tests now | Commit | Result and notes |
|---|---|---|---|
| T1 Skeleton | 4 (`test_skeleton.py`) | `cb1054a` | Pinned `requests==2.34.2`, `markdown==3.11.4`, `pytest==9.2.0`, `pytest-cov==7.1.0`; `FakeSession` records every call and its `timeout` kwarg. |
| T2 Errors, models, validation | 65 (`test_errors` 10, `test_models` 6, `test_validation` 49) | `cb1054a` | FR-2 regex uses `\Z` so a trailing newline is rejected; `.`, `..` and trailing-dot names rejected; reserved Windows names get a `_` prefix. |
| T3 Redactor | 25 (`test_redactor.py`) | `cb1054a` | One test per pattern plus the exact-value path; key=value rule deliberately broad (best effort). Batch 1 total 94 tests. |
| T4 GitHub client core | 28 (`test_github_client.py`, 24 at build, +4 added in review) | `255efee` | Order repo, commit, languages; empty repo fails fast after 2 calls; messages never contain bodies or URLs. |
| T5 GitHub client files | 18 (`test_github_files.py`, 19 at build, 1 helper moved to `conftest.py` in review) | `255efee` | Dependency files fetched only if listed in the root listing; 512 KB cap; worst case exactly 11 calls (tested). |
| T6 Doc generator | 27 (`test_doc_generator.py`) | `255efee` | 8 fixed sections; README rules per architecture 9.6; byte-identical output on repeat. |
| T7 Confluence client | 27 (`test_confluence_client.py`) | `255efee` | Raw HTML escaped, redirects refused, create or update with `version + 1`; also converts Markdown tables (small addition). Batch 2 total 191 tests. |
| T8 CLI and `run.py` | 10 (`test_cli_unit.py`) | `30c7cd0` | Local file written before the Confluence variable check; one redacted `Error:` line, exit 2 for bad input, 1 otherwise. |
| T9 Scenario tests S1-S9 | 9 (`test_cli.py`) | `30c7cd0` | One end-to-end test per scenario; `--cov-fail-under=85` switched on. Batch 3 total 208 tests. |
| T10 README | none | `30c7cd0` | Install, usage, variables, limitations; example output added after Step 7. |
| Step 6 review fixes | +5 tests, total 213 | `2a00bfd` | Commit-message blank-line bug, logging redaction handler attached, bare `pytest -q` fixed, duplicated helpers merged. |

Live evidence (Step 7, commit `c81b7aa`): 15 checks PASS, 0 FAIL, 2 NOT DONE (live Confluence create-then-update needs the user's credentials; live empty-repo run). See `validation-report.md`.
