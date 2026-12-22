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
| `docs/check_examples.py` | Runs the examples of the docs on `docs/fixtures/responses.json` |

## Commands

```bash
uv venv
uv pip install --prerelease=allow -e ".[test]"
pytest tests/ -q
python docs/check_examples.py README.md docs/*.md
```

## Rules

- Tests and docs checks send no request to TVmaze.
- `tests/test_harvest_schemas.py` asserts the row fields. Change `map_row` and the table in `docs/dataset.md` together.
- A model change changes the table in `docs/client.md`.
- A harvester registers itself with `@register`, and `pytvmaze/harvest/__init__.py` imports its module.
- Never edit `pytvmaze/version.py` or `CHANGELOG.md`. The release workflows write them.
- Do not install or publish the PyPI name `pytvmaze`. It belongs to another project.
