"""The errors that :class:`pytvmaze.client.TVmazeClient` raises."""
from typing import Optional


class TVmazeError(Exception):
    """Base class of every error that this package raises."""


class Unavailable(TVmazeError):
    """No usable answer: time limit, connection or HTTP error status."""

    def __init__(self, message: str, *, status: Optional[int] = None,
                 retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


class UnreadableReply(TVmazeError):
    """The reply is not the JSON that the call expects."""
