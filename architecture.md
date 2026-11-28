# Architecture: Claude DocSync (KAN-31)

Source: requirements.md, PLAN.md. A small layered Python 3.11+ CLI. No web server, no LLM calls at runtime.

## 1. Components
| File | Responsibility |
|---|---|
| `run.py` | Entry point; calls `docsync.cli.main()` and `sys.exit`s with its code. |
| `docsync/cli.py` | Parses args, orchestrates the pipeline, maps errors to `Error: <msg>` and exit codes, prints redacted output. |
| `docsync/validation.py` | Validates `owner/repo` against the FR-2 regex and checks required Confluence env vars. |
| `docsync/models.py` | Frozen dataclasses: `RepoData`, `Commit`, `PublishResult`; defaults are the string `Not Found`. |
| `docsync/errors.py` | `DocSyncError` base and subclasses (see section 5). |
| `docsync/services/github_client.py` | Fetches repo, languages, license, latest commit, README and dependency files into `RepoData`. |
| `docsync/services/redactor.py` | `redact(text)` replaces secret patterns with `[REDACTED]`. |
| `docsync/services/doc_generator.py` | Pure function `RepoData -> Markdown` with the 8 fixed sections; extracts README sections and dependency names. |
| `docsync/services/confluence_client.py` | Converts Markdown to storage HTML, finds page by title, creates or updates it, returns URL. |
| `tests/` | Offline pytest suite using fake sessions; one file per component plus CLI end-to-end. |

Layering: `cli` -> `services` -> `models`/`errors`. Services never import `cli`. Only `cli` touches stdout, stderr, the filesystem and `os.environ`.

## 2. Tech choices
| Choice | Reason |
|---|---|
| Python 3.11+, `pathlib` | Required by NFR-9; portable paths. |
| `argparse` (stdlib) | Three arguments; no CLI framework needed (NFR-8). |
| `requests` | Required HTTP client; `Session` is easy to inject and mock. |
| `markdown` | Required for Markdown to Confluence storage HTML (FR-11). |
| `re` (stdlib) | Heading extraction, dependency parsing and redaction; no parser libraries. |
| `tomllib`, `json` (stdlib) | Read `pyproject.toml` and `package.json` reliably; `requirements.txt`, `pom.xml`, `go.mod`, `Gemfile` via line regex. |
| `dataclasses` (stdlib) | Plain typed models; no pydantic. |
| `pytest`, `pytest-cov` | Test and coverage gate of 85% (NFR-7). |
| Template via f-strings | Deterministic output (NFR-5); no templating engine. |

## 3. Configuration (environment only)
| Variable | Used by | Required |
|---|---|---|
| `GITHUB_TOKEN` | github_client (bearer header) | No |
| `CONFLUENCE_BASE_URL` | confluence_client | With `--publish` |
| `CONFLUENCE_EMAIL` | confluence_client (basic auth) | With `--publish` |
| `CONFLUENCE_API_TOKEN` | confluence_client (basic auth) | With `--publish` |
| `CONFLUENCE_SPACE_KEY` | confluence_client | With `--publish` |

`cli` reads `os.environ` once and passes values to clients as arguments. `.env.example` holds placeholders only; nothing loads `.env` automatically.

## 4. Data flow
```mermaid
flowchart TD
    A[run.py] --> B[cli.main: argparse]
    B --> C{validation: owner/repo valid?}
    C -- no --> E[DocSyncError]
    C -- yes --> D[github_client.fetch -> RepoData]
    D -- HTTP/network failure --> E
    D --> F[doc_generator.render -> Markdown]
    F --> G[redactor.redact]
    G --> H[write DIR/repo-documentation.md]
    H --> I{--publish?}
    I -- no --> Z[print path, exit 0]
    I -- yes --> J{Confluence env complete?}
    J -- no --> E
    J -- yes --> K[confluence_client.publish: find by title]
    K -- exists --> L[PUT version+1]
    K -- missing --> M[POST new page]
    L --> N[print path + page URL, exit 0]
    M --> N
    K -- failure --> E
    E --> R[redactor.redact -> stderr 'Error: msg', exit 1 or 2]
```
Notes: redaction runs on the Markdown before it is written and again on everything printed. The Confluence body is built from the already-redacted Markdown. The local file is written before the publish env check (FR-13).

