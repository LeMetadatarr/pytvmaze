# Dataset fields
<!-- agent-hint
covers: the fields of one row of tvmaze_shows.jsonl
source: pytvmaze/harvest/tvmaze_shows.py:map_row
generated: no
verify: python docs/check_examples.py docs/dataset.md
see: harvest.md
-->

The harvester writes one flat JSON object for each show or web series to `<output>/tvmaze_shows.jsonl`. The names differ from the [client models](client.md#models).

## Example

```python
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource

rows, _ = TVMazeShowsSource().fetch(0)
print(*rows[0], sep="\n")
```

```text
tvmaze_id
name
type
language
genres
status
runtime
average_runtime
premiered
ended
network_name
network_country
rating_average
schedule_time
schedule_days
summary
official_site
imdb_id
thetvdb_id
tvrage_id
image_medium
```

## Fields

A field without a value in TVmaze is `null`. The list fields are empty lists.

| Field | Type | Description |
| :--- | :--- | :--- |
| `tvmaze_id` | integer | TVmaze show ID, the key for duplicates |
| `name` | string | Title |
| `type` | string | Show type, for example `Scripted` or `Reality` |
| `language` | string | Primary language |
| `genres` | list of strings | Genres |
| `status` | string | For example `Running` or `Ended` |
| `runtime` | integer | Minutes per episode |
| `average_runtime` | integer | Average minutes per episode |
| `premiered` | string | First air date, `YYYY-MM-DD` |
| `ended` | string | Last air date, `YYYY-MM-DD` |
| `network_name` | string | TV network, or web channel for a web series |
| `network_country` | string | Country code of that network |
| `rating_average` | number | Average user rating |
| `schedule_time` | string | Air time |
| `schedule_days` | list of strings | Air days |
| `summary` | string | Summary without HTML tags |
| `official_site` | string | Official site URL |
| `imdb_id` | string | IMDb ID |
| `thetvdb_id` | integer | TheTVDB ID |
| `tvrage_id` | integer | TVRage ID |
| `image_medium` | string | URL of a medium image |

---
[← Run a harvest](harvest.md) · [Home](index.md)
