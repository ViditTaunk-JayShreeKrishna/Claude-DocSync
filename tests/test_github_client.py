"""T4: GitHub client core (repo, commit, languages, license, status mapping)."""
import pytest
import requests

from docsync.errors import (
    DocSyncError,
    EmptyRepoError,
    NetworkError,
    RateLimitError,
    RepoNotFoundError,
)
from docsync.services.github_client import TIMEOUT, GitHubClient
from tests.conftest import FakeSession, make_response

FAKE_TOKEN = "ghp_FAKEFAKEFAKEFAKEFAKEFAKEFAKE000000"
REPO = {"description": "A demo", "license": {"spdx_id": "MIT"}}
COMMIT = [{"sha": "abc123", "commit": {"message": "Fix bug\n\nbody", "committer": {"date": "2024-01-02T03:04:05Z"}}}]


def happy(extra=()):
    """repo, commit, languages, listing (empty), readme 404."""
    return [
        make_response(200, REPO),
        make_response(200, COMMIT),
        make_response(200, {"Python": 100, "Shell": 500}),
        make_response(200, []),
        make_response(404),
        *extra,
    ]


def fetch(responses, token=None):
    session = FakeSession(responses)
    return GitHubClient(session=session, token=token).fetch("octo", "demo"), session


def test_core_fields_and_order():
    data, session = fetch(happy())
    assert data.description == "A demo"
    assert data.license == "MIT"
    assert data.languages == ("Shell", "Python")
    assert (data.commit.sha, data.commit.message, data.commit.date) == ("abc123", "Fix bug", "2024-01-02T03:04:05Z")
    urls = [c["url"] for c in session.calls]
    assert urls[0].endswith("/repos/octo/demo")
    assert "/commits?per_page=1" in urls[1]
    assert urls[2].endswith("/languages")


def test_timeout_on_every_call():
    _, session = fetch(happy())
    assert session.timeouts() == [TIMEOUT] * len(session.calls)
    assert TIMEOUT == 15


def test_bearer_header_only_with_token():
    _, with_token = fetch(happy(), token=FAKE_TOKEN)
    assert all(c["headers"]["Authorization"] == f"Bearer {FAKE_TOKEN}" for c in with_token.calls)
    _, without = fetch(happy())
    assert all("Authorization" not in c["headers"] for c in without.calls)


@pytest.mark.parametrize("lic", [None, {"spdx_id": "NOASSERTION"}, {"spdx_id": None}])
def test_license_not_found(lic):
    responses = happy()
    responses[0] = make_response(200, {"description": None, "license": lic})
    data, _ = fetch(responses)
    assert data.license == "Not Found"
    assert data.description == "Not Found"


def test_repo_404():
    with pytest.raises(RepoNotFoundError) as err:
        fetch([make_response(404, {"message": "secret body"})])
    assert "404" in str(err.value) and "secret body" not in str(err.value)


def test_empty_repo_409_and_empty_list():
    with pytest.raises(EmptyRepoError):
        fetch([make_response(200, REPO), make_response(409)])
    with pytest.raises(EmptyRepoError):
        fetch([make_response(200, REPO), make_response(200, [])])


def test_empty_repo_fails_fast():
    session = FakeSession([make_response(200, REPO), make_response(409)])
    with pytest.raises(EmptyRepoError):
        GitHubClient(session=session).fetch("octo", "demo")
    assert len(session.calls) == 2


def test_401_message_has_no_token():
    with pytest.raises(DocSyncError) as err:
        fetch([make_response(401, {"message": FAKE_TOKEN})], token=FAKE_TOKEN)
    assert "401" in str(err.value) and FAKE_TOKEN not in str(err.value)


def test_rate_limit_403_with_utc_reset():
    resp = make_response(403, {}, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1700000000"})
    with pytest.raises(RateLimitError, match="2023-11-14T22:13:20Z"):
        fetch([resp])


def test_rate_limit_429_retry_after():
    with pytest.raises(RateLimitError, match="retry after 30 seconds"):
        fetch([make_response(429, {}, {"Retry-After": "30"})])


def test_rate_limit_without_headers():
    with pytest.raises(RateLimitError, match="try again later"):
        fetch([make_response(429)])


def test_other_403_is_access_denied_not_rate_limit():
    with pytest.raises(DocSyncError) as err:
        fetch([make_response(403, {"message": "body text"}, {"X-RateLimit-Remaining": "5"})])
    assert not isinstance(err.value, RateLimitError)
    assert "403" in str(err.value) and "body text" not in str(err.value)


def test_other_error_status_on_mandatory_call():
    with pytest.raises(DocSyncError, match="HTTP 500"):
        fetch([make_response(500, "oops")])
    with pytest.raises(DocSyncError, match="HTTP 500"):
        fetch([make_response(200, REPO), make_response(500)])


def test_unreadable_json_on_mandatory_call():
    with pytest.raises(DocSyncError, match="unreadable"):
        fetch([make_response(200, "not json")])


@pytest.mark.parametrize("exc", [requests.ConnectTimeout("http://x?token=SECRET"), requests.ConnectionError("SECRET")])
def test_network_error_uses_class_name_only(exc):
    with pytest.raises(NetworkError) as err:
        fetch([exc])
    assert type(exc).__name__ in str(err.value)
    assert "SECRET" not in str(err.value)


def test_optional_failures_degrade_to_not_found():
    responses = [
        make_response(200, REPO),
        make_response(200, COMMIT),
        make_response(500),
        make_response(403),
        make_response(404),
    ]
    data, _ = fetch(responses)
    assert data.languages == ()
    assert data.readme == "Not Found"
    assert data.dependency_files == {}


@pytest.mark.parametrize("status,headers", [(401, {}), (429, {}), (403, {"X-RateLimit-Remaining": "0"})])
def test_optional_call_still_aborts_on_auth_and_rate_limit(status, headers):
    responses = [make_response(200, REPO), make_response(200, COMMIT), make_response(status, {}, headers)]
    with pytest.raises(DocSyncError):
        fetch(responses)


def test_optional_call_aborts_on_network_error():
    responses = [make_response(200, REPO), make_response(200, COMMIT), requests.ReadTimeout("x")]
    with pytest.raises(NetworkError):
        fetch(responses)


def test_malformed_commit_payload_gives_not_found_fields():
    responses = happy()
    responses[1] = make_response(200, [{"sha": "x"}])
    data, _ = fetch(responses)
    assert data.commit.message == "Not Found"


def test_languages_non_dict_is_empty():
    responses = happy()
    responses[2] = make_response(200, [])
    data, _ = fetch(responses)
    assert data.languages == ()


@pytest.mark.parametrize("message,expected", [("\n\nLeading blank\nbody", "Leading blank"), ("   ", "Not Found"), (None, "Not Found")])
def test_commit_message_first_nonblank_line_or_not_found(message, expected):
    responses = happy()
    commit = [{"sha": "x", "commit": {"message": message, "committer": {"date": "2024-01-02T03:04:05Z"}}}]
    responses[1] = make_response(200, commit)
    data, _ = fetch(responses)
    assert data.commit.message == expected
