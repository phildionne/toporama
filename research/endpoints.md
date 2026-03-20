# Endpoint Notes

This file records the upstream services that currently matter for the project.

## Toporama viewer

- URL: `https://atlas.gc.ca/toporama/fr/index.html`
- Runtime config: `https://atlas.gc.ca/toporama/fr/config-toporama-fra-min.json`
- Important findings:
  - The viewer runs in EPSG `3978`.
  - The Toporama cartography is exposed as a WMS layer:
    - URL: `https://maps.geogratis.gc.ca/wms/toporama_fr`
    - visible layer used by the live export flow: `SCW-Toporama`
  - The default basemap used by the live export flow is:
    - `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/CBMT_CBCT_GEOM_3978/MapServer`

## SNRC index service

- URL: `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/NTS_SNRC/MapServer`
- Capability: `Map,Query,Data`
- Relevant layers:
  - `2`: `NTS_SNRC_250K`
  - `3`: `NTS_SNRC_50K`
- Query shape:
  - `.../3/query?where=IDENTIF='031O06'&returnExtentOnly=true&f=pjson`
- The service returns official polygon extents in EPSG `3978`, which is exactly what the print service needs.

## Print service

- URL: `https://geoappext.nrcan.gc.ca/arcgis/rest/services/GPtools/NRCanPrintingTools/GPServer/Export%20Web%20Map`
- Execution type: asynchronous GPServer job
- Key parameters:
  - `Web_Map_as_JSON`
  - `Format`
  - `Layout_Template`
- Supported formats include `PDF`, `PNG32`, `PNG8`, `JPG`, `GIF`, `EPS`, `SVG`, `SVGZ`
- Supported layouts include `MAP_ONLY` and named page layouts such as `A4 Landscape`

## Working hypothesis

- The lowest-risk implementation path is:
  1. resolve SNRC extent via `NTS_SNRC/MapServer`
  2. build `Web_Map_as_JSON` with the Toporama WMS layer and the same basemap the viewer uses
  3. submit `Export Web Map`
  4. poll the job and download `Output_File`

This avoids brittle browser-only automation for the core artifact generation path.
