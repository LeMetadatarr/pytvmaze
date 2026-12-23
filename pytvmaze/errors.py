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

    A call returns ``None`` or ``[]`` for such a 404, so only the error of a
    ``raise_for_status`` hook of the session has this class.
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


class _HookNotFound(NotFound, Unavailable):
    """The :class:`NotFound` of a ``raise_for_status`` hook: ``except
    Unavailable`` caught that error before."""


_HookNotFound.__name__ = "NotFound"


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


#: a malformed address or header: the fault of the caller, not an outage
_CALLER_ERRORS = (requests.exceptions.InvalidURL, requests.exceptions.InvalidSchema,
                  requests.exceptions.MissingSchema, requests.exceptions.InvalidHeader,
                  requests.exceptions.URLRequired)


def _kind_of(response: Optional[requests.Response]) -> type:
    """The class that the status of a reply gives."""
    status = getattr(response, "status_code", None)
    if status == 404 and is_missing(response):
        return NotFound
    denied = status in (401, 403) and "html" not in response.headers.get("Content-Type", "")
    return AccessDenied if denied else Unavailable


def request_failed(what: str, exc: requests.RequestException) -> TVmazeError:
    """The error for a request that raised. A reply that *exc* carries, from a
    hook of the session, gives the status."""
    caller = isinstance(exc, _CALLER_ERRORS)
    kind = TVmazeError if caller else _kind_of(exc.response)
    cls = also(_HookNotFound if kind is NotFound else kind, type(exc))
    # no constructor runs: the one of the class of *exc* can need more than a message
    error = OSError.__new__(cls)
    error.args = (f"{what}: {type(exc).__name__}",)
    error.__dict__.update({**exc.__dict__, "response": exc.response, "request": exc.request})
    if not caller:
        code = getattr(exc.response, "status_code", None)
        error.status = code if code and code >= 300 else None  # below 300 the transfer failed
        error.retry_after = retry_after_seconds(exc.response) if error.status in (429, 503) else None
    return error


def refused(what: str, response: requests.Response) -> Unavailable:
    """The error for a reply with an HTTP error status."""
    status = response.status_code  # the client reads the 404 of a missing item itself
    return also(_kind_of(response), requests.HTTPError)(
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
