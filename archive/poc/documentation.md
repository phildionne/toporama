# Toporama Print Generator Documentation

This document stays aligned with the current repo state.

## What this project is

- This repo is a working geospatial reverse-engineering project.
- The target outcome is a local toolchain that takes an SNRC id such as `031O/06` and emits a printable Toporama-style map image or PDF.
- The current implementation can:
  - resolve official SNRC extents through the `NTS_SNRC` ArcGIS service
  - render a fixed-scale inner map frame through the `NRCanPrintingTools` GPServer
  - composite that render onto a full printable page for JPG and PDF output
  - use a shaded-relief Canada basemap at `15%` opacity under explicit Toporama thematic layers
  - omit the `vegetation` thematic layer from the default output style
  - accept an optional standard GeoJSON lon/lat line overlay in EPSG `4326` and render only the visible clipped portion on the final map
  - optionally emit a sibling `-index` artifact that shows the current AOI on a 250K context map
  - draw UTM ruler ticks in the bottom and left margins with suffix-only labels
  - draw a compact metric scale bar in the bottom-right margin
  - draw a north arrow in the top-right margin
  - draw a small bilingual Crown copyright line in the bottom margin
- Default print profile:
  - page canvas: `2400 x 3150 px`
  - DPI: `300`
  - map frame: `2100 x 2700 px`
  - margins: `150 px` left, `150 px` right, `150 px` top, `300 px` bottom
  - default basemap: `CBME_CBCE_HS_RO_3978` at `15%` opacity
  - default Toporama style: explicit thematic WMS layers with `vegetation` removed
  - default scales:
    - `50K` sheet input -> `1:50,000`
    - `250K` sheet input -> `1:250,000`
- The current quality gap is still layout fidelity. The page now includes UTM rulers, a metric scale bar, a north arrow, and a minimal bilingual copyright line, but the broader title/date/footer surround from the reference image is still not reproduced.

## Local setup

- Current requirements:
  - a shell environment
  - Python 3
- The current implementation depends on Pillow (`PIL`).
- The current implementation depends on `pyproj` for UTM ruler projection.
- One-command local start:
  - `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`

## Verification commands

- `test -f prompt.md`
- `test -f plans.md`
- `test -f implement.md`
- `test -f documentation.md`
- `test -d scripts`
- `test -d research`
- `test -d fixtures`
- `test -d artifacts`
- `python scripts/probe_toporama_endpoints.py --help`
- `python scripts/snrc_resolver.py --snrc 031O/06 --json`
- `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`
- `python scripts/toporama_print.py --snrc 031O/06 --format pdf --output artifacts/031O-06.pdf`
- `python scripts/toporama_print.py --snrc 031O/06 --line-geojson example.geojson --format jpg --output /tmp/toporama-line-check.jpg`
- `python scripts/toporama_print.py --snrc 031O/06 --line-geojson example.geojson --format pdf --output /tmp/toporama-line-check.pdf`
- `python scripts/toporama_print.py --snrc 021M/15 --format jpg --output /tmp/021M-15.jpg --index-map`
- `python scripts/toporama_print.py --snrc 021M/15 --format pdf --output /tmp/021M-15.pdf --index-map`

## Demo or acceptance recipes

- Resolve the example input:
  - `python scripts/snrc_resolver.py --snrc 031O/06 --json`
- Generate a JPG artifact:
  - `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output artifacts/031O-06.jpg`
- Generate a PDF artifact:
  - `python scripts/toporama_print.py --snrc 031O/06 --format pdf --output artifacts/031O-06.pdf`
- Inspect the fixed-scale profile:
  - `python scripts/toporama_print.py --snrc 031O/06 --format jpg --output /tmp/out.jpg --dry-run`
- Inspect the optional line overlay payload:
  - `python scripts/toporama_print.py --snrc 031O/06 --line-geojson example.geojson --format jpg --output /tmp/toporama-line-dryrun.jpg --dry-run`
- Inspect the index-map payload:
  - `python scripts/toporama_print.py --snrc 021M/15 --format jpg --output /tmp/021M-15.jpg --index-map --dry-run`
- Compare [`artifacts/031O-06.jpg`](/Users/pdionne/Dev/toporama/artifacts/031O-06.jpg) against [`example.jpg`](/Users/pdionne/Dev/toporama/example.jpg) to judge remaining layout work.

## Repo structure overview

