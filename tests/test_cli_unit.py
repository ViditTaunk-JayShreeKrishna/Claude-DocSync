import logging

import pytest

from docsync import cli
from docsync.errors import OutputError
from tests.conftest import FakeSession, github_responses


def _no_session():
    raise AssertionError("no session should be created")


def test_help_exits_zero(capsys):
    assert cli.main(["--help"], env={}, session_factory=_no_session) == 0
    assert "owner/repo" in capsys.readouterr().out


def test_missing_argument_is_exit_2_one_line(capsys):
    assert cli.main([], env={}, session_factory=_no_session) == 2
    err = capsys.readouterr().err
    assert err.startswith("Error:") and err.count("\n") == 1


def test_unknown_flag_is_exit_2(capsys):
    assert cli.main(["a/b", "--bogus"], env={}, session_factory=_no_session) == 2


def test_invalid_repo_exit_2_no_session(capsys):
    assert cli.main(["not-a-repo"], env={}, session_factory=_no_session) == 2
    assert capsys.readouterr().err.startswith("Error:")


def test_write_output_failure_is_output_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(OutputError):
        cli._write_output(blocker / "sub", "a.md", "text")


def test_write_uses_lf_newlines(tmp_path):
    path = cli._write_output(tmp_path, "a.md", "a\nb\n")
    assert path.read_bytes() == b"a\nb\n"


def test_unexpected_exception_one_redacted_line(capsys, tmp_path, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("password = hunter2")

    monkeypatch.setattr(cli, "_run", boom)
    assert cli.main(["a/b"], env={}, session_factory=FakeSession) == 1
    err = capsys.readouterr().err
    assert err.count("\n") == 1 and "hunter2" not in err and "Traceback" not in err
    assert err.startswith("Error: unexpected failure: RuntimeError")


def test_output_error_exit_1(capsys, tmp_path):
    blocker = tmp_path / "f"
    blocker.write_text("x")
    code = cli.main(["o/r", "--out", str(blocker / "d")], env={},
                    session_factory=lambda: FakeSession(github_responses()))
    assert code == 1
    assert "cannot write output file" in capsys.readouterr().err


def test_library_log_records_are_redacted_on_stderr(capsys, monkeypatch):
    secret = "s3cr3t-runtime-value"

    def noisy(*_a, **_k):
        logging.getLogger("urllib3.connectionpool").warning("retry with %s and password=hunter2", secret)
        return []

    monkeypatch.setattr(cli, "_run", noisy)
    assert cli.main(["a/b"], env={"GITHUB_TOKEN": secret}, session_factory=_no_session) == 0
    err = capsys.readouterr().err
    assert "retry with [REDACTED]" in err and secret not in err and "hunter2" not in err


def test_log_handler_is_removed_after_main():
    before = list(logging.getLogger().handlers)
    cli.main(["--help"], env={}, session_factory=_no_session)
    assert logging.getLogger().handlers == before
