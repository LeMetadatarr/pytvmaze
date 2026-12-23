"""A failure never reads as "not found", and a 429 is tried again."""
import copy
import json
import pickle
from pathlib import Path

import pytest
import requests

from pytvmaze import TVmazeClient, errors
from pytvmaze.errors import TVmazeError, Unavailable, UnreadableReply
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource


def reply(status=200, body=None, headers=None, raw=None):
    resp = requests.Response()
    resp.status_code = status
    resp.headers.update(headers or {})
    resp._content = raw if raw is not None else json.dumps(body).encode()
    return resp


class Session:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.sent = 0

    def get(self, url, params=None, timeout=None):
        self.sent += 1
        answer = self.replies[min(self.sent, len(self.replies)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    slept = []
    monkeypatch.setattr("time.sleep", slept.append)
    return slept


#: the 404 that api.tvmaze.com sends for an item that it lacks (docs/fixtures)
MISSING = {"name": "Not Found", "message": "", "code": 0, "status": 404}


def client(*replies):
    c = TVmazeClient()
    c._session = Session(*replies)
    return c


CALLS = [
    ("search_shows", "x", []), ("singlesearch", "x", None), ("get_show", 1, None),
    ("lookup_by_thetvdb", 1, None), ("lookup_by_imdb", "tt1", None),
    ("get_seasons", 1, []), ("get_cast", 1, []), ("search_people", "x", []),
]


@pytest.mark.parametrize("name, arg, empty", CALLS)
def test_only_404_is_not_found(name, arg, empty):
    assert getattr(client(reply(404, body=MISSING)), name)(arg) == empty
    for failure in (requests.ConnectionError("down"), reply(500),
                    reply(raw=b"<html>"), reply(body="text")):
        with pytest.raises(TVmazeError):
            getattr(client(failure), name)(arg)


def test_unavailable_carries_the_status_and_the_cause():
    with pytest.raises(TVmazeError) as http:
        client(reply(500)).get_show(1)
    assert http.value.status == 500
    with pytest.raises(TVmazeError) as down:
        client(requests.ConnectionError("down")).get_show(1)
    assert down.value.status is None
    assert isinstance(down.value.__cause__, requests.ConnectionError)


def test_record_without_its_fields_is_unreadable():
    with pytest.raises(TVmazeError):
        client(reply(body=[{"show": {"score": 1}}])).search_shows("x")


def test_client_waits_only_after_429(waits):
    c = client(reply(429, headers={"Retry-After": "60"}), reply(429),
               reply(body={"id": 1, "name": "A"}))
    assert c.get_show(1).name == "A"
    assert waits == [60.0, 2]


def test_client_gives_up_on_429_after_4_requests(waits):
    c = client(reply(429))
    with pytest.raises(TVmazeError) as err:
        c.get_show(1)
    assert (c._session.sent, err.value.status, waits) == (4, 429, [1, 2, 4])


def test_client_reads_retry_after_of_a_503_without_a_second_request(waits):
    c = client(reply(503, headers={"Retry-After": "30"}))
    with pytest.raises(TVmazeError) as err:
        c.get_show(1)
    assert (c._session.sent, err.value.retry_after, waits) == (1, 30.0, [])


def test_a_search_skips_a_hit_without_its_member(caplog):
    c = client(reply(body=[{"score": 1}, {"show": {"id": 1, "name": "A"}}]))
    assert [show.id for show in c.search_shows("x")] == [1]
    assert "without 'show'" in caplog.text
    assert client(reply(body=[{"score": 1}])).search_shows("x") == []


def test_harvester_waits_and_retries_after_429(waits):
    src = TVMazeShowsSource(delay=0)
    src._session = Session(reply(429, headers={"Retry-After": "7"}), reply(429),
                           reply(body=[{"id": 1}]))
    rows, page = src.fetch(0)
    assert ([r["tvmaze_id"] for r in rows], page, waits) == ([1], 1, [7, 2])


@pytest.mark.parametrize("failure, error, sent", [
    (reply(429), requests.HTTPError, 4), (reply(403), requests.HTTPError, 1),
    (reply(500), requests.HTTPError, 1), (reply(body={}), RuntimeError, 1),
])
def test_harvester_stops(failure, error, sent, waits):
    src = TVMazeShowsSource(delay=0)
    src._session = Session(failure)
    with pytest.raises(error):
        src.fetch(0)
    assert (src._session.sent, len(waits)) == (sent, sent - 1)


NOW = 1767225600.0  # 2026-01-01 00:00:00 UTC
SOON = "Thu, 01 Jan 2026 00:00:30 GMT"
LATE = "Fri, 02 Jan 2026 00:00:00 GMT"


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("header, seconds", [("86400", 86400.0), ("61", 61.0), (LATE, 86400.0)])
def test_client_does_not_wait_longer_than_60_seconds(waits, monkeypatch, status, header, seconds):
    monkeypatch.setattr("time.time", lambda: NOW)
    c = client(reply(status, headers={"Retry-After": header}))
    with pytest.raises(TVmazeError) as err:
        c.get_show(1)
    assert (c._session.sent, err.value.retry_after, waits) == (1, seconds, [])


def test_client_reads_a_retry_after_date(waits, monkeypatch):
    monkeypatch.setattr("time.time", lambda: NOW)
    c = client(reply(429, headers={"Retry-After": SOON}), reply(body={"id": 1, "name": "A"}))
    assert c.get_show(1).name == "A"
    assert waits == [30.0]


@pytest.mark.parametrize("header", ["86400", LATE])
def test_harvester_does_not_wait_longer_than_60_seconds(waits, monkeypatch, header):
    monkeypatch.setattr("time.time", lambda: NOW)
    src = TVMazeShowsSource(delay=0)
    src._session = Session(reply(429, headers={"Retry-After": header}))
    with pytest.raises(requests.HTTPError):
        src.fetch(0)
    assert (src._session.sent, waits) == (1, [])


def test_harvester_reads_a_retry_after_date(waits, monkeypatch):
    monkeypatch.setattr("time.time", lambda: NOW)
    src = TVMazeShowsSource(delay=0)
    src._session = Session(reply(429, headers={"Retry-After": SOON}), reply(body=[{"id": 1}]))
    assert src.fetch(0)[1] == 1
    assert waits == [30.0]


def test_a_search_skips_a_hit_with_a_null_show(caplog):
    c = client(reply(body=[{"show": None}, {"show": {"id": 1, "name": "A"}}]))
    assert [show.id for show in c.search_shows("x")] == [1]
    assert "without 'show'" in caplog.text


PAST = "Wed, 31 Dec 2025 23:59:00 GMT"


def test_a_past_retry_after_date_keeps_the_normal_pause(waits, monkeypatch):
    monkeypatch.setattr("time.time", lambda: NOW)
    late = reply(429, headers={"Retry-After": PAST})
    assert client(late, late, reply(body={"id": 1, "name": "A"})).get_show(1).name == "A"
    src = TVMazeShowsSource(delay=0)
    src._session = Session(late, late, reply(body=[{"id": 1}]))
    assert src.fetch(0)[1] == 1
    assert waits == [1, 2, 1, 2]


def test_the_limit_is_not_for_the_own_pause_of_the_harvester(waits):
    src = TVMazeShowsSource(delay=0)
    src.max_retries = 9
    src._session = Session(*[reply(429)] * 8, reply(body=[{"id": 1}]))
    assert src.fetch(0)[1] == 1
    assert waits == [1, 2, 4, 8, 16, 32, 64, 128]


@pytest.mark.parametrize("name, arg, empty", CALLS)
@pytest.mark.parametrize("answer", [
    reply(404, raw=b"<html>Just a moment...</html>", headers={"Content-Type": "text/html"}),
    reply(404, raw=b""), reply(404, raw=b"Not Found"), reply(404, raw=b'{"name":')])
def test_only_the_404_of_tvmaze_is_not_found(name, arg, empty, answer):
    with pytest.raises(Unavailable) as err:
        getattr(client(answer), name)(arg)
    assert err.value.status == 404 and isinstance(err.value, requests.HTTPError)


def test_the_export_does_not_end_at_a_block_page():
    source = TVMazeShowsSource()
    source.throttle.wait = lambda: None
    source._session = client(reply(404, raw=b"<html>", headers={"Content-Type": "text/html"}))._session
    with pytest.raises(Unavailable):
        source.fetch(5)
    source._session = client(reply(404, body=MISSING))._session
    assert source.fetch(5) == ([], None)


@pytest.mark.parametrize("raw", [b"9" * 5000, b"[" * 100000 + b"]" * 100000], ids=["digits", "nesting"])
def test_a_reply_that_python_cannot_hold_is_unreadable(raw):
    with pytest.raises(TVmazeError) as err:
        client(reply(raw=raw)).get_show(1)
    assert isinstance(err.value, UnreadableReply) and isinstance(err.value, ValueError)


def test_the_export_ends_complete_past_the_last_page():
    fixtures = json.loads((Path(__file__).parents[1] / "docs/fixtures/responses.json").read_text(encoding="utf-8"))
    past = next(f for f in fixtures if f["query"] == {"page": 100000})
    answer = reply(past["status"], body=past["body"], headers={"Content-Type": "application/json; charset=UTF-8"})
    source = TVMazeShowsSource()
    source.throttle.wait = lambda: None
    source._session = client(answer)._session
    assert past["body"] == [] and source.fetch(100000) == ([], None)


def test_a_reply_nested_too_deeply_is_still_a_recursion_error():
    def too_deep():  # the depth that raises differs between Python versions
        raise RecursionError("maximum recursion depth exceeded")

    answer = reply()
    answer.json = too_deep
    with pytest.raises(RecursionError) as err:
        client(answer).get_show(1)
    assert isinstance(err.value, UnreadableReply)


def hooked(status, headers=None, kind=requests.HTTPError):
    """The error that a ``raise_for_status`` hook of a session raises, with its reply."""
    return kind(f"{status} from the hook", response=reply(status, headers=headers))


@pytest.mark.parametrize("status, headers, wait", [(429, {"Retry-After": "7"}, 7.0), (500, None, None)])
def test_an_error_with_a_reply_keeps_its_status(status, headers, wait):
    raised = hooked(status, headers)
    with pytest.raises(Unavailable) as err:
        client(raised).get_show(1)
    assert (err.value.status, err.value.retry_after, err.value.response) == (status, wait, raised.response)


def test_a_redirect_that_does_not_end_keeps_its_status():
    with pytest.raises(Unavailable) as err:
        client(hooked(302, kind=requests.TooManyRedirects)).get_show(1)
    assert isinstance(err.value, requests.TooManyRedirects) and err.value.status == 302


@pytest.mark.parametrize("status, headers, kind", [
    (401, None, errors.AccessDenied), (403, None, errors.AccessDenied), (404, None, errors.NotFound),
    (403, {"Content-Type": "text/html"}, Unavailable),
])
def test_an_error_of_a_hook_has_the_class_of_its_status(status, headers, kind):
    raised = hooked(status, headers)
    with pytest.raises(kind) as err:
        client(raised).get_show(1)
    assert type(err.value).__name__ == kind.__name__ and isinstance(err.value, requests.HTTPError)
    assert isinstance(err.value, Unavailable)  # a hook error was caught as this
    for other in (pickle.loads(pickle.dumps(err.value)), copy.deepcopy(err.value)):
        assert type(other) is type(err.value)
    assert (err.value.status, err.value.response) == (status, raised.response)


def test_a_404_of_a_hook_with_a_block_page_is_unavailable():
    response = reply(404, raw=b"<html>", headers={"Content-Type": "text/html"})
    with pytest.raises(Unavailable):
        client(requests.HTTPError("no", response=response)).get_show(1)


@pytest.mark.parametrize("error", [requests.exceptions.InvalidURL, requests.exceptions.InvalidHeader])
def test_a_malformed_address_or_header_is_no_outage(error):
    raised = error("bad")
    with pytest.raises(error) as err:
        client(raised).get_show(1)
    assert isinstance(err.value, TVmazeError) and not isinstance(err.value, Unavailable)
    assert str(err.value) == f"GET /shows/1: {error.__name__}"


def test_a_retry_after_that_is_no_number():
    with pytest.raises(Unavailable) as err:
        client(reply(429, headers={"Retry-After": "\u00b2"})).get_show(1)
    assert (err.value.status, err.value.retry_after) == (429, None)


class NeedsTwo(requests.RequestException):
    def __init__(self, host, port):
        super().__init__(f"{host}:{port}")
        self.host, self.port = host, port


def test_an_error_class_that_needs_more_than_a_message_is_carried():
    with pytest.raises(Unavailable) as err:
        client(NeedsTwo("h", 1)).get_show(1)
    exc = err.value
    for other in (exc, pickle.loads(pickle.dumps(exc)), copy.deepcopy(exc)):
        assert isinstance(other, NeedsTwo) and (other.host, other.port, other.status) == ("h", 1, None)
        assert str(other) == "GET /shows/1: NeedsTwo"
