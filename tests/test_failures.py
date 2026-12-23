"""A failure never reads as "not found", and the calls keep the TVmaze limit."""
import json

import pytest
import requests

from pytvmaze import TVmazeClient
from pytvmaze.errors import TVmazeError
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource
from pytvmaze.transport import BUILTIN_RATE_LIMITS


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
    assert getattr(client(reply(404)), name)(arg) == empty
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
        client(reply(body=[{"score": 1}])).search_shows("x")


def test_client_waits_and_retries_after_429(waits):
    c = client(reply(429, headers={"Retry-After": "3"}), reply(429),
               reply(body={"id": 1, "name": "A"}))
    assert c.get_show(1).name == "A"
    assert waits == [3.0, 5.0]


@pytest.mark.parametrize("headers, attempts, retry_after", [
    ({}, 4, None), ({"Retry-After": "60"}, 1, 60.0),
])
def test_client_gives_up_on_429(headers, attempts, retry_after):
    c = client(reply(429, headers=headers))
    with pytest.raises(TVmazeError) as err:
        c.get_show(1)
    assert (c._session.sent, err.value.status, err.value.retry_after) == (attempts, 429, retry_after)


def test_default_rates_stay_under_the_limit():
    # TVmaze allows at least 20 calls every 10 seconds
    assert BUILTIN_RATE_LIMITS.get("api.tvmaze.com", 0) > 10 / 20
    assert TVMazeShowsSource.default_delay > 10 / 20


def test_harvester_waits_and_retries_after_429(waits):
    src = TVMazeShowsSource(delay=0)
    src._session = Session(reply(429, headers={"Retry-After": "7"}), reply(body=[{"id": 1}]))
    rows, page = src.fetch(0)
    assert ([r["tvmaze_id"] for r in rows], page) == ([1], 1)
    assert 7 in waits


@pytest.mark.parametrize("failure, error", [
    (reply(429), requests.HTTPError), (reply(body={}), RuntimeError),
])
def test_harvester_stops_after_max_retries(failure, error):
    src = TVMazeShowsSource(delay=0)
    src._session = Session(failure)
    with pytest.raises(error):
        src.fetch(0)
    assert src._session.sent == 4
