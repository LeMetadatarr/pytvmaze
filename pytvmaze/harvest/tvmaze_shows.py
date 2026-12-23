"""TVmaze show catalog crawler.

Pages through https://api.tvmaze.com/shows?page=N (250 shows/page, free,
no auth). Stops when the endpoint returns HTTP 404 - which the engine's
shared ``get_json`` retry wrapper would treat as a hard error rather than a
clean end-of-catalog signal, so :meth:`fetch` hits the session directly and
retries by itself (cursor is the page number).

Run it::

    python -m harvestkit tvmaze_shows [--output DIR] [--limit N] [--delay SECS]
"""
from __future__ import annotations

import logging
import re
import time
from typing import Any, Dict, List, Optional

import requests
from harvestkit.engine import PaginatedJSONSource, register, run_cli

from pytvmaze.errors import UnreadableReply, is_missing, json_of, refused, request_failed
from pytvmaze.transport import MAX_RETRY_WAIT, retry_after_seconds

BASE_URL = "https://api.tvmaze.com/shows"

_TAG_RE = re.compile(r"<[^>]+>")
LOG = logging.getLogger("metadatarr.scrapers")


def _strip_html(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    return _TAG_RE.sub("", text).strip() or None


@register
class TVMazeShowsSource(PaginatedJSONSource):
    name = "tvmaze_shows"
    id_field = "tvmaze_id"
    default_delay = 0.3

    base = BASE_URL

    def initial_cursor(self) -> int:
        return 0

    def map_row(self, s: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if s.get("id") is None:
            return None
        network = s.get("network") or s.get("webChannel") or {}
        country = (network.get("country") or {}).get("code")
        ext = s.get("externals") or {}
        rating = s.get("rating") or {}
        schedule = s.get("schedule") or {}
        return {
            "tvmaze_id": s.get("id"),
            "name": s.get("name"),
            "type": s.get("type"),
            "language": s.get("language"),
            "genres": s.get("genres") or [],
            "status": s.get("status"),
            "runtime": s.get("runtime"),
            "average_runtime": s.get("averageRuntime"),
            "premiered": s.get("premiered"),
            "ended": s.get("ended"),
            "network_name": network.get("name"),
            "network_country": country,
            "rating_average": rating.get("average"),
            "schedule_time": schedule.get("time"),
            "schedule_days": schedule.get("days") or [],
            "summary": _strip_html(s.get("summary")),
            "official_site": s.get("officialSite"),
            "imdb_id": ext.get("imdb"),
            "thetvdb_id": ext.get("thetvdb"),
            "tvrage_id": ext.get("tvrage"),
            "image_medium": (s.get("image") or {}).get("medium"),
        }

    def fetch(self, cursor: int):
        page = int(cursor)
        what = f"GET /shows?page={page}"
        for attempt in range(1, self.max_retries + 1):
            self.throttle.wait()
            try:
                resp = self.session().get(self.base, params={"page": page},
                                          timeout=self.timeout)
            except requests.RequestException as exc:
                raise request_failed(what, exc) from exc
            if resp.status_code != 429 or attempt == self.max_retries:
                break
            seconds = retry_after_seconds(resp)
            wait = seconds or 2 ** (attempt - 1)  # 0: a date in the past
            if seconds is not None and seconds > MAX_RETRY_WAIT:
                break
            LOG.warning("[%s] page %d: HTTP 429 (attempt %d/%d), retrying in %.0fs",
                        self.name, page, attempt, self.max_retries, wait)
            time.sleep(wait)

        if resp.status_code == 404 and is_missing(resp):
            return [], None
        if not resp.ok:
            raise refused(what, resp)
        shows = json_of(what, resp)
        if not (isinstance(shows, list) and all(isinstance(s, dict) for s in shows)):
            raise UnreadableReply(f"{what}: not a list of shows")

        rows = []
        for s in shows:
            row = self.map_row(s)
            if row is not None:
                rows.append(row)
        return rows, page + 1 if shows else None


if __name__ == "__main__":
    raise SystemExit(run_cli(TVMazeShowsSource))
