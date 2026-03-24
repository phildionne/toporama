# Contributing

## Setup

```bash
uv sync --dev
```

## Common Commands

```bash
uv run toporama --help
uv run ruff check .
uv run pytest -m "not live"
uv run pytest -m live
```

## Development Guidelines

- Treat the CLI as the stable public interface.
- Keep internal modules focused by responsibility.
- Prefer offline tests by default; mark real network checks with `@pytest.mark.live`.
- Do not check generated runtime artifacts into the repository.
- Update public docs when changing CLI behavior or defaults.

## Live Service Policy

NRCan-backed tests and commands are useful but inherently less stable than unit tests. Default CI excludes live tests. Run them manually when changing upstream integration logic or before cutting a release.
