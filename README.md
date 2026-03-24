# Toporama

Toporama is a CLI-first Python tool for generating printable Toporama-style map artifacts from Canadian SNRC/NTS sheet identifiers such as `031O/06`.

The current public surface is the CLI. Internal Python modules may change between releases.

## Features

- Resolve official SNRC extents from NRCan services
- Render Toporama-style JPG or PDF outputs through the official NRCan print service
- Render SVG outputs for vector-oriented post-editing workflows
- Compose printable pages with UTM rulers, a metric scale bar, a north arrow, and a copyright notice
- Accept optional GeoJSON line overlays in lon/lat (`EPSG:4326`)
- Emit optional `-index` companion maps for 250K context
- Inspect the computed print payload with `--dry-run`

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)
- Network access to NRCan services for live renders and probes

## Quick Start

```bash
uv sync --dev
uv run toporama resolve --snrc 031O/06 --json
uv run toporama render --snrc 031O/06 --format jpg --output output/031O-06.jpg
uv run toporama render --snrc 031O/06 --format svg --output output/031O-06.svg
```

To inspect the assembled payload without submitting a render job:

```bash
uv run toporama render \
  --snrc 031O/06 \
  --format jpg \
  --output output/031O-06.jpg \
  --dry-run
```

To render with an example line overlay:

```bash
uv run toporama render \
  --snrc 031O/06 \
  --line-geojson examples/example.geojson \
  --format pdf \
  --output output/031O-06.pdf
```

## Commands

- `uv run toporama render`: render a printable JPG or PDF artifact
- `uv run toporama render --format svg`: render an editable vector-oriented SVG artifact
- `uv run toporama resolve`: resolve an SNRC id to official geometry and extent
- `uv run toporama probe`: inspect upstream service capabilities

Full command details live in [docs/cli.md](docs/cli.md).

## Development

```bash
uv sync --dev
uv run ruff check .
uv run pytest -m "not live"
```

Live integration checks are opt-in because they depend on third-party service availability:

```bash
uv run pytest -m live
```

## Project Layout

- `src/toporama/`: package source and CLI implementation
- `tests/`: offline and opt-in live tests
- `examples/`: public example inputs
- `docs/`: user-facing documentation
- `archive/poc/`: archived research and planning material from the proof-of-concept phase

## Notes

- The repository does not ship generated sample outputs. Regenerate artifacts locally with `toporama render`.
- The historical reverse-engineering notes are preserved under [archive/poc](archive/poc).