## 5. Error strategy
- `DocSyncError(Exception)` is the single base. Subclasses: `InvalidInputError` (exit 2), `RepoNotFoundError`, `RateLimitError` (includes reset time from `X-RateLimit-Reset` when present), `NetworkError`, `EmptyRepoError`, `ConfigError` (names the missing variable, never its value), `PublishError`.
- Clients translate `requests` exceptions (`Timeout`, `ConnectionError`, `RequestException`) and HTTP statuses (404, 403 with remaining=0, 429, other 4xx/5xx) into these subclasses. No raw `requests` exception leaves a service.
- Optional files (dependency files, README, license) returning 404 yield `Not Found`, not an error. Only the repo itself returning 404 raises `RepoNotFoundError`. Empty repo (409 or no commits) raises `EmptyRepoError`.
- `cli.main` catches `DocSyncError` -> prints `Error: <redacted msg>` to stderr, returns 1 (2 for `InvalidInputError`). A final `except Exception` prints one redacted line `Error: unexpected failure: <type>: <msg>` and returns 1 (NFR-4). No traceback is ever printed.
- All messages are single line (newlines collapsed). `argparse` errors are caught (`SystemExit`) and remapped to exit 2 with an `Error:` line.
- No retries; fail fast keeps behaviour deterministic and simple.

## 6. Security notes
- Secrets come from env only; never hard-coded, written, or printed (NFR-1). Error messages for missing config contain variable names only.
- `redactor.redact()` covers `gh[pousr]_`, `github_pat_`, AWS access keys, `Bearer <token>`, and `key|token|password|secret = value`. It is the sole output path: file content, stdout, stderr, and logging.
- A `logging` filter applies `redact`; no logger emits headers or request bodies (NFR-2). Confluence auth uses `requests` `auth=(email, token)` set on the session, never formatted into strings.
- Repo input is regex-validated before use in URLs or filenames, which blocks path traversal and URL injection. `--out` is a user-supplied directory; the filename is derived only from the validated repo name.
- TLS verification stays on (the `requests` default). Confluence base URL must be `https://` (otherwise `ConfigError`).
- Every HTTP call passes `timeout=15` (NFR-3), defined as one constant per client.

## 7. Testability
- `GitHubClient(session=None, token=None)` and `ConfluenceClient(base_url, email, token, space, session=None)` accept an injectable `requests.Session`; default is a new `Session`.
- Tests use a small `FakeSession` (records calls and `timeout` kwargs, returns canned `Response` objects) in `tests/conftest.py`. No live network (NFR-6).
- `doc_generator` and `redactor` are pure, so unit tests need no mocks; a determinism test renders twice and compares bytes (NFR-5).
- `cli.main(argv, env=None, session_factory=None)` lets end-to-end tests use `tmp_path`, `capsys` and a fake env without patching globals.
- Scenarios S1-S9 map to tests in `tests/test_cli.py`; `pytest --cov=docsync --cov-fail-under=85` is the gate.

## 8. Requirement coverage
| Req | Component(s) |
|---|---|
| FR-1 | `cli.py` (argparse) |
| FR-2 | `validation.py`, `cli.py` (before any network call) |
| FR-3 | `github_client.py`, `models.py` |
| FR-4 | `github_client.py` (bearer header), `cli.py` (reads env) |
| FR-5 | `doc_generator.py`, `cli.py` (writes file) |
| FR-6 | `doc_generator.py` from `RepoData` |
| FR-7 | `doc_generator.py` (README heading extraction, dependency parsing) |
| FR-8 | `models.py` (`Not Found` defaults), `doc_generator.py` |
| FR-9 | `redactor.py`, `cli.py` (single output path) |
| FR-10 | `errors.py`, `github_client.py`, `cli.py` |
| FR-11 | `confluence_client.py` (`markdown` conversion, create) |
| FR-12 | `confluence_client.py` (find by title, PUT version+1) |
| FR-13 | `validation.py`, `errors.py` (`ConfigError`), `cli.py` (write file first) |
| FR-14 | `cli.py` |
| FR-15 | `tests/` |
| NFR-1 | `cli.py` (env only), `redactor.py`, `.env.example` |
| NFR-2 | `confluence_client.py` (`auth=` tuple), `redactor.py` logging filter |
| NFR-3 | `github_client.py`, `confluence_client.py` (`TIMEOUT = 15`) |
| NFR-4 | `cli.py` (top-level catch) |
| NFR-5 | `doc_generator.py` (pure; sorted, no timestamps) |
| NFR-6 | Injectable sessions, `tests/conftest.py` |
| NFR-7 | `tests/`, `pytest.ini` (cov gate) |
| NFR-8 | `requirements.txt` (requests, markdown; test: pytest, pytest-cov) |
| NFR-9 | `pathlib` use in `cli.py`; stdlib only otherwise |
