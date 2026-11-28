"""T5: GitHub client files (root listing, README, dependency files, decoding)."""
import base64

import pytest

from docsync.services.github_client import DEPENDENCY_FILES, MAX_FILE_BYTES, GitHubClient
from tests.conftest import FakeSession, make_response

REPO = {"description": "d", "license": None}
COMMIT = [{"sha": "s", "commit": {"message": "m", "committer": {"date": "2024-01-01T00:00:00Z"}}}]


def file_payload(text: str, **over) -> dict:
    raw = base64.encodebytes(text.encode("utf-8")).decode()  # includes newlines
    payload = {"type": "file", "encoding": "base64", "size": len(text), "content": raw}
    payload.update(over)
    return payload


def listing(*names, kind="file"):
    return [{"name": n, "type": kind} for n in names]


def run(readme, root, deps=()):
    session = FakeSession([
        make_response(200, REPO), make_response(200, COMMIT), make_response(200, {"Python": 1}),
        make_response(200, root), readme, *deps,
    ])
    return GitHubClient(session=session).fetch("o", "r"), session


def test_readme_decoded_with_newlines():
    text = "# Title\n" + "line\n" * 50
    data, _ = run(make_response(200, file_payload(text)), [])
    assert data.readme == text


def test_readme_404_not_found():
    data, _ = run(make_response(404), [])
    assert data.readme == "Not Found"


def test_dependency_files_fetched_only_if_listed():
    root = listing("README.md", "package.json", "go.mod", "src")
    data, session = run(
        make_response(404), root,
        [make_response(200, file_payload('{"a": 1}')), make_response(200, file_payload("module x"))],
    )
    assert data.dependency_files == {"package.json": '{"a": 1}', "go.mod": "module x"}
    urls = [c["url"] for c in session.calls]
    assert urls[-2].endswith("/contents/package.json") and urls[-1].endswith("/contents/go.mod")
    assert not any("requirements.txt" in u for u in urls)


def test_no_probing_when_root_listing_fails():
    data, session = run(make_response(404), None)
    assert data.dependency_files == {}
    assert len(session.calls) == 5


def test_dependency_404_and_directory_named_like_file():
    root = listing("package.json") + listing("go.mod", kind="dir")
    data, session = run(make_response(404), root, [make_response(404)])
    assert data.dependency_files == {}
    assert len(session.calls) == 6


def test_listing_not_a_list():
    data, session = run(make_response(404), {"message": "x"})
    assert data.dependency_files == {}
    assert len(session.calls) == 5


@pytest.mark.parametrize("payload", [
    file_payload("x", size=MAX_FILE_BYTES + 1),
    file_payload("x", encoding="none", content=""),
    file_payload("x", type="symlink"),
    file_payload("x", type="submodule"),
    file_payload("x", content="!!!not-base64!!!"),
    [{"name": "a", "type": "file"}],
    "plain",
])
def test_unusable_payloads_are_not_found(payload):
    data, _ = run(make_response(200, payload), [])
    assert data.readme == "Not Found"


def test_non_utf8_is_not_found():
    bad = base64.b64encode(b"\xff\xfe\xfa").decode()
    data, _ = run(make_response(200, file_payload("x", content=bad)), [])
    assert data.readme == "Not Found"


def test_size_at_cap_is_decoded():
    data, _ = run(make_response(200, file_payload("ok", size=MAX_FILE_BYTES)), [])
    assert data.readme == "ok"


def test_empty_file_is_not_found():
    data, _ = run(make_response(200, file_payload("")), [])
    assert data.readme == "Not Found"


def test_unreadable_optional_json_is_not_found():
    data, _ = run(make_response(200, "not json"), [])
    assert data.readme == "Not Found"


def test_call_budget_max_11():
    root = listing(*DEPENDENCY_FILES)
    deps = [make_response(200, file_payload(f"content {n}")) for n in DEPENDENCY_FILES]
    data, session = run(make_response(200, file_payload("# R")), root, deps)
    assert len(session.calls) == 11
    assert set(data.dependency_files) == set(DEPENDENCY_FILES)
    assert session.timeouts() == [15] * 11
