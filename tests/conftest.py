"""Shared offline test helpers: a recording fake session and canned responses."""
import base64
import json
from typing import Any

import requests


def make_response(status: int = 200, body: Any = None, headers: dict | None = None) -> requests.Response:
    """Build a canned requests.Response; dict/list bodies are JSON encoded."""
    response = requests.Response()
    response.status_code = status
    raw = body if isinstance(body, (str, bytes)) else json.dumps(body if body is not None else {})
    response._content = raw.encode("utf-8") if isinstance(raw, str) else raw
    response.headers.update(headers or {})
    return response


class FakeSession:
    """Records every call (method, url, kwargs) and returns queued responses.

    A queued item that is an Exception instance is raised instead of returned.
    """

    def __init__(self, responses: list | None = None) -> None:
        self.responses = list(responses or [])
        self.calls: list[dict] = []
        self.headers: dict = {}
        self.auth = None

    def _record(self, method: str, url: str, kwargs: dict) -> requests.Response:
        self.calls.append({"method": method, "url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get(self, url: str, **kwargs: Any) -> requests.Response:
        return self._record("GET", url, kwargs)

    def post(self, url: str, **kwargs: Any) -> requests.Response:
        return self._record("POST", url, kwargs)

    def put(self, url: str, **kwargs: Any) -> requests.Response:
        return self._record("PUT", url, kwargs)

    def timeouts(self) -> list:
        return [call.get("timeout") for call in self.calls]


# ---- shared GitHub fixtures (used by the CLI scenario and unit tests) ----
README = "# T\n## Install\npip install x\n## Usage\nrun it\n## Tests\npytest\n"
COMMIT = [{"sha": "abc123", "commit": {"message": "msg\nbody", "committer": {"date": "2024-05-01T10:00:00Z"}}}]


def file_payload(text: str, **over: Any) -> dict:
    """Contents API payload for a file; keyword arguments override fields."""
    raw = base64.encodebytes(text.encode("utf-8")).decode()  # includes newlines
    payload = {"type": "file", "encoding": "base64", "size": len(text), "content": raw}
    payload.update(over)
    return payload


def github_responses(readme=README, info=None, with_deps=True) -> list:
    """Canned responses for one full GitHub fetch, in call order."""
    info = info or {"description": "A demo", "license": {"spdx_id": "MIT", "name": "MIT License"}}
    root = [{"name": "requirements.txt", "type": "file"}] if with_deps else []
    readme_resp = make_response(200, file_payload(readme)) if readme else make_response(404)
    responses = [
        make_response(200, info), make_response(200, COMMIT), make_response(200, {"Python": 900, "Shell": 10}),
        make_response(200, root), readme_resp,
    ]
    if with_deps:
        responses.append(make_response(200, file_payload("requests==2.0\n")))
    return responses
