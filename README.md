# Claude DocSync

A small Python 3.11+ CLI that reads one GitHub repository through the GitHub REST API, writes a fixed-section Markdown documentation page, and can optionally publish it to Confluence. No LLM calls at runtime; the output is deterministic.

## Install
```
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Usage
```
python run.py owner/repo [--publish] [--out DIR]
```
- `owner/repo` is required (letters, digits, `_`, `.`, `-`).
- `--out DIR` sets the output directory (default `output`). The file is `DIR/<repo>-documentation.md`.
- `--publish` also creates or updates the Confluence page titled `<repo> Documentation`. The local file is always written first.

On success the tool prints the output path (and the page URL when published) and exits 0. Failures print one `Error: ...` line to stderr; invalid input exits 2, every other failure exits 1.

## Environment variables
Names only; copy `.env.example` as a reference and export the values in your shell (nothing loads `.env` automatically).

| Variable | Needed |
|---|---|
| `GITHUB_TOKEN` | Optional (raises the GitHub rate limit) |
| `CONFLUENCE_BASE_URL` | With `--publish` (https URL) |
| `CONFLUENCE_EMAIL` | With `--publish` |
| `CONFLUENCE_API_TOKEN` | With `--publish` |
| `CONFLUENCE_SPACE_KEY` | With `--publish` |

## Output
The page has these `##` sections, in this order: Overview, Tech Stack, Setup, Usage, Dependencies, Tests, License, Last Updated. Setup, Usage and Tests are taken from matching README headings; Dependencies are names from `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, `go.mod` and `Gemfile` when present. Anything that cannot be determined is the literal text `Not Found`.

## Example output (real runs, 2026-11-29)
Console, success (`python run.py octocat/Hello-World`):
```
Wrote output\Hello-World-documentation.md
```
Console, failures (one line each, no traceback):
```
> python run.py octocat/this-repo-does-not-exist-claude-docsync      (exit 1)
Error: repository not found or not accessible (HTTP 404)
> python run.py not-a-repo                                            (exit 2)
Error: repository must be in the form owner/repo
> python run.py octocat/Hello-World --publish   (no Confluence variables set; exit 1)
Error: CONFLUENCE_BASE_URL is not set
```
Generated page for `psf/requests` (`docs/sample-output/requests-documentation.md`; running it twice gives byte-identical files):
````
## Overview

A simple, yet elegant, HTTP library.

## Tech Stack

- Python
- Makefile

## Setup

Requests is available on PyPI:

```console
$ python -m pip install requests
```

Requests officially supports Python 3.10+.

## Usage

Not Found

## Dependencies

- pyproject.toml: certifi, charset_normalizer, idna, urllib3

## Tests

Not Found

## License

Apache-2.0

## Last Updated

2026-10-26T17:14:41Z
````
`Usage` and `Tests` are `Not Found` there because that README has no heading containing "usage", "example" or "test"; the tool never guesses. A second sample, `docs/sample-output/Hello-World-documentation.md`, shows the empty case (a repo with almost no metadata). Full checks of both against GitHub are in `documentation-report.md`.

## Run the tests
```
pytest -q
```
The suite is offline (no network) and enforces 85% coverage of `docsync/`.

## Known limitations
- **Confluence title collision (DR-4):** the page title `<repo> Documentation` is fixed, so two repos with the same name under different owners publish to the same page, and `--publish` overwrites an unrelated hand-written page that has that title in the space.
- **GitHub rate limit:** unauthenticated requests are limited to 60 per hour, and a run uses up to 11 calls, so about 5 runs per hour. Set `GITHUB_TOKEN` to raise the limit.
- **Best-effort redaction:** secrets are removed by pattern (GitHub, AWS and Atlassian tokens, `Bearer`/`Basic`, `key/token/password/secret = value`) and by exact match of the runtime token values. Unlabelled secrets, secrets split across lines and unknown vendor formats cannot be detected, and README text is otherwise published as-is.
