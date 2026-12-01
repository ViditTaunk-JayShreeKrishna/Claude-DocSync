# Documentation quality report: generated documents (KAN-31, Step 7)

Generated 2026-11-29 by the live runs in validation-report.md. The generated files are not kept in the repository (regenerate them with the commands in validation-report.md; the psf/requests page is shown in README.md). Source of truth: read-only `gh api` calls (`repos/<r>`, `/languages`, `/license`, `/commits?per_page=1`, `/contents`, `/readme`, `pyproject.toml`).

## 1. octocat/Hello-World (`Hello-World-documentation.md`)

Source facts: description "My first repository on GitHub!"; languages `{}` (empty); `/license` returns 404 and `license` is null; latest commit 2012-03-06T23:06:50Z (committer and author); the repo root has only `README`, whose entire text is `Hello World!` (no headings); no dependency files.

| Section | Content summary | Matches source (Y/N) | Not Found justified (Y/N) |
|---|---|---|---|
| Overview | "My first repository on GitHub!" | Y | n/a (populated) |
| Tech Stack | Not Found | Y | Y: languages API returns an empty object |
| Setup | Not Found | Y | Y: README has no install/setup/getting-started heading |
| Usage | Not Found | Y | Y: README has no usage/example heading |
| Dependencies | Not Found | Y | Y: no `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, `go.mod` or `Gemfile` in the repo |
| Tests | Not Found | Y | Y: README has no test heading |
| License | Not Found | Y | Y: `/license` is 404 and the license field is null |
| Last Updated | 2012-03-06T23:06:50Z | Y | n/a (populated) |

Readability: 8 sections in the required order, valid Markdown, short. Six of eight sections say `Not Found`, which is correct but makes the page thin; this is a property of the repo, not the tool. No invented text.
Secrets: none (grep for token, password, Bearer, REDACTED patterns found nothing).
Defects: none.

## 2. psf/requests (`requests-documentation.md`, 405 bytes)

Source facts: description "A simple, yet elegant, HTTP library."; languages `{"Python":390104,"Makefile":2527}`; license SPDX `Apache-2.0`; default branch `main`; latest commit 2026-10-26T17:14:41Z (committer equals author date); root has `README.md`, `pyproject.toml`, `requirements-dev.txt`, `setup.py`, `Makefile`, `tests/`, and more. README headings: "Requests", "Installing Requests and Supported Versions", "Supported Features & Best-Practices", "Cloning the repository". `pyproject.toml` dependencies: `charset_normalizer`, `idna`, `urllib3`, `certifi`.

| Section | Content summary | Matches source (Y/N) | Not Found justified (Y/N) |
|---|---|---|---|
| Overview | "A simple, yet elegant, HTTP library." | Y | n/a |
| Tech Stack | Python, Makefile (bytes descending: 390104 then 2527) | Y | n/a |
| Setup | Text under "Installing Requests and Supported Versions": PyPI sentence, `python -m pip install requests` code block, "Requests officially supports Python 3.10+." | Y (verbatim from README) | n/a |
| Usage | Not Found | Y | Y: no heading containing "usage" or "example". The README does show a Python snippet, but it sits under the intro with no heading, so by the FR-7 heading rule it is correctly not extracted |
| Dependencies | `pyproject.toml: certifi, charset_normalizer, idna, urllib3` | Y (same four names; listed alphabetically rather than in file order, so sorted deterministically) | n/a |
| Tests | Not Found | Y | Y: no README heading containing "test" (a `tests/` folder exists, but FR-7 only reads README headings) |
| License | Apache-2.0 | Y | n/a |
| Last Updated | 2026-10-26T17:14:41Z | Y | n/a |

Readability: clean Markdown, code fence preserved, 8 sections in order. The Setup section drops its original README heading, so the reader sees no title for that text; acceptable. `requirements-dev.txt` is not listed as a dependency source (not in the FR-3 file list), so dev dependencies are absent by design. Run twice to different folders: byte-identical (SHA-256 `742c506f233a9963bd43a64f0d0cdb3f09cfe5da0146f19007d117430b29df2c`).
Secrets: none.
Defects: none.

## 3. Observations (not defects)

- `Usage` and `Tests` are `Not Found` for psf/requests although usage-like and test-like material exists elsewhere (a README snippet without a heading, a `tests/` folder). This follows FR-7 and FR-8 exactly and avoids guessing, but a reader may find the page less useful. A possible future improvement, out of current scope, is to also look at fenced code before the first heading.
- Hello-World's `Last Updated` is the date of the last commit on the default branch (2012), accurate but old.
- Only two documents were assessed. A repo with populated Tests/Usage sections, several dependency files, or a non-ASCII README was not run live (offline tests cover those).
- Live Confluence rendering of these pages (storage-format HTML) was not checked (NOT DONE; see validation-report.md section 7).

## 4. Verdict

| Check | Result |
|---|---|
| Hello-World: all 8 sections present in order | PASS |
| Hello-World: populated fields match GitHub | PASS |
| Hello-World: every `Not Found` justified | PASS |
| requests: all 8 sections present in order | PASS |
| requests: populated fields match GitHub | PASS |
| requests: every `Not Found` justified | PASS |
| No secrets in either document | PASS |
| Confluence rendering of the documents | NOT DONE |
