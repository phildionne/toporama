# Print Flow

This file captures the reproducible render path discovered in the live Toporama viewer.

## Save-image flow

The viewer's `Sauvegarder une image de la carte` action does not rely on the printable HTML page. It submits a direct GPServer job:

1. `GET` or `POST` to:
   - `.../Export Web Map/submitJob`
2. Parameters:
   - `f=json`
   - `Web_Map_as_JSON=<serialized map state>`
   - `Format=JPG`
   - `Layout_Template=MAP_ONLY`
3. Poll:
   - `.../jobs/<jobId>?f=json`
4. Resolve result:
   - `.../jobs/<jobId>/results/Output_File?f=json&returnType=data`
5. Download:
   - `value.url`

## Observed live payload shape

The live viewer sent a payload with these key components:

- `mapOptions.extent`: current map extent in EPSG `3978`
- `operationalLayers[0]`: `CBMT_CBCT_GEOM_3978` basemap
- `operationalLayers[1]`: WMS layer `SCW-Toporama`
- `exportOptions.outputSize`: the live viewer used `[996, 600]`
- `exportOptions.dpi`: the live viewer used `96`

## Printable HTML flow

The `Imprimer la carte` path appears to be a higher-level layout flow layered on top of the same GPServer:

- `defaultSave-fra.html` expects `window.name` to contain JSON with at least:
  - `map`
  - `title`
- The HTML page prints an `<img>` and adds the Crown copyright block.
- The corresponding GCViz print JS suggests custom layouts can also request scale bar, scale text, and north arrow assets separately.

## Current implementation decision

- Implement the direct GPServer path first because it is fully scriptable and already proven.
- The local CLI no longer renders the full page through the GPServer. Instead it:
  - computes a fixed-scale extent from the SNRC sheet center
  - renders only the inner map frame through `MAP_ONLY`
  - composites the render onto a `2400 x 3150 @ 300 DPI` page
- Default composed-page profile:
  - page: `2400 x 3150 px`
  - margins: `150 / 150 / 150 / 300 px`
  - inner map frame: `2100 x 2700 px`
  - scale defaults:
    - 50K sheet -> `1:50,000`
    - 250K sheet -> `1:250,000`
- Treat the printable HTML/layout flow as an enhancement path if the blank reserved margins need to be populated with scale bar, footer, date, or title elements.
