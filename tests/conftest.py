"""Shared offline test helpers: a recording fake session and canned responses."""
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
