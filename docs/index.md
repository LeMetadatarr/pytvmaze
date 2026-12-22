# pytvmaze documentation
<!-- agent-hint
covers: the reading order of the docs and one line for each page
source: docs/
generated: no
verify: python docs/check_examples.py docs/index.md
see: ../README.md
-->

pytvmaze gets TV shows from TVmaze, one query at a time or as a whole catalogue.

## Quickstart

```bash
git clone https://github.com/LeMetadatarr/pytvmaze
cd pytvmaze
uv venv
uv pip install --prerelease=allow .
```

```python
from pytvmaze import TVmazeClient

show = TVmazeClient().lookup_by_imdb("tt1553656")
print(show.name)
```

```text
Under the Dome
```

## Pages

| Page | What you get there |
| :--- | :--- |
| [Query TVmaze](client.md) | Each client call, its result, errors, rate limit and cache |
| [Run a harvest](harvest.md) | Commands, options, resume, errors and publication |
| [Dataset fields](dataset.md) | The name, type and meaning of each harvested field |
