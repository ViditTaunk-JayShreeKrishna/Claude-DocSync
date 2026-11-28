"""Input and configuration validation. Never echoes secret values."""
import re
from collections.abc import Mapping
from urllib.parse import SplitResult, urlsplit

from docsync.errors import ConfigError, InvalidInputError

REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
CONFLUENCE_VARS = (
    "CONFLUENCE_BASE_URL",
    "CONFLUENCE_EMAIL",
    "CONFLUENCE_API_TOKEN",
    "CONFLUENCE_SPACE_KEY",
)
RESERVED_NAMES = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)


def validate_repo(value: str) -> tuple[str, str]:
    """Return (owner, repo) or raise InvalidInputError (FR-2 plus section 9.5)."""
    if not REPO_PATTERN.match(value):
        raise InvalidInputError("repository must be in the form owner/repo")
    owner, repo = value.split("/")
    if owner in (".", "..") or repo in (".", "..") or repo.endswith("."):
        raise InvalidInputError("repository must be in the form owner/repo")
    return owner, repo


def require_confluence_env(env: Mapping[str, str]) -> dict[str, str]:
    """Return the four Confluence settings or raise ConfigError naming the first missing one."""
    for name in CONFLUENCE_VARS:
        if not env.get(name):
            raise ConfigError(f"{name} is not set")
    return {name: env[name] for name in CONFLUENCE_VARS}


def normalise_base_url(url: str) -> str:
    """Validate an https base URL and strip trailing slashes and a trailing /wiki (9.4)."""
    parts = urlsplit(url.strip())
    if not _is_plain_https(parts):
        raise ConfigError("CONFLUENCE_BASE_URL must be an https URL")
    path = parts.path.rstrip("/")
    if path.endswith("/wiki"):
        path = path[: -len("/wiki")]
    return f"https://{parts.netloc}{path}"


def _is_plain_https(parts: SplitResult) -> bool:
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and "@" not in parts.netloc
        and not parts.query
        and not parts.fragment
    )


def output_filename(repo: str) -> str:
    """Return `<repo>-documentation.md`, prefixed with `_` for Windows device names."""
    name = f"{repo}-documentation.md"
    if repo.split(".", 1)[0].upper() in RESERVED_NAMES:
        return f"_{name}"
    return name
