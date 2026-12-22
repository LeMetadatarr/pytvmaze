# pytvmaze

Python client for the TVmaze API, and a bulk harvester of the show index on the harvestkit engine.

## Map

| Path | Holds |
| :--- | :--- |
| `pytvmaze/client.py` | `TVmazeClient` |
| `pytvmaze/models.py` | Pydantic models of the client |
| `pytvmaze/transport.py` | Session of the client with rate limit and cache |
| `pytvmaze/harvest/tvmaze_shows.py` | Show index harvester |
| `pytvmaze/harvest/__init__.py` | The `pytvmaze-harvest` command |
| `tests/` | Client and row schema tests, offline |
| `docs/fixtures/` | Recorded or made-up responses for the examples of the docs |

## Commands

```bash
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow -e ".[test]"
pytest tests/ -q
git clone https://github.com/LeMetadatarr/.github ../.github  # once
python ../.github/scripts/check_examples.py
```

The examples of the README and `docs/` are checked by the shared checker in [LeMetadatarr/.github](https://github.com/LeMetadatarr/.github). CI calls it in `.github/workflows/docs.yml`. It answers requests from `docs/fixtures/responses.json`.

## Rules

- Tests and docs checks send no request to TVmaze.
- `tests/test_harvest_schemas.py` asserts the row fields. Change `map_row` and the table in `docs/dataset.md` together.
- A model change changes the table in `docs/client.md`.
- A harvester registers itself with `@register`, and `pytvmaze/harvest/__init__.py` imports its module.
- Never edit `pytvmaze/version.py` or `CHANGELOG.md`. The release workflows write them.
- Do not install or publish the PyPI name `pytvmaze`. It belongs to another project.
