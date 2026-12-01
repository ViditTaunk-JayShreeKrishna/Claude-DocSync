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
Rendered image (same flow, used on the Confluence page): ![Data flow diagram](docs/architecture-flow.png)
Notes: redaction runs on the Markdown before it is written and again on everything printed. The Confluence body is built from the already-redacted Markdown. The local file is written before the publish env check (FR-13).

## 5. Error strategy
- `DocSyncError(Exception)` is the single base. Subclasses: `InvalidInputError` (exit 2), `RepoNotFoundError`, `RateLimitError` (includes reset time from `X-RateLimit-Reset` when present), `NetworkError`, `EmptyRepoError`, `ConfigError` (names the missing variable, never its value), `PublishError`, `OutputError` (cannot create or write the output directory or file).
- Clients translate `requests` exceptions (`Timeout`, `ConnectionError`, `RequestException`) and HTTP statuses (404, 403 with remaining=0, 429, 401, other 403, other 4xx/5xx) into these subclasses. No raw `requests` exception leaves a service.
- Messages are built from fixed templates plus safe fields only (HTTP status code, operation name, `owner/repo`, variable name). Response bodies, request URLs with query strings, headers and `str(exc)` of `requests` exceptions are never copied into a message (they can echo tokens or server text). Only the exception class name is used, e.g. `network error (ConnectTimeout) calling GitHub`. `redact()` is still applied as a second layer.
- Rate limit: 403 with `X-RateLimit-Remaining: 0`, or 429 (use `Retry-After` if no reset header), raises `RateLimitError`; the reset epoch is rendered as UTC ISO 8601. Any other 403 raises a generic access-denied error with the status code; 401 reports an invalid or expired `GITHUB_TOKEN` without echoing it.
- Optional files (dependency files, README, license) returning 404 yield `Not Found`, not an error. Only the repo itself returning 404 raises `RepoNotFoundError`. Empty repo (409 or an empty commit list) raises `EmptyRepoError`; the commit lookup runs before README and dependency lookups so an empty repo fails fast (see section 9.1).
- `cli.main` catches `DocSyncError` -> prints `Error: <redacted msg>` to stderr, returns 1 (2 for `InvalidInputError`). `argparse` `--help` (exit 0) passes through unchanged; only error exits are remapped to 2. A final `except Exception` prints one redacted line `Error: unexpected failure: <type>: <msg>` and returns 1 (NFR-4). No traceback is ever printed.
- All messages are single line (newlines collapsed). `argparse` errors are caught (`SystemExit`) and remapped to exit 2 with an `Error:` line.
- No retries; fail fast keeps behaviour deterministic and simple.

## 6. Security notes
- Secrets come from env only; never hard-coded, written, or printed (NFR-1). Error messages for missing config contain variable names only.
- `redactor.redact(text, extra_secrets=())` covers `gh[pousr]_`, `github_pat_`, AWS access keys, Atlassian tokens (`ATATT[A-Za-z0-9_=-]+`), `Bearer <token>`, `Basic <base64>`, and `key|token|password|secret = value` (also `:` separators and quoted values). It additionally replaces, by exact string match, the runtime values of `GITHUB_TOKEN`, `CONFLUENCE_API_TOKEN` and `CONFLUENCE_EMAIL` (values of 6+ characters), which catches secrets that match no pattern. `cli` builds this list once from env. It is the sole output path: file content, stdout, stderr, and logging.
- Known limit: regex redaction is best effort. Unlabelled high-entropy strings, secrets split across lines, and unknown vendor formats are not detected; the README is published as-is apart from the patterns above. This is documented in the README, not hidden. Tests cover each pattern plus the exact-value path.
- A `logging` filter applies `redact`; no logger emits headers or request bodies (NFR-2). Confluence auth uses `requests` `auth=(email, token)` set on the session, never formatted into strings.
- Repo input is regex-validated before use in URLs or filenames, which blocks path traversal and URL injection. `--out` is a user-supplied directory; the filename is derived only from the validated repo name.
- TLS verification stays on (the `requests` default). `CONFLUENCE_BASE_URL` is normalised and validated in `validation.py` (see section 9.4); otherwise `ConfigError` naming the variable only. Confluence requests use `allow_redirects=False`; any 3xx raises `PublishError`, so credentials are never replayed to another host or over plain HTTP.
- Every HTTP call passes `timeout=15` (NFR-3), defined as one constant per client.

