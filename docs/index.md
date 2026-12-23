# pytvmaze documentation
<!-- agent-hint
covers: the reading order of the docs and one line for each page
source: docs/
generated: no
verify: diff <(ls docs/*.md | grep -v index.md | xargs -n1 basename | sort) <(grep -o '([a-z0-9-]*\.md)' docs/index.md | tr -d '()' | sort -u)
see: ../README.md
-->

pytvmaze gets TV shows from TVmaze, one query at a time or as a whole catalogue.

To install it and make a first request, see the [quickstart](../README.md#quickstart).

## Pages

| Page | What you get there |
| :--- | :--- |
| [Query TVmaze](client.md) | Each client call, its result, errors, rate limit and cache |
| [Run a harvest](harvest.md) | Commands, options, resume, errors and publication |
| [Errors](errors.md) | The error classes and which `except` catches each |
| [Dataset fields](dataset.md) | The name, type and meaning of each harvested field |
