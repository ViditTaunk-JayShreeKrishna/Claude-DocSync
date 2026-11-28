import pytest
import requests

from tests.conftest import FakeSession, make_response


def test_fake_session_records_calls_and_timeout():
    session = FakeSession([make_response(200, {"a": 1}), make_response(201, {})])
    first = session.get("https://x/y", params={"q": "1"}, timeout=15)
    session.post("https://x/z", json={"k": "v"}, timeout=15)
    assert first.json() == {"a": 1}
    assert [c["method"] for c in session.calls] == ["GET", "POST"]
    assert session.calls[0]["params"] == {"q": "1"}
    assert session.timeouts() == [15, 15]


def test_fake_session_missing_timeout_is_visible():
    session = FakeSession([make_response()])
    session.put("https://x")
    assert session.timeouts() == [None]


def test_fake_session_raises_queued_exception():
    session = FakeSession([requests.ConnectTimeout()])
    with pytest.raises(requests.ConnectTimeout):
        session.get("https://x", timeout=15)


def test_make_response_headers_and_text_body():
    response = make_response(403, "plain", {"X-RateLimit-Remaining": "0"})
    assert response.status_code == 403
    assert response.text == "plain"
    assert response.headers["X-RateLimit-Remaining"] == "0"
