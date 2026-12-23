"""The client contract, checked with harvestkit.testkit."""
from types import SimpleNamespace

import pytest
import requests
from harvestkit.testkit import FakeSite, check_export, check_failures

from pytvmaze import TVmazeClient
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource

# pytvmaze has no error classes of its own, so these are those of requests.
errors = SimpleNamespace(
    Unavailable=(requests.ConnectionError, requests.Timeout, requests.HTTPError,
                 requests.exceptions.ChunkedEncodingError),
    AccessDenied=requests.HTTPError, NotFound=requests.HTTPError,
    UnreadableReply=requests.JSONDecodeError)
SHOW = {"id": 1, "name": "Severance"}
LAYOUT = ["json list", "json object", "json null"]
CALLS = {
    "get_show": lambda: TVmazeClient().get_show(1),
    "search_shows": lambda: TVmazeClient().search_shows("x"),
    "get_seasons": lambda: TVmazeClient().get_seasons(1),
}


class Export(TVMazeShowsSource):
    default_delay = 0.0
    timeout = 0.2  # the time limit of the site


@pytest.fixture
def site():
    with FakeSite() as fake, fake.everywhere():
        fake.reply("/shows/1", SHOW)
        fake.reply("/search/shows", [{"show": SHOW}])
        fake.reply("/shows/1/seasons", [{"id": 1, "number": 1}])
        fake.reply("/shows?page=0", [SHOW])
        fake.reply("/shows?page=1", "", status=404)
        yield fake


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#3: each error gives None or []")
@pytest.mark.parametrize("name", CALLS)
def test_a_failure_raises(site, name):
    check_failures(CALLS[name], errors, site, skip=("404", "E4", "Q1"))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#9: the time limit is fixed at 10 s")
def test_the_caller_sets_the_time_limit(site):
    check_failures(CALLS["get_show"], errors, site, cases=["time limit"])


def test_an_export_failure_raises(site):
    check_failures(lambda: Export().fetch(0), errors, site,
                   skip=("404", "E1", "E4", "Q1", *LAYOUT))


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="#10: the export does not check a page")
def test_an_export_refuses_another_layout(site):
    check_failures(lambda: Export().fetch(0), errors, site, cases=LAYOUT)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#11: no error classes, no status")
def test_an_export_error_has_the_contract_fields(site):
    check_failures(lambda: Export().fetch(0), errors, site, cases=["429"])


def test_an_export_survives_every_stop(site, tmp_path):
    check_export(Export, tmp_path, [Export().map_row(SHOW)])
