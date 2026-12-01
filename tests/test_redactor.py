import logging

import pytest

from docsync.services.redactor import RedactingFilter, redact

# Fake tokens only; none of these are real credentials.
FAKE_GH = "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"


@pytest.mark.parametrize("prefix", ["ghp_", "gho_", "ghu_", "ghs_", "ghr_"])
def test_github_token_prefixes(prefix):
    out = redact(f"x {prefix}{FAKE_GH} y")
    assert out == "x [REDACTED] y"


def test_github_fine_grained_pat():
    out = redact("t=github_pat_11AAAAAAA0abcdefghijkl_ZZZZZZZZZZZZZZ end")
    assert "github_pat_" not in out
    assert "[REDACTED]" in out


def test_aws_access_key():
    assert redact("id AKIAABCDEFGHIJKLMNOP.") == "id [REDACTED]."


def test_atlassian_token():
    out = redact("use ATATT3xFfGF0abc_def=ghi-jkl now")
    assert out == "use [REDACTED] now"


def test_bearer_token():
    assert redact("Authorization: Bearer abc.def-123_xyz==") == "Authorization: Bearer [REDACTED]"


def test_basic_credentials():
    assert redact("Authorization: Basic dXNlcjpwYXNzd29yZA==") == "Authorization: Basic [REDACTED]"


@pytest.mark.parametrize("line,expected", [
    ("api_key = abc123xyz", "api_key = [REDACTED]"),
    ("token: abc123xyz", "token: [REDACTED]"),
    ("PASSWORD=hunter2", "PASSWORD=[REDACTED]"),
    ("secret = 'my secret value'", "secret = [REDACTED]"),
    ('"password": "p@ss w0rd"', '"password": [REDACTED]'),
    ("MY_SECRET_KEY=zzz", "MY_SECRET_KEY=[REDACTED]"),
])
def test_key_value_pairs(line, expected):
    assert redact(line) == expected


def test_plain_text_unchanged():
    text = "## Overview\nA tool that syncs docs. Not Found stays."
    assert redact(text) == text


def test_multiple_secrets_in_one_text():
    out = redact(f"ghp_{FAKE_GH} and Bearer abcdefgh and password=xyz")
    assert out.count("[REDACTED]") == 3


def test_exact_value_without_pattern_match():
    out = redact("the value is s3cr3tvalue here", extra_secrets=["s3cr3tvalue"])
    assert out == "the value is [REDACTED] here"


def test_exact_value_shorter_than_six_is_ignored():
    assert redact("abc12 here", extra_secrets=["abc12"]) == "abc12 here"


def test_exact_value_six_chars_is_used():
    assert redact("abc123 here", extra_secrets=["abc123"]) == "[REDACTED] here"


def test_exact_values_empty_and_overlapping():
    out = redact("xx longsecret99 yy", extra_secrets=["", "longsecret", "longsecret99"])
    assert out == "xx [REDACTED] yy"


def test_exact_value_is_literal_not_regex():
    assert redact("a.b+c* ok", extra_secrets=["a.b+c*"]) == "[REDACTED] ok"
    assert redact("aXbbbc* ok", extra_secrets=["a.b+c*"]) == "aXbbbc* ok"


def test_logging_filter_redacts_message_and_args():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "token %s", ("abcsecret1",), None)
    assert RedactingFilter(["abcsecret1"]).filter(record) is True
    assert record.getMessage() == "token [REDACTED]"


def test_logging_filter_on_real_logger(caplog):
    logger = logging.getLogger("docsync.test")
    flt = RedactingFilter(["s3cr3tvalue"])
    caplog.handler.addFilter(flt)
    try:
        with caplog.at_level(logging.INFO, logger="docsync.test"):
            logger.info("got s3cr3tvalue and ghp_%s", FAKE_GH)
    finally:
        caplog.handler.removeFilter(flt)
    assert "s3cr3tvalue" not in caplog.text
    assert FAKE_GH not in caplog.text
    assert "[REDACTED]" in caplog.text
