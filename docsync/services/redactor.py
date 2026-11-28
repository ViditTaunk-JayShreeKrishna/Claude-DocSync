"""Best-effort secret redaction. The single output path for file, stdout, stderr and logs."""
import logging
import re
from collections.abc import Iterable

REDACTED = "[REDACTED]"
MIN_SECRET_LENGTH = 6

# Whole-match tokens, replaced entirely.
TOKEN_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{16,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"ATATT[A-Za-z0-9_=-]+"),
)
# Keep the scheme word, replace the credential.
BEARER_PATTERN = re.compile(r"\b(Bearer)\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)
BASIC_PATTERN = re.compile(r"\b(Basic)\s+[A-Za-z0-9+/]{8,}={0,2}")
# key|token|password|secret, `=` or `:` separator, optionally quoted value.
KEY_VALUE_PATTERN = re.compile(
    r"""(?P<name>[\w.-]*(?:key|token|password|secret)[\w.-]*"?)"""
    r"""(?P<sep>\s*[=:]\s*)"""
    r"""(?P<value>"[^"\n]*"|'[^'\n]*'|[^\s,;"']+)""",
    re.IGNORECASE,
)


def redact(text: str, extra_secrets: Iterable[str] = ()) -> str:
    """Replace secrets in `text` with `[REDACTED]`."""
    text = _redact_exact(text, extra_secrets)
    for pattern in TOKEN_PATTERNS:
        text = pattern.sub(REDACTED, text)
    text = BEARER_PATTERN.sub(rf"\1 {REDACTED}", text)
    text = BASIC_PATTERN.sub(rf"\1 {REDACTED}", text)
    return KEY_VALUE_PATTERN.sub(_redact_pair, text)


def _redact_exact(text: str, secrets: Iterable[str]) -> str:
    usable = {s for s in secrets if s and len(s) >= MIN_SECRET_LENGTH}
    for secret in sorted(usable, key=len, reverse=True):
        text = text.replace(secret, REDACTED)
    return text


def _redact_pair(match: re.Match) -> str:
    return f"{match.group('name')}{match.group('sep')}{REDACTED}"


class RedactingFilter(logging.Filter):
    """Logging filter that redacts the fully formatted message."""

    def __init__(self, extra_secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self.extra_secrets = tuple(extra_secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage(), self.extra_secrets)
        record.args = None
        return True
