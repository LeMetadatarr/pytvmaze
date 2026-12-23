import logging
import time
from typing import List, Optional

import requests

from .version import __version__
from .errors import Unavailable, UnreadableReply
from .transport import MAX_RETRY_WAIT, make_session, retry_after_seconds

# Canonical user-agent string for this client. Keeping this in one place
# means a version bump doesn't need to touch the client constructor.
_USER_AGENT = f"pytvmaze/{__version__}"

from .models import (
    TVmazeShow,
    TVmazeSeason,
    TVmazeCastMember,
    TVmazePerson,
)

_ATTEMPTS = 4  # requests for one call while TVmaze answers 429
LOG = logging.getLogger("pytvmaze.client")

class TVmazeClient:
    """Client for the TVmaze public API (https://www.tvmaze.com/api).

    No authentication or API key required.  TVmaze allows at least 20 requests
    per 10 seconds for each IP address.

    A lookup returns ``None``, and a search or a list returns ``[]``, only when
    TVmaze has no such item. A failed request raises
    :class:`~pytvmaze.errors.Unavailable` and a reply that cannot be read raises
    :class:`~pytvmaze.errors.UnreadableReply`.
    """

    BASE = "https://api.tvmaze.com"

    def __init__(self, user_agent: str = _USER_AGENT):
        self._session = make_session()
        self._session.headers["User-Agent"] = user_agent
        self._session.headers["Accept"] = "application/json"

    def _get(self, path: str, *, expected: type, **params):
        """The JSON of *path*, or ``None`` for HTTP 404.

        A 429 is tried again after ``Retry-After``, or after 1, 2 and 4
        seconds without it. A wait of more than 60 seconds raises at once.
        """
        for attempt in range(1, _ATTEMPTS + 1):
            try:
                r = self._session.get(f"{self.BASE}{path}", params=params or None,
                                      timeout=10)
            except requests.RequestException as exc:
                raise Unavailable(f"GET {path}: {type(exc).__name__}") from exc
            retry_after = (retry_after_seconds(r)
                           if r.status_code in (429, 503) else None)
            wait = 2 ** (attempt - 1) if retry_after is None else retry_after
            if r.status_code != 429 or attempt == _ATTEMPTS or wait > MAX_RETRY_WAIT:
                break
            time.sleep(wait)
        if r.status_code == 404:
            return None
        if not r.ok:
            raise Unavailable(f"GET {path}: HTTP {r.status_code}", status=r.status_code,
                              retry_after=retry_after)
        try:
            data = r.json()
        except ValueError as exc:
            raise UnreadableReply(f"GET {path}: not JSON") from exc
        if not isinstance(data, expected):
            raise UnreadableReply(f"GET {path}: not a JSON {expected.__name__}")
        return data

    @staticmethod
    def _parse(model, record, key: Optional[str] = None):
        """*record*, or its member *key*, as a *model*."""
        try:
            return model.model_validate(record[key] if key else record)
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise UnreadableReply(f"the reply does not hold a {model.__name__}") from exc

    def _one(self, path: str, **params) -> Optional[TVmazeShow]:
        data = self._get(path, expected=dict, **params)
        return None if data is None else self._parse(TVmazeShow, data)

    def _many(self, model, path: str, key: Optional[str] = None, **params) -> list:
        found = []
        for item in self._get(path, expected=list, **params) or []:
            if key and isinstance(item, dict) and item.get(key) is None:
                LOG.warning("GET %s: skipped an item without %r", path, key)
                continue
            found.append(self._parse(model, item, key))
        return found

    # ------------------------------------------------------------------
    # Show search & lookup
    # ------------------------------------------------------------------

    def search_shows(self, query: str) -> List[TVmazeShow]:
        return self._many(TVmazeShow, "/search/shows", "show", q=query)

    def singlesearch(self, query: str) -> Optional[TVmazeShow]:
        return self._one("/singlesearch/shows", q=query)

    def get_show(self, tvmaze_id: int) -> Optional[TVmazeShow]:
        return self._one(f"/shows/{tvmaze_id}")

    def lookup_by_thetvdb(self, thetvdb_id: int) -> Optional[TVmazeShow]:
        return self._one("/lookup/shows", thetvdb=thetvdb_id)

    def lookup_by_imdb(self, imdb_id: str) -> Optional[TVmazeShow]:
        return self._one("/lookup/shows", imdb=imdb_id)

    # ------------------------------------------------------------------
    # Seasons & cast
    # ------------------------------------------------------------------

    def get_seasons(self, tvmaze_id: int) -> List[TVmazeSeason]:
        return self._many(TVmazeSeason, f"/shows/{tvmaze_id}/seasons")

    def get_cast(self, tvmaze_id: int) -> List[TVmazeCastMember]:
        return self._many(TVmazeCastMember, f"/shows/{tvmaze_id}/cast")

    # ------------------------------------------------------------------
    # People
    # ------------------------------------------------------------------

    def search_people(self, query: str) -> List[TVmazePerson]:
        return self._many(TVmazePerson, "/search/people", "person", q=query)
