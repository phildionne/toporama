from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from toporama.errors import ToporamaError

SNRC_SERVICE_URL = (
    "https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/NTS_SNRC/MapServer"
)
PRINT_SERVICE_URL = (
    "https://geoappext.nrcan.gc.ca/arcgis/rest/services/GPtools/NRCanPrintingTools/GPServer/Export%20Web%20Map"
)
TOPORAMA_CONFIG_URL = "https://atlas.gc.ca/toporama/fr/config-toporama-fra-min.json"
TOPORAMA_WMS_URL = "https://maps.geogratis.gc.ca/wms/toporama_fr"
TOPORAMA_BASEMAP_ID = "34ad6a2c-2bcf-bd20-111f-ce0421f62a53"
TOPORAMA_BASEMAP_TITLE = "CBME_CBCE_HS_RO_3978"
TOPORAMA_BASEMAP_URL = (
    "https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/CBME_CBCE_HS_RO_3978/MapServer"
)
TOPORAMA_BASEMAP_OPACITY = 0.15
TOPORAMA_THEME_LAYERS = [
    "toponymie",
    "frontieres",
    "reseau_routier",
    "reseau_ferroviaire",
    "reseau_aeronautique",
    "constructions",
    "hypsographie",
    "relief_formes",
    "hydrographie",
    "agglomeration",
    "limites",
]
SPATIAL_REFERENCE = {"wkid": 3978}
SSL_CONTEXT = ssl._create_unverified_context()


def fetch_json(
    url: str,
    params: dict[str, Any] | None = None,
    *,
    method: str = "GET",
) -> dict[str, Any]:
    encoded_params = urllib.parse.urlencode(params or {}, doseq=True).encode("utf-8")
    if method.upper() == "GET":
        request_url = f"{url}?{encoded_params.decode('utf-8')}" if params else url
        data = None
    else:
        request_url = url
        data = encoded_params

    request = urllib.request.Request(
        request_url,
        data=data,
        method=method.upper(),
        headers={"User-Agent": "toporama/0.1.0"},
    )

    try:
        with urllib.request.urlopen(request, timeout=60, context=SSL_CONTEXT) as response:
            return json.loads(response.read().decode("utf-8-sig"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ToporamaError(f"HTTP {exc.code} from {url}: {body}") from exc
    except urllib.error.URLError as exc:
        raise ToporamaError(f"Failed to reach {url}: {exc}") from exc


def download_file(url: str, output_path: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "toporama/0.1.0"})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(request, timeout=120, context=SSL_CONTEXT) as response:
        output_path.write_bytes(response.read())


def submit_export_job(web_map_json: dict[str, Any], *, output_format: str) -> str:
    payload = fetch_json(
        f"{PRINT_SERVICE_URL}/submitJob",
        {
            "f": "json",
            "Web_Map_as_JSON": json.dumps(web_map_json, separators=(",", ":")),
            "Format": output_format.upper(),
            "Layout_Template": "MAP_ONLY",
        },
        method="POST",
    )
    job_id = payload.get("jobId")
    if not job_id:
        raise ToporamaError(f"Export service did not return a job id: {payload}")
    return job_id


def wait_for_job(
    job_id: str,
    *,
    poll_interval: float = 1.0,
    timeout: float = 120.0,
) -> dict[str, Any]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = fetch_json(f"{PRINT_SERVICE_URL}/jobs/{job_id}", {"f": "json"})
        job_status = status.get("jobStatus")
        if job_status == "esriJobSucceeded":
            return status
        if job_status in {"esriJobFailed", "esriJobCancelled", "esriJobTimedOut"}:
            raise ToporamaError(f"Export job {job_id} failed with status {job_status}: {status}")
        time.sleep(poll_interval)
    raise ToporamaError(f"Timed out waiting for export job {job_id}.")


def get_output_file_url(job_id: str) -> str:
    payload = fetch_json(
        f"{PRINT_SERVICE_URL}/jobs/{job_id}/results/Output_File",
        {"f": "json", "returnType": "data"},
    )
    value = payload.get("value") or {}
    url = value.get("url")
    if not url:
        raise ToporamaError(f"Could not resolve output file URL for job {job_id}: {payload}")
    return url


def probe_services_summary() -> dict[str, Any]:
    config = fetch_json(TOPORAMA_CONFIG_URL)
    print_service = fetch_json(f"{PRINT_SERVICE_URL}?f=pjson")
    snrc_service = fetch_json(f"{SNRC_SERVICE_URL}?f=pjson")
    return {
        "configUrl": TOPORAMA_CONFIG_URL,
        "printServiceUrl": PRINT_SERVICE_URL,
        "snrcServiceUrl": SNRC_SERVICE_URL,
        "toporamaWmsUrl": TOPORAMA_WMS_URL,
        "toporamaThemeLayers": TOPORAMA_THEME_LAYERS,
        "basemapUrl": TOPORAMA_BASEMAP_URL,
        "mapSpatialReference": config["gcviz"]["mapframe"]["map"]["sr"],
        "printFormats": next(
            parameter["choiceList"]
            for parameter in print_service["parameters"]
            if parameter["name"] == "Format"
        ),
        "printLayouts": next(
            parameter["choiceList"]
            for parameter in print_service["parameters"]
            if parameter["name"] == "Layout_Template"
        ),
        "snrcLayers": [
            {
                "id": layer["id"],
                "name": layer["name"],
                "geometryType": layer["geometryType"],
            }
            for layer in snrc_service["layers"]
        ],
    }
