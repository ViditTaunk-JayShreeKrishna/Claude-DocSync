import pytest

from docsync.errors import ConfigError, InvalidInputError
from docsync.validation import (
    normalise_base_url, output_filename, require_confluence_env, validate_repo,
)

FULL_ENV = {
    "CONFLUENCE_BASE_URL": "https://x.atlassian.net",
    "CONFLUENCE_EMAIL": "a@example.com",
    "CONFLUENCE_API_TOKEN": "tok-secret-value",
    "CONFLUENCE_SPACE_KEY": "KEY",
}


def test_valid_repo():
    assert validate_repo("octo-cat/Hello_World.py") == ("octo-cat", "Hello_World.py")


@pytest.mark.parametrize("bad", [
    "", "noslash", "a/b/c", "a/", "/b", "a b/c", "a/b c", "a/b?x=1", "a/b#f", "../x",
    "a/..", "./b", "a/.", "a/repo.", "a/b\n", "é/b",
])
def test_invalid_repo(bad):
    with pytest.raises(InvalidInputError):
        validate_repo(bad)


def test_confluence_env_ok():
    assert require_confluence_env(FULL_ENV) == FULL_ENV


@pytest.mark.parametrize("name", list(FULL_ENV))
def test_confluence_env_missing_names_variable_only(name):
    env = {k: v for k, v in FULL_ENV.items() if k != name}
    with pytest.raises(ConfigError) as exc:
        require_confluence_env(env)
    assert name in str(exc.value)
    assert "tok-secret-value" not in str(exc.value)


def test_confluence_env_empty_value_counts_missing():
    with pytest.raises(ConfigError):
        require_confluence_env({**FULL_ENV, "CONFLUENCE_EMAIL": ""})


@pytest.mark.parametrize("raw,expected", [
    ("https://x.atlassian.net", "https://x.atlassian.net"),
    ("https://x.atlassian.net/", "https://x.atlassian.net"),
    ("https://x.atlassian.net/wiki", "https://x.atlassian.net"),
    ("https://x.atlassian.net/wiki/", "https://x.atlassian.net"),
    ("https://host.example/confluence/wiki//", "https://host.example/confluence"),
    ("  https://x.atlassian.net  ", "https://x.atlassian.net"),
])
def test_base_url_normalised(raw, expected):
    assert normalise_base_url(raw) == expected


@pytest.mark.parametrize("bad", [
    "http://x.atlassian.net", "ftp://x", "https://", "", "x.atlassian.net",
    "https://user:pw@x.atlassian.net", "https://x.atlassian.net?a=1",
    "https://x.atlassian.net#frag",
])
def test_base_url_rejected_without_echo(bad):
    with pytest.raises(ConfigError) as exc:
        normalise_base_url(bad)
    assert str(exc.value) == "CONFLUENCE_BASE_URL must be an https URL"


def test_output_filename_plain():
    assert output_filename("repo") == "repo-documentation.md"


@pytest.mark.parametrize("repo", ["con", "CON", "nul.js", "Aux.x", "com1", "LPT9.txt", "prn"])
def test_output_filename_reserved(repo):
    assert output_filename(repo) == f"_{repo}-documentation.md"


@pytest.mark.parametrize("repo", ["console", "com10", "lpt0", "my.con"])
def test_output_filename_not_reserved(repo):
    assert output_filename(repo) == f"{repo}-documentation.md"
