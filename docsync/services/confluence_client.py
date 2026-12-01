"""Confluence Cloud publisher: create or update one page (FR-11, FR-12)."""
import markdown
import requests

from docsync.errors import PublishError
from docsync.models import NOT_FOUND, PublishResult
from docsync.validation import normalise_base_url

TIMEOUT = 15
CONTENT_PATH = "/wiki/rest/api/content"


def markdown_to_storage(text: str) -> str:
    """Convert Markdown to storage HTML with raw HTML escaped (architecture 9.3)."""
    md = markdown.Markdown(extensions=["fenced_code", "tables"])
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    return md.convert(text)


class ConfluenceClient:
    def __init__(self, base_url: str, email: str, token: str, space: str, session=None) -> None:
        self.base = normalise_base_url(base_url)
        self.space = space
        self._auth = (email, token)
        self._session = session if session is not None else requests.Session()

    def publish(self, title: str, markdown_text: str) -> PublishResult:
        """Create the page, or update it with version+1 when the title exists."""
        body = markdown_to_storage(markdown_text)
        existing = self._find_page(title)
        if existing is None:
            return self._create(title, body)
        return self._update(existing, title, body)

    def _find_page(self, title: str) -> dict | None:
        params = {"title": title, "spaceKey": self.space, "type": "page", "expand": "version"}
        data = self._send("GET", self.base + CONTENT_PATH, "find page", params=params)
        hits = [page for page in data.get("results", []) if page.get("title") == title]
        if len(hits) > 1:
            raise PublishError("multiple Confluence pages share the title")
        return hits[0] if hits else None

    def _create(self, title: str, body: str) -> PublishResult:
        payload = {
            "type": "page",
            "title": title,
            "space": {"key": self.space},
            "body": {"storage": {"value": body, "representation": "storage"}},
        }
        data = self._send("POST", self.base + CONTENT_PATH, "create page", json=payload)
        return PublishResult(url=self._page_url(data), created=True)

    def _update(self, page: dict, title: str, body: str) -> PublishResult:
        version = page.get("version", {}).get("number")
        if not isinstance(version, int):
            raise PublishError("Confluence page version not found")
        payload = {
            "type": "page",
            "title": title,
            "version": {"number": version + 1},
            "body": {"storage": {"value": body, "representation": "storage"}},
        }
        url = f"{self.base}{CONTENT_PATH}/{page['id']}"
        data = self._send("PUT", url, "update page", json=payload)
        return PublishResult(url=self._page_url(data), created=False)

    def _send(self, method: str, url: str, operation: str, **kwargs) -> dict:
        call = getattr(self._session, method.lower())
        try:
            response = call(url, auth=self._auth, timeout=TIMEOUT, allow_redirects=False, **kwargs)
        except requests.RequestException as exc:
            raise PublishError(f"network error ({type(exc).__name__}) during {operation}") from None
        _check_status(response.status_code, operation)
        return _json_or_empty(response)

    def _page_url(self, data: dict) -> str:
        links = data.get("_links", {})
        if links.get("base") and links.get("webui"):
            return links["base"] + links["webui"]
        if data.get("id"):
            return f"{self.base}/wiki/pages/viewpage.action?pageId={data['id']}"
        return NOT_FOUND


def _check_status(status: int, operation: str) -> None:
    if status >= 400:
        raise PublishError(f"Confluence request failed (HTTP {status}) during {operation}")
    if status >= 300:
        raise PublishError(f"Confluence redirect refused (HTTP {status}) during {operation}")


def _json_or_empty(response) -> dict:
    try:
        data = response.json()
    except ValueError:
        raise PublishError("Confluence returned an invalid response") from None
    return data if isinstance(data, dict) else {}
