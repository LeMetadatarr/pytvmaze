# Query TVmaze
<!-- agent-hint
covers: the calls of TVmazeClient, what they return, and how errors, limits and the cache work
source: pytvmaze/client.py, pytvmaze/models.py, pytvmaze/transport.py
generated: no
verify: python ../.github/scripts/check_examples.py
see: harvest.md
-->

`TVmazeClient` asks TVmaze about shows, seasons, casts and people, and returns [pydantic](https://docs.pydantic.dev) models.

## Example

```python
from pytvmaze import TVmazeClient

client = TVmazeClient(user_agent="my-app/1.0")

show = client.singlesearch("under the dome")
print(show.id, show.name, show.rating, show.externals.thetvdb)

print([s.name for s in client.search_shows("dome")][:2])

for season in client.get_seasons(show.id):
    print(season.number, season.premiere_date, season.episode_order)

member = client.get_cast(show.id)[0]
print(member.person.name, "as", member.character_name)

person = client.search_people("mike vogel")[0]
print(person.name, person.country_code, person.birthday)

print(client.get_show(999999999))
```

```text
1 Under the Dome 6.6 264492
['Sugar Dome', 'Battle Dome']
1 2013-06-24 13
2 2014-06-30 13
3 2015-06-25 13
Mike Vogel as Dale "Barbie" Barbara
Mike Vogel US 1979-07-17
None
```

## Calls

| Call | Returns |
| :--- | :--- |
| `singlesearch(query)` | The best match as `TVmazeShow`, or `None` |
| `search_shows(query)` | A list of `TVmazeShow` |
| `get_show(tvmaze_id)` | `TVmazeShow` or `None` |
| `lookup_by_imdb(imdb_id)` | `TVmazeShow` or `None` |
| `lookup_by_thetvdb(thetvdb_id)` | `TVmazeShow` or `None` |
| `get_seasons(tvmaze_id)` | A list of `TVmazeSeason` |
| `get_cast(tvmaze_id)` | A list of `TVmazeCastMember` |
| `search_people(query)` | A list of `TVmazePerson` |

## Models

A value that TVmaze does not give is `None`. `country_code` is an ISO country code.

| Model | Fields |
| :--- | :--- |
| `TVmazeShow` | `id`, `name`, `url`, `show_type`, `language`, `genres`, `status`, `runtime`, `average_runtime`, `premiered`, `ended`, `official_site`, `rating`, `network`, `web_channel`, `externals`, `image_medium`, `image_original`, `summary` |
| `TVmazeNetwork` | `id`, `name`, `country_code` |
| `TVmazeExternals` | `tvrage`, `thetvdb`, `imdb` |
| `TVmazeSeason` | `id`, `number`, `name`, `episode_order`, `premiere_date`, `end_date`, `image_medium` |
| `TVmazeCastMember` | `person` (`TVmazePerson`), `character_name` |
| `TVmazePerson` | `id`, `name`, `url`, `birthday`, `deathday`, `gender`, `country_code`, `image_medium`, `image_original` |

`summary` holds HTML. A web series has `web_channel` in place of `network`.

## Errors

`None` or `[]` means that TVmaze answered and has no such item (HTTP 404, or an empty list). All other failures raise a subclass of `pytvmaze.TVmazeError`. A search result without its `show` or `person` member, or with `null` there, is skipped, and the log has a warning.

| Class | Condition |
| :--- | :--- |
| `Unavailable` | A network error, a timeout or an HTTP error status. `status` holds the status or `None`. `retry_after` holds the seconds that TVmaze asks for, or `None` |
| `UnreadableReply` | The reply is not the JSON that the call expects |

The exception of `requests`, of the JSON parser or of the model is the `__cause__`.

## Rate limit

TVmaze [allows at least 20 calls every 10 seconds](https://www.tvmaze.com/api#rate-limiting) for each IP address. The client does not space its calls. After an HTTP 429 it waits for `Retry-After` (1, 2 and 4 seconds if absent) and sends the request again, 4 attempts in total. Then it raises `Unavailable`. `Retry-After` can be a number of seconds or a date. A value of 0, or a date in the past, counts as absent. If it asks for more than 60 seconds, the client raises `Unavailable` at once, and `retry_after` holds the seconds. This call sets 0.5 seconds between calls for all clients of the process:

```python
from pytvmaze.transport import make_session

make_session({"api.tvmaze.com": 0.5})
```

## Proxy and timeout

The client uses the `HTTPS_PROXY` environment variable of `requests`. It has no proxy option. The timeout is 10 seconds, and it has no option either.

## Cache

The client can keep successful responses on disk. The cache is off by default. The client reads these variables when you create it.

| Variable | Effect |
| :--- | :--- |
| `PYTVMAZE_HTTP_CACHE` | `1` stores responses in `~/.cache/pytvmaze/http`. A path stores them there |
| `PYTVMAZE_HTTP_CACHE_TTL` | Seconds that a response stays valid. Default `86400`. `0` keeps it |

`pytvmaze.transport.info()` returns the path, the number of entries and the size. `pytvmaze.transport.clear()` deletes the entries.

---
[Home](index.md) · [Next →](harvest.md)
