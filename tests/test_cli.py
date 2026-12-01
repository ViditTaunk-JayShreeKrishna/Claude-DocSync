"""T9: scenarios S1-S9 end to end through cli.main with a FakeSession (offline)."""
import re

import requests

from docsync import cli
from tests.conftest import FakeSession, github_responses, make_response

SECTIONS = ["Overview", "Tech Stack", "Setup", "Usage", "Dependencies", "Tests", "License", "Last Updated"]
GH_TOKEN = "ghp_" + "A1b2C3d4E5" * 3 + "F6g7H8"  # fake, 36 chars after prefix
CONF_TOKEN = "fake-confluence-token-123"
CONF_EMAIL = "someone@example.com"
CONF_ENV = {
    "CONFLUENCE_BASE_URL": "https://example.atlassian.net/wiki",
    "CONFLUENCE_EMAIL": CONF_EMAIL,
    "CONFLUENCE_API_TOKEN": CONF_TOKEN,
    "CONFLUENCE_SPACE_KEY": "DOC",
}


def run(argv, env, session):
    return cli.main(argv, env=env, session_factory=lambda: session)


def assert_clean(streams, *secrets):
    for text in streams:
        assert "Traceback" not in text
        for secret in secrets:
            assert secret not in text


def headings(text):
    return re.findall(r"^## (.+)$", text, re.M)


def test_s1_happy_path(tmp_path, capsys):
    session = FakeSession(github_responses())
    assert run(["o/repo", "--out", str(tmp_path)], {}, session) == 0
    text = (tmp_path / "repo-documentation.md").read_text(encoding="utf-8")
    assert headings(text) == SECTIONS
    assert "A demo" in text and "MIT" in text and "Python" in text and "requests" in text
    assert "pip install x" in text and "2024-05-01" in text
    assert "repo-documentation.md" in capsys.readouterr().out
    assert all(t == 15 for t in session.timeouts())


def test_s2_missing_data(tmp_path):
    info = {"description": None, "license": None}
    session = FakeSession(github_responses(readme=None, info=info, with_deps=False))
    assert run(["o/repo", "--out", str(tmp_path)], {}, session) == 0
    text = (tmp_path / "repo-documentation.md").read_text(encoding="utf-8")
    for name in ("Overview", "License", "Setup", "Usage", "Tests", "Dependencies"):
        assert re.search(rf"## {name}\n+Not Found\n", text), name


def test_s3_secret_redaction_in_file_and_forced_error(tmp_path, capsys):
    readme = f"# T\n## Install\npassword = hunter2\ntoken {GH_TOKEN}\n"
    env = {"GITHUB_TOKEN": GH_TOKEN}
    session = FakeSession(github_responses(readme=readme))
    assert run(["o/repo", "--out", str(tmp_path)], env, session) == 0
    text = (tmp_path / "repo-documentation.md").read_text(encoding="utf-8")
    assert "[REDACTED]" in text
    out = capsys.readouterr()
    assert_clean([text, out.out, out.err], GH_TOKEN, "hunter2")
    # forced error with the token in env: message must not leak it
    session = FakeSession([make_response(401)])
    assert run(["o/repo", "--out", str(tmp_path)], env, session) == 1
    out = capsys.readouterr()
    assert out.err.startswith("Error:")
    assert_clean([out.out, out.err], GH_TOKEN, "hunter2")


def test_s4_invalid_input(tmp_path, capsys):
    session = FakeSession()
    assert run(["not-a-repo", "--out", str(tmp_path)], {}, session) == 2
    err = capsys.readouterr().err
    assert err.startswith("Error:") and err.count("\n") == 1 and "Traceback" not in err
    assert session.calls == [] and list(tmp_path.iterdir()) == []


def test_s5_missing_repo(tmp_path, capsys):
    session = FakeSession([make_response(404)])
    assert run(["o/repo", "--out", str(tmp_path)], {}, session) == 1
    err = capsys.readouterr().err
    assert err.startswith("Error:") and "not found" in err and err.count("\n") == 1
    assert list(tmp_path.iterdir()) == []


def test_s6_rate_limit_and_network(tmp_path, capsys):
    limited = make_response(403, {}, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1700000000"})
    cases = [([limited], "rate limit"), ([requests.Timeout("boom")], "network"),
             ([requests.ConnectionError("boom")], "network")]
    for responses, word in cases:
        session = FakeSession(responses)
        assert run(["o/repo", "--out", str(tmp_path)], {}, session) == 1
        err = capsys.readouterr().err
        assert err.startswith("Error:") and word in err.lower()
        assert err.count("\n") == 1 and "Traceback" not in err
        assert all(t == 15 for t in session.timeouts())


def test_s7_empty_repo(tmp_path, capsys):
    session = FakeSession([make_response(200, {"description": "d"}), make_response(200, [])])
    assert run(["o/repo", "--out", str(tmp_path)], {}, session) == 1
    err = capsys.readouterr().err
    assert err.startswith("Error:") and "empty" in err


def test_s8_publish_create_then_update(tmp_path, capsys):
    links = {"base": "https://example.atlassian.net/wiki", "webui": "/spaces/DOC/pages/7"}
    created = make_response(200, {"id": "7", "_links": links})
    session = FakeSession(github_responses() + [make_response(200, {"results": []}), created])
    assert run(["o/repo", "--publish", "--out", str(tmp_path)], CONF_ENV, session) == 0
    assert capsys.readouterr().out.count("https://example.atlassian.net/wiki/spaces/DOC/pages/7") == 1
    assert session.calls[-1]["method"] == "POST"

    page = {"id": "7", "title": "repo Documentation", "version": {"number": 3}}
    session = FakeSession(github_responses() + [make_response(200, {"results": [page]}),
                                                make_response(200, {"id": "7"})])
    assert run(["o/repo", "--publish", "--out", str(tmp_path)], CONF_ENV, session) == 0
    out = capsys.readouterr()
    assert "pageId=7" in out.out
    assert session.calls[-1]["method"] == "PUT" and session.calls[-1]["json"]["version"]["number"] == 4
    assert all(t == 15 for t in session.timeouts())
    assert_clean([out.out, out.err], CONF_TOKEN)


def test_s9_publish_without_credentials(tmp_path, capsys):
    env = {k: v for k, v in CONF_ENV.items() if k != "CONFLUENCE_API_TOKEN"}
    session = FakeSession(github_responses())
    assert run(["o/repo", "--publish", "--out", str(tmp_path)], env, session) == 1
    assert (tmp_path / "repo-documentation.md").exists()
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "CONFLUENCE_API_TOKEN" in err
    assert CONF_EMAIL not in err
    assert all("atlassian" not in c["url"] for c in session.calls)
