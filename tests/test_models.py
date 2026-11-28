import dataclasses

import pytest

from docsync.models import NOT_FOUND, Commit, PublishResult, RepoData


def test_not_found_literal():
    assert NOT_FOUND == "Not Found"


def test_commit_defaults():
    assert Commit() == Commit(NOT_FOUND, NOT_FOUND, NOT_FOUND)


def test_repo_data_defaults():
    data = RepoData(owner="o", repo="r")
    assert data.description == NOT_FOUND
    assert data.license == NOT_FOUND
    assert data.readme == NOT_FOUND
    assert data.languages == ()
    assert data.dependency_files == {}
    assert data.commit == Commit()


def test_dependency_dict_not_shared():
    a, b = RepoData("o", "r"), RepoData("o", "r")
    assert a.dependency_files is not b.dependency_files


def test_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        RepoData("o", "r").readme = "x"


def test_publish_result_default():
    assert PublishResult().url == NOT_FOUND
