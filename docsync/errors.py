"""Error tree. Messages are built from fixed templates and safe fields only."""


class DocSyncError(Exception):
    """Base for every expected failure; carries the process exit code."""

    exit_code = 1


class InvalidInputError(DocSyncError):
    exit_code = 2


class RepoNotFoundError(DocSyncError):
    pass


class RateLimitError(DocSyncError):
    pass


class NetworkError(DocSyncError):
    pass


class EmptyRepoError(DocSyncError):
    pass


class ConfigError(DocSyncError):
    """Names the missing or invalid variable, never its value."""


class PublishError(DocSyncError):
    pass


class OutputError(DocSyncError):
    pass
