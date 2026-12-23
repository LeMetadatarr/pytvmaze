"""The contract classes, each also the error that a caller caught before."""
import json
import pickle

import pytest
import requests

import pytvmaze
from pytvmaze import TVmazeClient, errors
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource


def reply(status=200, body=b"[]", headers=None):
    resp = requests.Response()
    resp.status_code = status
    resp.headers.update(headers or {})
    resp._content = body
    return resp


class Session:
    def __init__(self, answer):
        self.answer = answer
        self.timeouts = []

    def get(self, url, params=None, timeout=None):
        self.timeouts.append(timeout)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)


def client(answer, **kwargs):
    c = TVmazeClient(**kwargs)
    c._session = Session(answer)
    return c


def harvester(answer):
    src = TVMazeShowsSource(delay=0)
    src._session = Session(answer)
    return src


CALLS = {
    "client": lambda answer: client(answer).get_show(1),
    "export": lambda answer: harvester(answer).fetch(0),
}


def raised(call, answer):
    with pytest.raises(pytvmaze.TVmazeError) as err:
        CALLS[call](answer)
    return err.value


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("status, kind, seconds", [
    (500, "Unavailable", None), (429, "Unavailable", 120.0), (503, "Unavailable", 120.0),
    (401, "AccessDenied", None), (403, "AccessDenied", None),
])
def test_an_http_error(call, status, kind, seconds):
    answer = reply(status, headers={"Retry-After": "120"})
    error = raised(call, answer)
    assert isinstance(error, getattr(errors, kind))
    assert isinstance(error, errors.Unavailable)  # a 403 was caught as this
    assert isinstance(error, requests.HTTPError)
    assert error.response is answer
    assert (error.status, error.retry_after) == (status, seconds)


@pytest.mark.parametrize("call", CALLS)
def test_a_block_page_is_unavailable(call):
    error = raised(call, reply(403, b"<html>", {"Content-Type": "text/html"}))
    assert not isinstance(error, errors.AccessDenied)
    assert (type(error).__name__, error.status) == ("Unavailable", 403)


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("cause", [
    requests.ConnectionError, requests.ConnectTimeout, requests.ReadTimeout,
    requests.exceptions.SSLError, requests.exceptions.ProxyError,
    requests.exceptions.ChunkedEncodingError,
])
def test_a_network_error_is_still_that_error(call, cause):
    first = cause("down")
    error = raised(call, first)
    assert isinstance(error, errors.Unavailable) and isinstance(error, cause)
    assert error.__cause__ is first
    assert (error.status, error.retry_after, error.response) == (None, None, None)
    copy = pickle.loads(pickle.dumps(error))
    assert type(copy) is type(error) and str(copy) == str(error)


@pytest.mark.parametrize("call", CALLS)
def test_a_reply_that_is_not_json(call):
    error = raised(call, reply(body=b"<html>"))
    assert isinstance(error, errors.UnreadableReply)
    assert isinstance(error, requests.JSONDecodeError)
    assert isinstance(error.__cause__, requests.JSONDecodeError)
    assert error.response.content == b"<html>"
    assert type(pickle.loads(pickle.dumps(error))) is type(error)


@pytest.mark.parametrize("body", [None, {}, ["x"], [[]], 3])
def test_an_export_page_of_another_layout(body):
    error = raised("export", reply(body=json.dumps(body).encode()))
    assert isinstance(error, errors.UnreadableReply)
    assert isinstance(error, RuntimeError) and isinstance(error, ValueError)
    assert "page=0" in str(error)


def test_not_found_is_an_http_error():
    assert issubclass(errors.NotFound, pytvmaze.TVmazeError)
    assert issubclass(errors.NotFound, requests.HTTPError)


def test_the_caller_sets_the_time_limit():
    missing = reply(404, b'{"status": 404}')
    for c, seconds in ((client(missing), 10), (client(missing, timeout=3), 3)):
        c.get_show(1)
        assert c._session.timeouts == [seconds]
