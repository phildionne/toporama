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

## Style controls discovered in the live config

The Toporama viewer config exposes the exact style controls needed for the current renderer defaults:

- Shaded-relief basemap:
  - id: `34ad6a2c-2bcf-bd20-111f-ce0421f62a53`
  - title: `CBME_CBCE_HS_RO_3978`
  - url: `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/CBME_CBCE_HS_RO_3978/MapServer`
- Geometry basemap:
  - id: `62e7429b-b08a-9325-45dd-4fbff4f67858`
  - title: `CBMT_CBCT_GEOM_3978`
- Toporama thematic WMS layers exposed individually:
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
  - `vegetation`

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
- The local CLI can also optionally render a second `-index` artifact:
  - context extent: full official 250K SNRC extent
  - AOI highlight: the main page's fixed-scale `renderExtent`
  - page furniture: simple title block, north arrow, bilingual copyright line
  - no UTM rulers or scale bar
- The local CLI can optionally inject a user-supplied GeoJSON line overlay into the `Web_Map_as_JSON` payload before the GPServer render.
  - accepted input CRS: EPSG `4326`
  - accepted geometry types: `LineString`, `MultiLineString`
  - supported wrappers: raw geometry, `Feature`, `FeatureCollection`
  - render behavior: transform to EPSG `3978`, clip to the fixed-scale render extent, and serialize into ArcGIS `featureCollection` operational layers
  - style: stacked halo/core graphics layers with a white `6 px` stroke under a red `3 px` stroke
- The local CLI now renders an explicit Toporama thematic layer stack instead of the composite `SCW-Toporama` layer so individual themes can be controlled.
- Current default style:
  - basemap: `CBME_CBCE_HS_RO_3978`
  - basemap opacity: `0.15`
  - included Toporama layers:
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
  - omitted Toporama layer: `vegetation`
- Current default page furniture:
  - top-right margin: north arrow
  - bottom margin: UTM easting comb ruler
  - left margin: UTM northing comb ruler
  - bottom-right margin: compact metric scale bar plus scale text
  - bottom margin: small bilingual Crown copyright line
  - labels use suffix-only kilometer values after stripping the common leading digits on each axis
  - rulers are aligned to UTM grid intersections on the map-frame edges but do not extend grid lines into the map interior
- Default composed-page profile:
  - page: `2400 x 3150 px`
  - margins: `150 / 150 / 150 / 300 px`
  - inner map frame: `2100 x 2700 px`
  - scale defaults:
    - 50K sheet -> `1:50,000`
    - 250K sheet -> `1:250,000`
- Overlay diagnostics:
  - `--dry-run` now emits a `lineOverlay` section with source path, accepted source geometry types, input/transformed/clipped part counts, EPSG `3978` bounding boxes, and whether the overlay was injected into the web map payload
- Treat the printable HTML/layout flow as an enhancement path if the blank reserved margins need to be populated with scale bar, footer, date, or title elements.
