# Data Sources

Toporama relies on public NRCan services:

- SNRC index service:
  - `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/NTS_SNRC/MapServer`
- Print service:
  - `https://geoappext.nrcan.gc.ca/arcgis/rest/services/GPtools/NRCanPrintingTools/GPServer/Export%20Web%20Map`
- Toporama config:
  - `https://atlas.gc.ca/toporama/fr/config-toporama-fra-min.json`
- Toporama WMS:
  - `https://maps.geogratis.gc.ca/wms/toporama_fr`

The current default visual stack uses:

- Basemap: `CBME_CBCE_HS_RO_3978`
- Thematic layers: `toponymie`, `frontieres`, `reseau_routier`, `reseau_ferroviaire`, `reseau_aeronautique`, `constructions`, `hypsographie`, `relief_formes`, `hydrographie`, `agglomeration`, `limites`

Historical reverse-engineering notes are preserved under [archive/poc/research](../archive/poc/research).
