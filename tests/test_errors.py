import pytest

from docsync import errors

SUBCLASSES = [
    errors.InvalidInputError, errors.RepoNotFoundError, errors.RateLimitError,
    errors.NetworkError, errors.EmptyRepoError, errors.ConfigError,
    errors.PublishError, errors.OutputError,
]


@pytest.mark.parametrize("cls", SUBCLASSES)
def test_subclasses_derive_from_base(cls):
    assert issubclass(cls, errors.DocSyncError)


def test_exit_codes():
    assert errors.InvalidInputError.exit_code == 2
    assert all(c.exit_code == 1 for c in SUBCLASSES if c is not errors.InvalidInputError)
    assert errors.DocSyncError.exit_code == 1


def test_message_preserved():
    assert str(errors.ConfigError("X is not set")) == "X is not set"
