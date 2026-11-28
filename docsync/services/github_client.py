"""GitHub REST client: fetches repo facts into RepoData (architecture 5, 9.1, 9.2).

Error messages use only status codes, operation names and exception class names;
response bodies, query URLs and str(exc) are never copied into a message.
"""
import base64
import binascii
from datetime import datetime, timezone
from typing import Any

import requests

from docsync.errors import (
    DocSyncError,
    EmptyRepoError,
    NetworkError,
    RateLimitError,
    RepoNotFoundError,
)
from docsync.models import NOT_FOUND, Commit, RepoData

API_ROOT = "https://api.github.com"
TIMEOUT = 15
MAX_FILE_BYTES = 524288
DEPENDENCY_FILES = (
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "pom.xml",
    "go.mod",
    "Gemfile",
)


class GitHubClient:
    def __init__(self, session: Any = None, token: str | None = None) -> None:
        self.session = session if session is not None else requests.Session()
        self.token = token

    # ---- public API -------------------------------------------------
    def fetch(self, owner: str, repo: str) -> RepoData:
        base = f"/repos/{owner}/{repo}"
        info = self._mandatory_json(base, "repository lookup", repo_call=True)
        commit = self._fetch_commit(base)
        languages = self._fetch_languages(base)
        listing = self._optional_json(f"{base}/contents/", "root listing")
        readme = self._decode_file(self._optional_json(f"{base}/readme", "README lookup"))
        return RepoData(
            owner=owner,
            repo=repo,
            description=_text_or_not_found(info.get("description")),
            languages=languages,
            license=_license_name(info.get("license")),
            commit=commit,
            readme=readme,
            dependency_files=self._fetch_dependency_files(base, listing),
        )

    # ---- HTTP plumbing ----------------------------------------------
    def _headers(self) -> dict:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, path: str, operation: str) -> requests.Response:
        """One GET; aborts on network errors, 401 and rate limits."""
        try:
            response = self.session.get(API_ROOT + path, headers=self._headers(), timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise NetworkError(f"network error ({type(exc).__name__}) calling GitHub during {operation}") from None
        _raise_if_fatal(response, operation)
        return response

    def _mandatory_json(self, path: str, operation: str, repo_call: bool = False) -> Any:
        response = self._request(path, operation)
        if response.status_code == 404 and repo_call:
            raise RepoNotFoundError("repository not found or not accessible (HTTP 404)")
        return _json_body(response, operation)

    def _optional_json(self, path: str, operation: str) -> Any:
        """Non-fatal failures yield None, which callers map to Not Found."""
        response = self._request(path, operation)
        if response.status_code != 200:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    # ---- individual lookups -----------------------------------------
    def _fetch_commit(self, base: str) -> Commit:
        response = self._request(f"{base}/commits?per_page=1", "latest commit lookup")
        if response.status_code == 409:
            raise EmptyRepoError("repository is empty (no commits)")
        commits = _json_body(response, "latest commit lookup")
        if not isinstance(commits, list) or not commits:
            raise EmptyRepoError("repository is empty (no commits)")
        return _parse_commit(commits[0])

    def _fetch_languages(self, base: str) -> tuple[str, ...]:
        data = self._optional_json(f"{base}/languages", "languages lookup")
        if not isinstance(data, dict):
            return ()
        return tuple(sorted(data, key=lambda name: (-_as_int(data[name]), name)))

    def _fetch_dependency_files(self, base: str, listing: Any) -> dict[str, str]:
        found: dict[str, str] = {}
        for name in _listed_dependency_files(listing):
            text = self._decode_file(self._optional_json(f"{base}/contents/{name}", f"{name} lookup"))
            if text != NOT_FOUND:
                found[name] = text
        return found

    @staticmethod
    def _decode_file(payload: Any) -> str:
        """Contents API payload -> text, or Not Found for anything unusable (9.2)."""
        if not isinstance(payload, dict) or payload.get("type") != "file":
            return NOT_FOUND
        if payload.get("encoding") != "base64" or _as_int(payload.get("size")) > MAX_FILE_BYTES:
            return NOT_FOUND
        try:
            text = base64.b64decode(payload.get("content") or "").decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return NOT_FOUND
        return text if text.strip() else NOT_FOUND


# ---- module helpers --------------------------------------------------
def _raise_if_fatal(response: requests.Response, operation: str) -> None:
    status = response.status_code
    if status == 401:
        raise DocSyncError("GitHub rejected the credentials (HTTP 401); check GITHUB_TOKEN")
    if _is_rate_limited(response):
        raise RateLimitError(_rate_limit_message(response))
    if status == 403:
        if operation_is_mandatory(operation):
            raise DocSyncError(f"GitHub access denied (HTTP 403) during {operation}")


def operation_is_mandatory(operation: str) -> bool:
    return operation in ("repository lookup", "latest commit lookup")


def _is_rate_limited(response: requests.Response) -> bool:
    if response.status_code == 429:
        return True
    return response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0"


def _rate_limit_message(response: requests.Response) -> str:
    reset = _as_int(response.headers.get("X-RateLimit-Reset"))
    if reset > 0:
        when = datetime.fromtimestamp(reset, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return f"GitHub rate limit exceeded; resets at {when}"
    retry = _as_int(response.headers.get("Retry-After"))
    if retry > 0:
        return f"GitHub rate limit exceeded; retry after {retry} seconds"
    return "GitHub rate limit exceeded; try again later"


def _json_body(response: requests.Response, operation: str) -> Any:
    if response.status_code != 200:
        raise DocSyncError(f"GitHub request failed (HTTP {response.status_code}) during {operation}")
    try:
        return response.json()
    except ValueError:
        raise DocSyncError(f"GitHub returned an unreadable response during {operation}") from None


def _parse_commit(item: Any) -> Commit:
    detail = item.get("commit") if isinstance(item, dict) else None
    if not isinstance(detail, dict):
        return Commit()
    message = _text_or_not_found(detail.get("message")).splitlines()[0]
    committer = detail.get("committer") if isinstance(detail.get("committer"), dict) else {}
    return Commit(
        sha=_text_or_not_found(item.get("sha")),
        message=message,
        date=_text_or_not_found(committer.get("date")),
    )


def _listed_dependency_files(listing: Any) -> list[str]:
    if not isinstance(listing, list):
        return []
    names = {entry.get("name") for entry in listing if isinstance(entry, dict) and entry.get("type") == "file"}
    return [name for name in DEPENDENCY_FILES if name in names]


def _license_name(value: Any) -> str:
    if not isinstance(value, dict):
        return NOT_FOUND
    spdx = value.get("spdx_id")
    if not spdx or spdx == "NOASSERTION":
        return NOT_FOUND
    return str(spdx)


def _text_or_not_found(value: Any) -> str:
    return value if isinstance(value, str) and value.strip() else NOT_FOUND


def _as_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
