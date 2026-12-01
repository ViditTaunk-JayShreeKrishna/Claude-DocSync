# Requirements: Claude DocSync (KAN-31)

Source: docs/user-story.md (KAN-31), PLAN.md. Acceptance criteria are referred to as AC1-AC7.

## 1. Scope
A Python 3.11+ command-line tool, invoked as `python run.py <owner/repo> [--publish] [--out DIR]`.
It reads one public or token-accessible GitHub repository through the GitHub REST API, builds a fixed-section
Markdown documentation page from a deterministic template, writes it to disk, and optionally publishes it to
Confluence through the Confluence REST API. No web server. No LLM calls at runtime.

## 2. Functional requirements
| ID | Requirement | AC |
|---|---|---|
| FR-1 | The CLI accepts a positional `owner/repo` argument, optional `--publish` flag, optional `--out DIR` (default `output`). | AC1, AC6 |
| FR-2 | Input is valid only if it matches `^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$`. Anything else exits non-zero with a one-line error before any network call. | AC5 |
| FR-3 | The tool fetches from GitHub: description, languages, license, latest commit (SHA, message first line, date), README, and dependency files (`requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, `go.mod`, `Gemfile`, when present). | AC1 |
| FR-4 | `GITHUB_TOKEN`, if set, is sent as a bearer token on GitHub requests. If unset, requests are unauthenticated. | AC1, AC4 |
| FR-5 | The tool writes exactly one file `<DIR>/<repo>-documentation.md` containing these `##` sections in this order: Overview, Tech Stack, Setup, Usage, Dependencies, Tests, License, Last Updated. | AC2 |
| FR-6 | Overview comes from the repo description. Tech Stack comes from the languages API, ordered by bytes descending. License comes from the license API (SPDX id or name). Last Updated comes from the latest commit date (ISO 8601). | AC2 |
| FR-7 | Setup, Usage and Tests are extracted from README headings (case-insensitive match on "install"/"setup"/"getting started", "usage"/"example", "test"). Dependencies lists names found in dependency files. | AC2 |
| FR-8 | Any field or section that cannot be determined is the literal string `Not Found`. The tool never fills in guessed or default content. | AC3 |
| FR-9 | All text written to disk, stdout, stderr and logs passes through `redactor.redact()`, which replaces secrets (GitHub tokens `gh[pousr]_...`, `github_pat_...`, AWS keys, `Bearer ...`, and `key/token/password/secret = value` pairs) with `[REDACTED]`. | AC4 |
| FR-10 | Each failure maps to a one-line error on stderr in the form `Error: <message>` and a non-zero exit code, with no traceback: invalid input (exit 2), repo not found (404), rate limit (403/429, message includes reset time when provided), network error or timeout, empty repo (no commits). | AC5 |
| FR-11 | With `--publish`, the tool creates a Confluence page titled `<repo> Documentation` in the space `CONFLUENCE_SPACE_KEY`, with the Markdown converted to storage-format HTML via the `markdown` library. | AC6 |
| FR-12 | If a page with that title already exists in the space, `--publish` updates it with an incremented version number instead of creating a duplicate. | AC6 |
| FR-13 | `--publish` fails with a one-line error naming the missing variable (never its value) if any of `CONFLUENCE_BASE_URL`, `CONFLUENCE_EMAIL`, `CONFLUENCE_API_TOKEN`, `CONFLUENCE_SPACE_KEY` is unset. The local file is still written first. | AC5, AC6 |
| FR-14 | On success the tool prints the output path (and the Confluence page URL when published) and exits 0. | AC1, AC6 |
| FR-15 | A pytest suite covers the happy path, `Not Found` cases, and each failure case in FR-10 and FR-13, plus publish create and update. | AC7 |

## 3. Non-functional requirements
| ID | Requirement | Verification |
|---|---|---|
| NFR-1 Security | Credentials are read only from environment variables. No secret is hard-coded, written to a file, or printed. `.env.example` holds placeholders only. | Test sets fake secrets in env and asserts none appear in output, errors or the file; grep of repo finds no real secrets. |
| NFR-2 Security | Confluence auth is HTTP basic (email + API token); the Authorization header is never logged. | Test captures logs and stderr. |
| NFR-3 Reliability | Every HTTP call sets an explicit timeout of 15 seconds or less. | Test asserts the `timeout` kwarg on every mocked `requests` call. |
| NFR-4 Reliability | Unexpected exceptions are caught at the top level and reported as one redacted line; exit code is non-zero. | Test forces an unexpected exception and checks stderr has one line and no `Traceback`. |
| NFR-5 Determinism | The same API responses produce byte-identical output. | Test generates twice and compares. |
| NFR-6 Testability | All tests run offline with mocked HTTP (no live GitHub or Confluence calls). | Test run passes with the network disabled. |
| NFR-7 Coverage | Line coverage of `docsync/` is 85% or higher. | `pytest --cov=docsync --cov-fail-under=85` passes (`pytest-cov` is a test-only plugin). |
| NFR-8 Simplicity | Runtime dependencies are only `requests` and `markdown`; test dependency is `pytest` (plus `pytest-cov`). No other frameworks. | `requirements.txt` review. |
| NFR-9 Portability | Runs on Python 3.11+ on Windows, macOS and Linux. Paths use `pathlib`. | Test run on 3.11 or later. |

## 4. Out of scope
- Any LLM or AI call at runtime.
- A web server, UI or scheduler.
- Non-GitHub sources and non-Confluence targets.
- Private-repo features beyond sending `GITHUB_TOKEN`.
- Multi-repo batch runs and PDF/HTML file output.
- Deleting Confluence pages, or managing page hierarchy, labels and attachments.
- Interpreting README content or summarising it (text is extracted as-is).

## 5. Assumptions
- A1: The user supplies Confluence credentials and space key via environment variables.
- A2: Unauthenticated GitHub limits (60 requests/hour) are acceptable for demos.
- A3: The README is Markdown or plain text. Other formats count as `Not Found` for README-derived sections.
- A4: The default branch is used for all file lookups.
- A5: Confluence Cloud REST API v1 `/wiki/rest/api/content` is available.

## 6. Acceptance scenarios
**S1 Happy path (AC1, AC2, AC7)**
Given a repo with description, languages, license, commits, a README with Install, Usage and Test sections, and a `requirements.txt`
When I run `python run.py owner/repo`
Then `output/repo-documentation.md` exists with the 8 sections in order, each populated from the API data, and the exit code is 0.

**S2 Missing data (AC3)**
Given a repo with no description, no license and no README
When I run the tool
Then Overview, License, Setup, Usage and Tests each contain exactly `Not Found`, and no other text is invented.

**S3 Secret redaction (AC4)**
Given a README containing `password = hunter2` and a token `ghp_` followed by 36 characters, and `GITHUB_TOKEN` set in env
When the page is generated and an error is forced
Then neither the output file, stdout nor stderr contains the token or `hunter2`; `[REDACTED]` appears instead.

**S4 Invalid input (AC5)**
Given the argument `not-a-repo`
When I run the tool
Then stderr shows one line starting `Error:`, no HTTP call is made, no traceback, and the exit code is 2.

**S5 Missing repo (AC5)**
Given GitHub returns 404 for the repo
When I run the tool
Then stderr shows one `Error:` line saying the repository was not found, and no file is written.

**S6 Rate limit and network failure (AC5)**
Given GitHub returns 403 with `X-RateLimit-Remaining: 0`, or `requests` raises a timeout or connection error
When I run the tool
Then stderr shows one `Error:` line naming rate limit or network problem, with no traceback and a non-zero exit code.

**S7 Empty repo (AC5)**
Given the repo exists but has no commits
When I run the tool
Then stderr shows one `Error:` line saying the repository is empty, and a non-zero exit code is returned.

**S8 Publish create and update (AC6)**
Given all four Confluence variables are set and Confluence is mocked
When I run the tool with `--publish` and no page exists, then run it again with the page present
Then the first run POSTs a new page and the second PUTs version n+1; both print the page URL and exit 0.

**S9 Publish without credentials (AC5, AC6)**
Given `CONFLUENCE_API_TOKEN` is unset
When I run the tool with `--publish`
Then the local file is written, stderr shows one `Error:` line naming `CONFLUENCE_API_TOKEN` without any value, no Confluence call is made, and the exit code is non-zero.

## 7. Traceability (AC to FR)
| AC | Requirements | Scenarios |
|---|---|---|
| AC1 | FR-1, FR-3, FR-4, FR-14 | S1 |
| AC2 | FR-5, FR-6, FR-7 | S1 |
| AC3 | FR-8 | S2 |
| AC4 | FR-4, FR-9, NFR-1, NFR-2 | S3 |
| AC5 | FR-2, FR-10, FR-13, NFR-4 | S4, S5, S6, S7, S9 |
| AC6 | FR-1, FR-11, FR-12, FR-13, FR-14 | S8, S9 |
| AC7 | FR-15, NFR-6, NFR-7 | S1-S9 |

## 8. Verification status (recorded after Step 7)
Source: validation-report.md section 6. 213 offline tests pass (100% coverage); live runs were made against real GitHub repos.

| Requirement | Status |
|---|---|
| FR-1, FR-2 | Verified offline (S4) and live (exit 2 on invalid input) |
| FR-3, FR-5, FR-6, FR-7, FR-8 | Verified offline (S1, S2) and live (octocat/Hello-World, psf/requests, every field cross-checked against GitHub) |
| FR-4 | Offline only (live runs were unauthenticated) |
| FR-9, NFR-1, NFR-2 | Verified offline (S3, redactor tests, secrets grep); no secret reachable in live output |
| FR-10 | Offline (S4-S7); live for 404 and invalid input; rate limit, network and empty repo offline only |
| FR-11, FR-12 (Confluence create, update) | Offline against fake responses (S8); live publish NOT yet run (needs the user's Confluence credentials) |
| FR-13 | Offline (S9) and live (local file written first, error names only the variable) |
| FR-14, FR-15, NFR-7 | Verified (213 tests, coverage gate 85%, actual 100%) |
| NFR-3, NFR-4, NFR-6, NFR-8, NFR-9 | Verified offline (Python 3.12 on Windows only) |
| NFR-5 | Verified live (two runs of psf/requests are byte-identical) |
