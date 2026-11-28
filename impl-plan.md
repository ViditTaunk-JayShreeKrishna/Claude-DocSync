# Implementation Plan: Claude DocSync (KAN-31)

Source: architecture.md (incl. sections 9 and 10), requirements.md. 10 tasks, one commit each, each with its own tests.

## Task table
| Task ID | Description | Files | Depends on | Covers | Blocked until | Status |
|---|---|---|---|---|---|---|
| T1 | Skeleton: pinned deps, pytest with cov gate 85, placeholder env file, check `.gitignore` covers `.env`, `output/`, caches; package dirs; `FakeSession` + canned `Response` helper (records `timeout`) with a self-test | `requirements.txt`, `pytest.ini`, `.env.example`, `.gitignore`, `docsync/__init__.py`, `docsync/services/__init__.py`, `tests/conftest.py`, `tests/test_skeleton.py` | - | NFR-6, NFR-7, NFR-8, NFR-9, NFR-1 | Not blocked | Pending |
| T2 | Errors, models, validation: `DocSyncError` tree with exit codes, frozen dataclasses defaulting to `Not Found`, FR-2 regex plus 9.5 rejections (`.`, `..`, trailing dot), Confluence env check (names only), base URL normalisation (9.4), reserved-name filename helper | `docsync/errors.py`, `docsync/models.py`, `docsync/validation.py`, `tests/test_errors.py`, `tests/test_models.py`, `tests/test_validation.py` | T1 | FR-2, FR-8, FR-10, FR-13 | Blocked until T1 done | Pending |
| T3 | Redactor: all patterns in section 6, exact-value `extra_secrets` (6+ chars), logging filter; tests per pattern and exact-value path | `docsync/services/redactor.py`, `tests/test_redactor.py` | T1 | FR-9, NFR-1, NFR-2 | Blocked until T1 done | Pending |
| T4 | GitHub client core: injectable session, bearer header, `TIMEOUT=15`, repo then commit order (409/empty -> `EmptyRepoError`), languages, license from repo field, status mapping (404, 401, 403/429 rate limit with UTC reset, other), exception-class-only messages | `docsync/services/github_client.py`, `tests/test_github_client.py` | T2 | FR-3, FR-4, FR-10, NFR-3 | Blocked until T2 done | Pending |
| T5 | GitHub client files: root listing, README, dependency files fetched only if listed, base64 decode, 512 KB cap, non-file types, optional 404 -> `Not Found`, call budget test (max 11) | `docsync/services/github_client.py`, `tests/test_github_files.py` | T4 | FR-3, FR-8, NFR-3 | Blocked until T4 done (same file) | Pending |
| T6 | Doc generator: 8 fixed sections, README extraction per 9.6 (fences, setext, nesting, 20,000 char cap with `[truncated]`), dependency parsing for 6 file types (cap 200, sorted, parse failure -> `Not Found`), determinism test | `docsync/services/doc_generator.py`, `tests/test_doc_generator.py` | T2 | FR-5, FR-6, FR-7, FR-8, NFR-5 | Blocked until T2 done | Pending |
| T7 | Confluence client: converter without raw HTML (9.3), find by exact title with dict params, POST create, PUT version+1, `allow_redirects=False`, status mapping to `PublishError`, URL from `_links` with fallback, `auth=` tuple, timeout | `docsync/services/confluence_client.py`, `tests/test_confluence_client.py` | T2 | FR-11, FR-12, NFR-2, NFR-3 | Blocked until T2 done | Pending |
| T8 | CLI and entry: argparse (SystemExit remapped to 2), pipeline order, redact then write UTF-8 LF file, `OutputError`, local file before publish env check, final `except Exception`, stdout/stderr `errors="replace"`, `run.py` | `docsync/cli.py`, `run.py`, `tests/test_cli_unit.py` | T3, T5, T6, T7 | FR-1, FR-2, FR-5, FR-9, FR-10, FR-13, FR-14, NFR-1, NFR-4, NFR-9 | Blocked until T3, T5, T6, T7 all done | Pending |
| T9 | End-to-end scenario tests S1-S9 via `cli.main(argv, env, session_factory)`: secrets absent from file/stdout/stderr, no-traceback checks, timeout kwarg on every call, run with coverage gate | `tests/test_cli.py` | T8 | FR-15, NFR-1, NFR-3, NFR-4, NFR-6, NFR-7 | Blocked until T8 done | Pending |
| T10 | README: install, usage, env vars, test command; known limitations: DR-4 (same title collision and overwrite of hand-written page, 9.4), GitHub rate limits (60/hr, about 5 runs/hr), best-effort redaction limit (section 6) | `README.md` | T9 | NFR-1, NFR-8 | Blocked until T9 done (limits confirmed by tests) | Pending |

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