- [`prompt.md`](/Users/pdionne/Dev/toporama/prompt.md): mission brief and hard requirements
- [`plans.md`](/Users/pdionne/Dev/toporama/plans.md): execution plan, validation checklist, and decision log
- [`implement.md`](/Users/pdionne/Dev/toporama/implement.md): execution contract for future implementation passes
- [`documentation.md`](/Users/pdionne/Dev/toporama/documentation.md): operator-facing runbook
- [`example.jpg`](/Users/pdionne/Dev/toporama/example.jpg): reference output to match
- [`scripts/probe_toporama_endpoints.py`](/Users/pdionne/Dev/toporama/scripts/probe_toporama_endpoints.py): summarizes the upstream Toporama, SNRC, and print services
- [`scripts/snrc_resolver.py`](/Users/pdionne/Dev/toporama/scripts/snrc_resolver.py): resolves SNRC ids to official extents
- [`scripts/toporama_print.py`](/Users/pdionne/Dev/toporama/scripts/toporama_print.py): generates JPG or PDF artifacts from an SNRC id
- [`scripts/toporama_common.py`](/Users/pdionne/Dev/toporama/scripts/toporama_common.py): shared HTTP, SNRC, and GPServer helpers
- [`research/endpoints.md`](/Users/pdionne/Dev/toporama/research/endpoints.md): endpoint contract summary
- [`research/print-flow.md`](/Users/pdionne/Dev/toporama/research/print-flow.md): reproducible render flow notes
- [`example.geojson`](/Users/pdionne/Dev/toporama/example.geojson): canonical sample GeoJSON overlay in standard lon/lat coordinates
- [`fixtures/snrc_samples.json`](/Users/pdionne/Dev/toporama/fixtures/snrc_samples.json): stable SNRC fixtures
- [`fixtures/expected_extents.json`](/Users/pdionne/Dev/toporama/fixtures/expected_extents.json): expected official extents
- [`artifacts/031O-06.jpg`](/Users/pdionne/Dev/toporama/artifacts/031O-06.jpg): generated sample JPG
- [`artifacts/031O-06.pdf`](/Users/pdionne/Dev/toporama/artifacts/031O-06.pdf): generated sample PDF

## High-level data or file format notes

- Primary input format: SNRC sheet identifier string, for example `031O/06`.
- Optional overlay input format: standard GeoJSON `LineString` or `MultiLineString` in EPSG `4326`, accepted as a raw geometry, `Feature`, or `FeatureCollection`.
- Upstream extent source: `BaseMaps/NTS_SNRC/MapServer`
- Upstream render source: `GPtools/NRCanPrintingTools/GPServer/Export Web Map`
- Current output model:
  - compute a fixed-scale render extent from the SNRC sheet center
  - render only the inner map frame through the GPServer
  - optionally inject a clipped GeoJSON line overlay into the ArcGIS `featureCollection` operational layers with a white halo and red core
  - optionally generate a sibling `-index` artifact using the parent 250K context extent and the main render extent as the highlighted AOI
  - composite onto a full printable page
  - draw margin-only UTM rulers after composition
- Current default layer model:
  - basemap: `CBME_CBCE_HS_RO_3978` at `15%` opacity
  - Toporama WMS thematic layers:
    - `toponymie`
    - `frontieres`
    - `reseau_routier`
    - `reseau_ferroviaire`
    - `reseau_aeronautique`
    - `constructions`
    - `hypsographie`
    - `relief_formes`
    - `hydrographie`
    - `agglomeration`
    - `limites`
  - omitted layer: `vegetation`
- Current default page furniture:
  - bottom UTM easting ruler in the bottom margin
  - left UTM northing ruler in the left margin
  - labels show only the changing kilometer suffix digits
  - ruler ticks stay outside the map frame and do not draw interior grid lines
  - bottom-right metric scale bar with scale text
  - top-right north arrow
  - bottom margin bilingual copyright notice: `© Ressources naturelles Canada / Natural Resources Canada`
- Current scale behavior:
  - `031O/06` defaults to `1:50,000`
  - `031O` defaults to `1:250,000`
- Current outputs are full-page `2400 x 3150 @ 300 DPI` JPGs and single-page `8 x 10.5 in` PDFs.
- When `--line-geojson` is provided, only the portion intersecting the current fixed-scale map frame is rendered; the overlay does not change centering or scale.
- When `--index-map` is provided, the CLI also emits `*-index.<ext>` with a 250K context map, one AOI rectangle, a simple title block, a north arrow, and the same copyright line.

## Troubleshooting

- If these docs drift from reality, update [`plans.md`](/Users/pdionne/Dev/toporama/plans.md) first and then sync this file.
- If the repo needs to be re-scaffolded, rerun the long-horizon bootstrap script with `--overwrite`, then reapply the project-specific content.
- If Python fails with certificate verification errors against `geoappext.nrcan.gc.ca`, note that the current implementation already uses an explicit SSL context workaround in [`toporama_common.py`](/Users/pdionne/Dev/toporama/scripts/toporama_common.py).
- If stronger parity with the reference image is required, the next enhancement area is the remaining print surround: title, date, and copyright footer.
- If a user overrides `--width`, `--height`, or `--dpi`, the script keeps the physical margins fixed in inches and recomputes the inner map frame and scale coverage.