## 7. Testability
- `GitHubClient(session=None, token=None)` and `ConfluenceClient(base_url, email, token, space, session=None)` accept an injectable `requests.Session`; default is a new `Session`.
- Tests use a small `FakeSession` (records calls and `timeout` kwargs, returns canned `Response` objects) in `tests/conftest.py`. No live network (NFR-6).
- `doc_generator` and `redactor` are pure, so unit tests need no mocks; a determinism test renders twice and compares bytes (NFR-5).
- `cli.main(argv, env=None, session_factory=None)` lets end-to-end tests use `tmp_path`, `capsys` and a fake env without patching globals.
- Scenarios S1-S9 map to tests in `tests/test_cli.py`; `pytest --cov=docsync --cov-fail-under=85` is the gate.

## 9. Hardening rules (design review)
### 9.1 GitHub call budget
- Calls per run: repo (`/repos/{r}`, also supplies description and `license`, so no separate license call unless the field is absent), languages, latest commit (`/commits?per_page=1`), root listing (`/contents/`), README (`/readme`), plus one fetch per dependency file actually present in the root listing. Worst case 5 + 6 = 11 calls; typical 6-7. At 60 unauthenticated requests/hour this is about 5 runs per hour (A2); the README notes this.
- Dependency files are discovered from the single root listing, not probed with six 404-prone requests. A 404 on any optional endpoint yields `Not Found`.
- Order: repo, commit (409 or empty list -> `EmptyRepoError`), then the remaining calls. A failure in a mandatory call (repo, commit) aborts; failures in optional calls other than rate limit, auth and network errors yield `Not Found` for that field. Rate limit, 401 and network errors always abort, never degrade silently.
- Default branch is used implicitly (A4); no `ref` parameter is sent.

### 9.2 File size caps and decoding
- Contents API payloads are base64 with embedded newlines. Decode with `base64.b64decode` then `.decode("utf-8")`; `binascii.Error` and `UnicodeDecodeError` yield `Not Found` for that file, not a crash.
- Cap: files whose API `size` exceeds 512 KB (`MAX_FILE_BYTES = 524288`) are not decoded and yield `Not Found`. The API returns empty content with `encoding: "none"` above 1 MB, which is treated the same. A response that is a list (directory) or a non-`file` type (symlink, submodule) also yields `Not Found`.
- Parse failures (`tomllib.TOMLDecodeError`, `json.JSONDecodeError`, wrong top-level types) yield `Not Found` for Dependencies from that file; other files still contribute. Dependency names are capped at 200 per file, sorted and de-duplicated for determinism.
- A section extracted from the README is capped at 20,000 characters; longer text is cut at the cap and ends with the fixed line `[truncated]`. This keeps Confluence bodies small and is the only text the tool adds.

### 9.3 README HTML safety (Confluence)
- The `markdown` library passes raw HTML through, and Confluence storage format is strict XHTML, so raw `<script>`, unclosed tags or `<ac:structured-macro>` in a README would break the page or inject macros. `confluence_client` builds its converter with the raw-HTML handlers removed: `md = markdown.Markdown(); md.preprocessors.deregister("html_block"); md.inlinePatterns.deregister("html")`. Raw `<` and `&` are then escaped to entities, and fenced code blocks (`fenced_code` extension) stay literal.
- The local `.md` file keeps the README text as extracted (FR-7: as-is). Only the Confluence body is neutralised.
- Tests: a README containing `<script>alert(1)</script>`, `<ac:structured-macro ac:name="html">` and an unclosed `<div>` must produce a body with only escaped entities (`&lt;script&gt;`) and no `<script` or `<ac:` tag.

