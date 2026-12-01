# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-01

### Added
- CLI `python run.py <owner/repo> [--publish] [--out DIR]` that writes `<repo>-documentation.md` with 8 fixed sections; missing data is the literal `Not Found`; output is byte-identical on repeat runs.
- GitHub client (repo, latest commit, languages, root listing, README, dependency files; at most 11 calls; timeouts; rate-limit and 404 handling).
- Secret redaction applied to the file, stdout, stderr and log records.
- Optional Confluence publish: create the page, or update it with version + 1; the local file is always written first.
- 213 tests (scenarios S1-S9 plus unit tests), 100% coverage, 85% coverage gate in `pytest.ini`.
- Nine SDLC agents, the `/sdlc` orchestrator and the `sync-docs` skill under `.claude/`.
- Step documents: requirements, architecture, design review, implementation plan, reviewer checklist, validation and documentation reports, PR description, release report.

### Fixed
- A commit message with a leading blank line produced an empty string instead of `Not Found`.
- `RedactingFilter` was never attached; it is now attached to a per-run stderr log handler that is removed afterwards.
- Bare `pytest -q` failed at collection; `pythonpath = .` added to `pytest.ini`.
- Duplicate `text_or_not_found` merged into `docsync/models.py`; shared test helpers moved to `tests/conftest.py`.

### Security
- All output passes through `redactor.redact()`; error messages use fixed templates with no response bodies or URLs.
- Input validated before any network call; Confluence redirects refused; raw HTML in a README is escaped before publishing.
- Dependencies pinned (`requests`, `markdown`, `pytest`, `pytest-cov`); pip-audit: "No known vulnerabilities found".

### Known issues
- Live Confluence publish (create then update) not run: no credentials on the test machine; proven against mocks only.
- Live empty-repo run not done; covered offline only.
- `javascript:` links in a README pass through into the Confluence body.
- Confluence page title `<repo> Documentation` is fixed; an unrelated page with the same title would be overwritten.
- Unauthenticated GitHub limit allows about 5 runs per hour.
- Redaction is best effort.
- Usage and Tests are `Not Found` when the README has no matching heading.
- Tested on Python 3.12 on Windows only.
