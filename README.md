# pytvmaze
<!-- agent-hint
covers: what pytvmaze is, how to install it and one first request
source: pytvmaze/client.py, pytvmaze/harvest/tvmaze_shows.py, pyproject.toml
generated: no
verify: python ../.github/scripts/check_examples.py
see: docs/index.md
-->

pytvmaze is a Python client for the [TVmaze API](https://www.tvmaze.com/api). It searches shows and people, reads seasons and casts, and harvests the whole show index into a JSONL file. The API needs no key.

The client has no call for episodes, schedules or updates. The `pytvmaze` package on PyPI is a different project, by another author, with its own interface.

You are responsible for the terms of [TVmaze](https://www.tvmaze.com/api#licensing).

## Install

You need Python 3.11 or later. Install from a clone. Do not install `pytvmaze` from PyPI: that is the other project.

```bash
git clone https://github.com/LeMetadatarr/pytvmaze
cd pytvmaze
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow .
```

## Quickstart

```python
from pytvmaze import TVmazeClient

show = TVmazeClient().singlesearch("under the dome")
print(show.name, show.premiered, show.network.name)
```

```text
Under the Dome 2013-06-24 CBS
```

## Documentation

| Page | What you get there |
| :--- | :--- |
| [Documentation index](docs/index.md) | The reading order |
| [Query TVmaze](docs/client.md) | Each client call, its result, errors, rate limit and cache |
| [Run a harvest](docs/harvest.md) | Commands, options, resume, errors |
| [Dataset fields](docs/dataset.md) | The fields of each harvested row |

## License

Apache-2.0