### 9.4 Confluence publishing details
- Base URL: `urllib.parse.urlsplit`; scheme must be `https`, host non-empty, no userinfo (`user:pass@`), no query or fragment. Trailing slashes are stripped, and a trailing `/wiki` is removed so the client appends `/wiki/rest/api/content` exactly once. Failure raises `ConfigError("CONFLUENCE_BASE_URL must be an https URL")` without echoing the value. The check runs after the local file is written (FR-13) and before any Confluence call.
- Find by title: `GET {base}/wiki/rest/api/content` with `params={"title": t, "spaceKey": key, "type": "page", "expand": "version"}`, passed as a dict so `requests` percent-encodes it (never string-concatenated). Match is exact on title; the result list is filtered client-side for `title == t`. Confluence titles are unique per space, so more than one hit raises `PublishError`. Trashed pages are not returned; a title clashing with a trashed page surfaces as a POST 400, reported as `PublishError` with the status code.
- Update: `PUT {base}/wiki/rest/api/content/{id}` with `version.number = current + 1`, `type`, `title`, `body.storage`. A 409 (version conflict) or 400 raises `PublishError`; no automatic retry.
- Errors 401/403 (bad credentials or no permission), 404 on the space, and 5xx map to `PublishError` with the status code and operation only, never the body.
- Page URL printed: `_links.base + _links.webui` from the response; if absent, fall back to `{base}/wiki/pages/viewpage.action?pageId={id}`.
- Known limitation: the title `<repo> Documentation` is fixed by FR-11, so two repos with the same name under different owners publish to the same page, and an unrelated hand-written page with that title in the space is overwritten by an update. Documented in the README.

### 9.5 Output path and file writing (Windows safe)
- `validation.py` additionally rejects `.` and `..` as owner or repo segments (the FR-2 regex alone admits them) and a repo name ending in `.` (Windows strips it). Rejection is `InvalidInputError` before any network call.
- Filename is `<repo>-documentation.md`. If the part of the repo name before its first `.` is a Windows reserved device name (CON, PRN, AUX, NUL, COM1-9, LPT1-9, case-insensitive), the filename is prefixed with `_`, because Windows treats `con.x` as the device. The Confluence title keeps the real repo name.
- `--out` is resolved with `pathlib.Path`; `mkdir(parents=True, exist_ok=True)`. An existing file at that path, permission errors and other `OSError` become `OutputError` (exit 1, one line, path shown, no traceback). The output file is written to a path inside `--out` only.
- The file is written with `encoding="utf-8"` and `newline="\n"` so the bytes are identical on Windows, macOS and Linux (NFR-5, NFR-9). The write is skipped on any failure before rendering, so S5 leaves no file.
- `cli` reconfigures stdout and stderr with `errors="replace"` so a non-ASCII message cannot raise `UnicodeEncodeError` on a legacy Windows code page.

### 9.6 README section extraction rules (FR-7, FR-8)
- Headings are ATX (`#` to `######`) and setext lines found outside fenced code blocks (``` or ~~~), so `# comment` inside a shell snippet is not a heading.
- Matching is case-insensitive on the heading text: Setup = install | setup | getting started; Usage = usage | example; Tests = test. The first matching heading in document order wins for each section.
- The section body runs from the line after the heading to the next heading of the same or higher level, or end of file, then is stripped. An empty body, or no match, yields `Not Found`.
- Empty collections also yield `Not Found`: no languages (Tech Stack), no dependency names (Dependencies), null or empty description (Overview), null license or `NOASSERTION` (License, as GitHub gives no usable identifier).
- Tests cover: no match, multiple matches, nested sub-headings kept in the section, headings inside code fences, and an empty section.

## 10. Requirement coverage
| Req | Component(s) |
|---|---|
| FR-1 | `cli.py` (argparse) |
| FR-2 | `validation.py`, `cli.py` (before any network call) |
| FR-3 | `github_client.py`, `models.py` |
| FR-4 | `github_client.py` (bearer header), `cli.py` (reads env) |
| FR-5 | `doc_generator.py`, `cli.py` (writes file) |
| FR-6 | `doc_generator.py` from `RepoData` |
| FR-7 | `doc_generator.py` (README heading extraction, dependency parsing; rules in 9.2 and 9.6) |
| FR-8 | `models.py` (`Not Found` defaults), `doc_generator.py` |
| FR-9 | `redactor.py`, `cli.py` (single output path) |
| FR-10 | `errors.py`, `github_client.py`, `cli.py` |
| FR-11 | `confluence_client.py` (`markdown` conversion without raw HTML, create; 9.3, 9.4) |
| FR-12 | `confluence_client.py` (find by exact title, PUT version+1; 9.4) |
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
