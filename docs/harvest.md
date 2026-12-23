# Run a harvest
<!-- agent-hint
covers: how to harvest the TVmaze show index, resume a run, set HTTP options and read errors
source: pytvmaze/harvest/__init__.py:main, pytvmaze/harvest/tvmaze_shows.py
generated: no
verify: python ../.github/scripts/check_examples.py
see: dataset.md
-->

This page gets all TVmaze shows into a JSONL file, from the command line or from Python. No API key is necessary.

## Example

This call reads page 0 of the show index.

```python
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource

source = TVMazeShowsSource()
rows, cursor = source.fetch(0)
print(rows[0]["name"], rows[0]["network_name"], rows[0]["rating_average"])
print(cursor)
```

```text
Under the Dome CBS 6.6
1
```

## Steps

1. List the harvesters.

```bash
pytvmaze-harvest --list
```

```text
tvmaze_shows
```

2. Harvest the show index.

```bash
pytvmaze-harvest tvmaze_shows --output data --delay 0.5
```

The rows go to `data/tvmaze_shows.jsonl`. A page holds up to 250 shows, and the harvest ends at the first page that TVmaze answers with HTTP 404 and a JSON body (`[]` past the last page).

## Options

| Option | Default | Effect |
| :--- | :--- | :--- |
| `--output DIR` | `~/.cache/metadatarr/scrapers` | Directory of the data file and the checkpoint |
| `--delay SECONDS` | `0.3` | Minimum time between requests |
| `--limit N` | `0` (no limit) | Stop after the page that brings the file to `N` rows |
| `-v` | off | Debug log |

TVmaze allows at least 20 calls every 10 seconds per IP address. The default delay is faster than that, so use `--delay 0.5` ([issue 4](https://github.com/LeMetadatarr/pytvmaze/issues/4)).

## Python calls

| Call | Returns |
| :--- | :--- |
| `source.run(output_dir, limit=0)` | The number of rows in the data file. `output_dir` is a `pathlib.Path`, and `limit` is keyword-only |
| `source.fetch(page)` | `(rows, next_page)`. `next_page` is `None` at the end |

## Resume

The harvester saves a checkpoint, `tvmaze_shows_checkpoint.json`, after each page. Run the same command again to continue.

With harvestkit older than 0.1.3a1, a run after a complete run stops with `TypeError` ([harvestkit issue 4](https://github.com/LeMetadatarr/harvestkit/issues/4)). To get the shows that TVmaze added, delete the checkpoint file and run again. The harvester adds no `tvmaze_id` a second time, and it does not update a row that the file holds.

## Timeout, proxy and user agent

```python
from pytvmaze.harvest.tvmaze_shows import TVMazeShowsSource

source = TVMazeShowsSource(delay=0.5)
source.timeout = 60  # seconds, default 30
source.user_agent = "my-app/1.0"  # set it before the first session() call
source.session().proxies.update({"https": "http://127.0.0.1:3128"})
```

`source.session()` returns the `requests.Session` that sends each request. The [cache](client.md#cache) of the client does not apply to the harvester.

## Errors

After an HTTP 429 the harvester waits for `Retry-After` (1, 2 and 4 seconds if absent) and sends the request again, 4 attempts in total. Each wait goes to the log. `Retry-After` can be a number of seconds or a date. A value of 0, or a date in the past, counts as absent. If it asks for more than 60 seconds, the run stops at once with `Unavailable`. Any other network or HTTP error, apart from that 404, stops the run at once with `Unavailable` or `AccessDenied`. A page that is not a list of shows raises `UnreadableReply`. [Errors](errors.md) lists the classes. The checkpoint stays on the failed page, so the next run asks for it again. An unknown harvester name gives exit code 2.

## Publish to Hugging Face

The `hf` extra installs the publisher of harvestkit. `--dry-run` builds the dataset and uploads nothing.

```bash
uv pip install --prerelease=allow ".[hf]"
python -m harvestkit.publish --name tvmaze_shows --output data --dry-run
```

An upload needs `--license`. `--source-name`, `--source-url` and `--attribution` put the source on the dataset card. TVmaze data is licensed CC BY-SA:

```bash
python -m harvestkit.publish --name tvmaze_shows --output data --license cc-by-sa-4.0 --source-name TVmaze --source-url https://www.tvmaze.com --attribution "Data from TVmaze (https://www.tvmaze.com), licensed under CC BY-SA."
```

The command uploads a private dataset to `LeData/media-metadata-tvmaze-shows`. `--repo` sets another repository, and `--public` makes it public.

The publisher changes the ID fields to strings. With harvestkit older than 0.1.3a1, `rating_average` also loses its decimals ([harvestkit issue 5](https://github.com/LeMetadatarr/harvestkit/issues/5)). Keep the JSONL file if you need the exact ratings.

---
[← Query TVmaze](client.md) · [Home](index.md) · [Next →](dataset.md)
