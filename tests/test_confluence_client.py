import pytest
import requests

from docsync.errors import ConfigError, PublishError
from docsync.models import PublishResult
from docsync.services.confluence_client import TIMEOUT, ConfluenceClient, markdown_to_storage
from tests.conftest import FakeSession, make_response

BASE = "https://example.atlassian.net"
TOKEN = "fake-token-abc123XYZ"
EMAIL = "someone@example.com"
TITLE = "demo Documentation"


def client(responses):
    session = FakeSession(responses)
    return ConfluenceClient(BASE + "/wiki/", EMAIL, TOKEN, "DOC", session=session), session


def found(*pages):
    return make_response(200, {"results": list(pages)})


def page(pid="42", title=TITLE, version=3):
    return {"id": pid, "title": title, "version": {"number": version}}


def test_create_returns_url_from_links():
    created = {"id": "7", "_links": {"base": BASE + "/wiki", "webui": "/spaces/DOC/pages/7"}}
    c, s = client([found(), make_response(200, created)])
    assert c.publish(TITLE, "# Hi") == PublishResult(BASE + "/wiki/spaces/DOC/pages/7", True)
    post = s.calls[1]
    assert post["method"] == "POST" and post["url"] == BASE + "/wiki/rest/api/content"
    assert post["json"]["space"] == {"key": "DOC"} and post["json"]["title"] == TITLE
    assert "<h1>Hi</h1>" in post["json"]["body"]["storage"]["value"]


def test_url_fallback_uses_page_id():
    c, _ = client([found(), make_response(200, {"id": "9"})])
    assert c.publish(TITLE, "x").url == BASE + "/wiki/pages/viewpage.action?pageId=9"


def test_update_increments_version():
    c, s = client([found(page()), make_response(200, {"id": "42"})])
    result = c.publish(TITLE, "x")
    assert result.created is False
    put = s.calls[1]
    assert put["method"] == "PUT" and put["url"].endswith("/rest/api/content/42")
    assert put["json"]["version"] == {"number": 4}


def test_find_uses_params_dict_and_exact_title_filter():
    c, s = client([found(page("1", "demo Documentation extra")), make_response(200, {"id": "5"})])
    assert c.publish(TITLE, "x").created is True
    assert s.calls[0]["params"] == {
        "title": TITLE, "spaceKey": "DOC", "type": "page", "expand": "version"}
    assert s.calls[0]["auth"] == (EMAIL, TOKEN)


def test_multiple_hits_raise():
    c, _ = client([found(page("1"), page("2"))])
    with pytest.raises(PublishError, match="multiple"):
        c.publish(TITLE, "x")


def test_missing_version_raises():
    c, _ = client([found({"id": "1", "title": TITLE})])
    with pytest.raises(PublishError):
        c.publish(TITLE, "x")


def test_trashed_title_400_on_create():
    c, _ = client([found(), make_response(400, "title SECRET-BODY")])
    with pytest.raises(PublishError, match="HTTP 400") as info:
        c.publish(TITLE, "x")
    assert "SECRET-BODY" not in str(info.value)


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_redirect_refused(status):
    c, s = client([make_response(status, "", {"Location": "http://evil.example"})])
    with pytest.raises(PublishError, match=f"HTTP {status}") as info:
        c.publish(TITLE, "x")
    assert "evil" not in str(info.value)
    assert s.calls[0]["allow_redirects"] is False


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 500, 503])
def test_status_mapping_carries_code_and_operation_only(status):
    c, _ = client([make_response(status, f"body {TOKEN}")])
    with pytest.raises(PublishError) as info:
        c.publish(TITLE, "x")
    assert f"HTTP {status}" in str(info.value) and "find page" in str(info.value)
    assert TOKEN not in str(info.value)


def test_update_conflict_409():
    c, _ = client([found(page()), make_response(409, "conflict")])
    with pytest.raises(PublishError, match="HTTP 409.*update page"):
        c.publish(TITLE, "x")


def test_timeout_and_redirect_flags_on_every_call():
    c, s = client([found(page()), make_response(200, {"id": "42"})])
    c.publish(TITLE, "x")
    assert s.timeouts() == [TIMEOUT, TIMEOUT] == [15, 15]
    assert all(call["allow_redirects"] is False for call in s.calls)


def test_request_exception_has_no_secret():
    exc = requests.ConnectTimeout(f"failed with {TOKEN} {EMAIL}")
    c, _ = client([exc])
    with pytest.raises(PublishError, match="ConnectTimeout") as info:
        c.publish(TITLE, "x")
    assert TOKEN not in str(info.value) and EMAIL not in str(info.value)


def test_invalid_json_response():
    c, _ = client([make_response(200, "not json")])
    with pytest.raises(PublishError):
        c.publish(TITLE, "x")


def test_non_dict_json_treated_as_empty():
    c, _ = client([make_response(200, []), make_response(200, [])])
    assert c.publish(TITLE, "x").url == "Not Found"


def test_bad_base_url_raises_config_error():
    with pytest.raises(ConfigError):
        ConfluenceClient("http://example.com", EMAIL, TOKEN, "DOC")


def test_default_session_is_created():
    assert ConfluenceClient(BASE, EMAIL, TOKEN, "DOC")._session is not None


def test_raw_html_is_escaped():
    readme = (
        "<script>alert(1)</script>\n\n"
        '<ac:structured-macro ac:name="html">\n\n'
        "<div>unclosed\n\ntext <b>bold</b> & more"
    )
    body = markdown_to_storage(readme)
    assert "<script" not in body and "<ac:" not in body and "<div" not in body
    assert "&lt;script&gt;" in body and "&lt;ac:structured-macro" in body
    assert "<b>" not in body


def test_fenced_code_stays_literal():
    body = markdown_to_storage("```\n<ac:structured-macro>\n```")
    assert "<ac:" not in body and "&lt;ac:structured-macro&gt;" in body
