"""The client contract, checked with harvestkit.testkit."""
from types import SimpleNamespace

import pytest
from harvestkit.testkit import FakeSite, check_empty, check_export, check_failures

import pytvmaze
from pytvmaze import TVmazeClient
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource

# By name: the kit ignores a class that the errors module does not have.
errors = SimpleNamespace(
    NotFound=pytvmaze.NotFound, Unavailable=pytvmaze.Unavailable,
    AccessDenied=pytvmaze.AccessDenied, UnreadableReply=pytvmaze.UnreadableReply)
SHOW = {"id": 1, "name": "Severance"}
PERSON = {"person": {"id": 1, "name": "Adam Scott"}}
TIME_LIMIT = 0.2
BLOCKS = ["block 200", "block 403"]
#: "404": TVmaze sends one for "no such item" and past the last page, and the docs
#: promise None, [] or the end of the export for it.
SKIP = ("404", *BLOCKS)


class Export(TVMazeShowsSource):
    default_delay = 0.0
    timeout = TIME_LIMIT


def client():
    return TVmazeClient(timeout=TIME_LIMIT)


CALLS = {
    "get_show": lambda: client().get_show(1),
    "singlesearch": lambda: client().singlesearch("x"),
    "lookup_by_imdb": lambda: client().lookup_by_imdb("tt11280740"),
    "lookup_by_thetvdb": lambda: client().lookup_by_thetvdb(371980),
    "search_shows": lambda: client().search_shows("x"),
    "search_people": lambda: client().search_people("x"),
    "get_seasons": lambda: client().get_seasons(1),
    "get_cast": lambda: client().get_cast(1),
    "export page": lambda: Export().fetch(0),
}


@pytest.fixture
def site():
    with FakeSite(TIME_LIMIT) as fake, fake.everywhere():
        for path in ("/shows/1", "/singlesearch/shows", "/lookup/shows"):
            fake.reply(path, SHOW)
        fake.reply("/search/shows", [{"show": SHOW}])
        fake.reply("/search/people", [PERSON])
        fake.reply("/shows/1/seasons", [{"id": 1, "number": 1}])
        fake.reply("/shows/1/cast", [PERSON])
        fake.reply("/shows?page=0", [SHOW])
        fake.reply("/shows?page=1", [], status=404)
        yield fake


@pytest.mark.parametrize("name", CALLS)
def test_a_failure_raises_the_contract_error(site, name):
    check_failures(CALLS[name], errors, site, skip=SKIP)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="#15: a block page has the wrong class")
@pytest.mark.parametrize("case", BLOCKS)
@pytest.mark.parametrize("name", ["get_show", "search_shows", "export page"])
def test_a_block_page_is_unavailable(site, name, case):
    check_failures(CALLS[name], errors, site, cases=[case])


@pytest.mark.parametrize("path, name", [
    ("/search/shows", "search_shows"), ("/search/people", "search_people"),
    ("/shows/1/seasons", "get_seasons"), ("/shows/1/cast", "get_cast")])
def test_no_hits_is_an_empty_list(site, path, name):
    site.reply(path, [])
    check_empty(CALLS[name], site)


def test_an_export_survives_every_stop(site, tmp_path):
    check_export(Export, tmp_path, [Export().map_row(SHOW)])
