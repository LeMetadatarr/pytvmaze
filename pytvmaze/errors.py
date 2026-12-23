"""The errors of this package.

Each class is also a ``requests`` error, so an ``except`` for the error of
``requests`` or of the parser still catches it.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Optional

import requests

from .transport import retry_after_seconds


class TVmazeError(Exception):
    """Base class of every error that this package raises."""


class NotFound(TVmazeError, requests.HTTPError):
    """TVmaze answered that the item does not exist.

    A call that returns ``None`` or ``[]`` for HTTP 404 does not raise it.
    """


class Unavailable(TVmazeError, requests.RequestException):
    """No usable answer: time limit, connection, 429, 5xx or a block page."""

    def __init__(self, message: str, *, status: Optional[int] = None,
                 retry_after: Optional[float] = None, **kwargs) -> None:
        super().__init__(message, **kwargs)
        self.status = status
        self.retry_after = retry_after


class AccessDenied(Unavailable):
    """HTTP 401 or 403 without a block page."""


class UnreadableReply(TVmazeError, ValueError, RuntimeError):
    """The reply is not the JSON that the call expects."""


def _restore(kind: type, error: type, args: tuple) -> BaseException:
    """An unpickled error of the class that :func:`also` makes."""
    cls = also(kind, error)
    exc = cls.__new__(cls)
    exc.args = args
    return exc


@lru_cache(maxsize=None)
def also(kind: type, error: type) -> type:
    """*kind* as a subclass of *error* too, so ``except error`` catches it."""
    def reduce(self):
        return _restore, (kind, error, self.args), self.__dict__

    return type(kind.__name__, (kind, error), {"__reduce__": reduce})


def request_failed(what: str, exc: requests.RequestException) -> Unavailable:
    """The error for a request that got no reply."""
    return also(Unavailable, type(exc))(f"{what}: {type(exc).__name__}",
                                        request=exc.request, response=exc.response)


def refused(what: str, response: requests.Response) -> Unavailable:
    """The error for a reply with an HTTP error status."""
    status = response.status_code
    denied = status in (401, 403) and "html" not in response.headers.get("Content-Type", "")
    return also(AccessDenied if denied else Unavailable, requests.HTTPError)(
        f"{what}: HTTP {status}", status=status, response=response,
        retry_after=retry_after_seconds(response) if status in (429, 503) else None)


def is_missing(response: requests.Response) -> bool:
    """Whether a 404 says that the item is not there: its body is JSON, ``[]``
    past the last page. A block page or a body that cannot be read is not."""
    try:
        response.json()
    except (ValueError, RecursionError):
        return False
    return True


def json_of(what: str, response: requests.Response):
    """The JSON of *response*, or :class:`UnreadableReply`."""
    try:
        return response.json()
    except requests.JSONDecodeError as exc:
        raise also(UnreadableReply, requests.JSONDecodeError)(
            f"{what}: not JSON", exc.doc, exc.pos, response=response) from exc
    except RecursionError as exc:  # a depth over Python's limit
        raise also(UnreadableReply, RecursionError)(f"{what}: {exc}") from exc
    except ValueError as exc:  # a number over Python's limit
        raise UnreadableReply(f"{what}: {exc}") from exc
