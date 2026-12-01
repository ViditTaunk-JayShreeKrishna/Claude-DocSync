"""Frozen data models. Missing data is always the literal string `Not Found`."""
from dataclasses import dataclass, field

NOT_FOUND = "Not Found"


def text_or_not_found(value: object) -> str:
    """Stripped text, or `Not Found` for anything that is not a non-blank string."""
    return value.strip() if isinstance(value, str) and value.strip() else NOT_FOUND


@dataclass(frozen=True)
class Commit:
    sha: str = NOT_FOUND
    message: str = NOT_FOUND
    date: str = NOT_FOUND


@dataclass(frozen=True)
class RepoData:
    owner: str
    repo: str
    description: str = NOT_FOUND
    languages: tuple[str, ...] = ()
    license: str = NOT_FOUND
    commit: Commit = field(default_factory=Commit)
    readme: str = NOT_FOUND
    # dependency file name -> decoded text; absent files are simply not listed
    dependency_files: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class PublishResult:
    url: str = NOT_FOUND
    created: bool = True
