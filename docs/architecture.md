# Architecture

Toporama is organized as a CLI-first package with internal modules split by responsibility:

- `toporama.cli`: command parsing and user-facing command behavior
- `toporama.client`: NRCan HTTP client and print-job helpers
- `toporama.snrc`: SNRC normalization, lookup, extent derivation, and UTM ruler computation
- `toporama.overlays`: GeoJSON parsing, transform, clipping, and ArcGIS overlay payload generation
- `toporama.page`: page furniture layout and final composition
- `toporama.render`: orchestration of the end-to-end render flow

The render path is:

1. Resolve the SNRC sheet through the official `NTS_SNRC` ArcGIS service.
2. Compute a fixed-scale render extent from the sheet center.
3. Assemble `Web_Map_as_JSON` using the Toporama WMS theme stack and the shaded-relief basemap.
4. Submit the payload to NRCan’s `Export Web Map` GPServer.
5. Download the rendered map artifact in the requested upstream format.
6. Composite the rendered map into a printable page with margin furniture.

Current output branches:

- `jpg` and `pdf`: upstream JPG render, then raster page composition
- `svg`: upstream SVG render, then full-page SVG composition with editable text and vector furniture
