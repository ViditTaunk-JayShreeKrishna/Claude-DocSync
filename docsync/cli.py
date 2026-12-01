"""CLI: the only module that touches argv, os.environ, stdout, stderr and the filesystem."""
import argparse
import logging
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import requests

from docsync.errors import DocSyncError, InvalidInputError, OutputError
from docsync.services import doc_generator
from docsync.services.confluence_client import ConfluenceClient
from docsync.services.github_client import GitHubClient
from docsync.services.redactor import RedactingFilter, redact
from docsync.validation import output_filename, require_confluence_env, validate_repo

SECRET_ENV_VARS = ("GITHUB_TOKEN", "CONFLUENCE_API_TOKEN", "CONFLUENCE_EMAIL")
DEFAULT_OUT = "output"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise InvalidInputError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="run.py", description="Generate repository documentation from GitHub.")
    parser.add_argument("repo", metavar="owner/repo", help="GitHub repository, e.g. psf/requests")
    parser.add_argument("--publish", action="store_true", help="also publish the page to Confluence")
    parser.add_argument("--out", default=DEFAULT_OUT, metavar="DIR", help="output directory (default: output)")
    return parser


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _write_output(directory: Path, filename: str, content: str) -> Path:
    path = directory / filename
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except OSError as exc:
        raise OutputError(f"cannot write output file {path} ({type(exc).__name__})") from None
    return path


def _publish(env: Mapping[str, str], repo: str, content: str, factory: Callable) -> str:
    settings = require_confluence_env(env)
    client = ConfluenceClient(
        settings["CONFLUENCE_BASE_URL"],
        settings["CONFLUENCE_EMAIL"],
        settings["CONFLUENCE_API_TOKEN"],
        settings["CONFLUENCE_SPACE_KEY"],
        session=factory(),
    )
    return client.publish(f"{repo} Documentation", content).url


def _run(args: argparse.Namespace, env: Mapping[str, str], secrets: list[str], factory: Callable) -> list[str]:
    owner, repo = validate_repo(args.repo)
    data = GitHubClient(session=factory(), token=env.get("GITHUB_TOKEN") or None).fetch(owner, repo)
    content = redact(doc_generator.render(data), secrets)
    path = _write_output(Path(args.out), output_filename(repo), content)
    lines = [f"Wrote {path}"]
    if args.publish:
        lines.append(f"Confluence page: {_publish(env, repo, content, factory)}")
    return lines


def _configure_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def _redacting_log_handler(secrets: list[str]) -> logging.Handler:
    """Stderr handler whose filter redacts every record, including library loggers (NFR-2)."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(logging.WARNING)
    handler.addFilter(RedactingFilter(secrets))
    return handler


def _fail(message: str, secrets: list[str]) -> None:
    print(redact(f"Error: {_one_line(message)}", secrets), file=sys.stderr)


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None,
         session_factory: Callable | None = None) -> int:
    _configure_streams()
    env = os.environ if env is None else env
    factory = session_factory or requests.Session
    secrets = [env[name] for name in SECRET_ENV_VARS if env.get(name)]
    log_handler = _redacting_log_handler(secrets)
    logging.getLogger().addHandler(log_handler)
    try:
        args = _build_parser().parse_args(argv)
        for line in _run(args, env, secrets, factory):
            print(redact(line, secrets))
        return 0
    except SystemExit as exc:  # --help
        return exc.code if isinstance(exc.code, int) else 0
    except DocSyncError as exc:
        _fail(str(exc), secrets)
        return exc.exit_code
    except Exception as exc:  # NFR-4: never a traceback
        _fail(f"unexpected failure: {type(exc).__name__}: {exc}", secrets)
        return 1
    finally:
        logging.getLogger().removeHandler(log_handler)
