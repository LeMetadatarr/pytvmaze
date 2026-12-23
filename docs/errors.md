# Errors
<!-- agent-hint
covers: the error classes of the client and of the export, and which except catches each
source: pytvmaze/errors.py
generated: no
verify: python -m pytest tests/test_errors.py
see: client.md, harvest.md
-->

A failed call raises one of these classes. All of them are subclasses of `TVmazeError`. You can import them from `pytvmaze` or from `pytvmaze.errors`.

| Class | When | Attributes | Also caught as |
| :--- | :--- | :--- | :--- |
| `NotFound` | TVmaze answers that the item does not exist. For an HTTP 404 with a JSON body the client returns `None` or `[]`, and the export ends, so only the error of a `raise_for_status` hook has this class. A 404 with another body, such as a block page, raises `Unavailable` | | `requests.HTTPError` |
| `Unavailable` | No usable answer: time limit, connection, 429, 5xx, a block page or another HTTP error | `status` (HTTP status or `None`), `retry_after` (seconds or `None`), `response` | `requests.RequestException`, and the class in the next table |
| `AccessDenied` | 401 or 403 that is not a block page. A subclass of `Unavailable` | as `Unavailable` | `requests.HTTPError` |
| `UnreadableReply` | The reply is not JSON, or has another layout | `response`, for a reply that is not JSON | `ValueError`, `RuntimeError`, `requests.JSONDecodeError` for a reply that is not JSON, and `RecursionError` for a reply that is nested too deeply |

A malformed address or header is a fault of the caller, not an outage: the call raises the class of `requests`, such as `InvalidHeader`, which is also a `TVmazeError`. An error that a `raise_for_status` hook raises with its reply gives `status` and `retry_after`, and the class of the table: `AccessDenied` for 401 or 403, `NotFound` for a 404 with a JSON body. Such a hook error is also an `Unavailable`. An error with a 3xx reply, such as `TooManyRedirects`, keeps its status.

An `Unavailable` is also the error that `requests` raised:

| Failure | Also a |
| :--- | :--- |
| HTTP error status | `requests.HTTPError` |
| No connection | `requests.ConnectionError`, or its subclass such as `SSLError` or `ProxyError` |
| Time limit | `requests.Timeout`, as `ConnectTimeout` or `ReadTimeout` |
| Cut reply | `requests.exceptions.ChunkedEncodingError` |

The first error of `requests` or of the JSON parser is the `__cause__`.

```python
from pytvmaze import NotFound, TVmazeClient, TVmazeError, Unavailable

try:
    show = TVmazeClient(timeout=5).singlesearch("under the dome")
except Unavailable as exc:
    print("no answer:", exc.status, exc.retry_after)
except TVmazeError as exc:
    print("failed:", exc)
else:
    if show is None:
        print("no such show")
```

`TVmazeClient(timeout=...)` is the time limit of one request in seconds, 10 by default. The export has `source.timeout`, 30 by default.

---
[Home](../README.md) · [Index](index.md)
