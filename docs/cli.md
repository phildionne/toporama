# CLI Reference

## `toporama render`

Render a printable Toporama-style artifact.

```bash
uv run toporama render --snrc 031O/06 --format jpg --output output/031O-06.jpg
```

For editable output:

```bash
uv run toporama render --snrc 031O/06 --format svg --output output/031O-06.svg
```

Key options:

- `--line-geojson`: inject a clipped overlay from a GeoJSON `LineString` or `MultiLineString` in `EPSG:4326`
- `--index-map`: emit a sibling `*-index.<ext>` context map
- `--dry-run`: print the assembled payload instead of calling the print service
- `--width`, `--height`, `--dpi`: override page dimensions while preserving physical margin rules
- `--format svg`: request SVG from the upstream print service and compose a full-page SVG

## `toporama resolve`

Resolve an SNRC identifier to the official `NTS_SNRC` extent and geometry.

```bash
uv run toporama resolve --snrc 031O/06 --json
```

## `toporama probe`

Inspect the upstream Toporama configuration, SNRC index service, and print service.

```bash
uv run toporama probe --json
```
