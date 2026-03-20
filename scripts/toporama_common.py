#!/usr/bin/env python3

from __future__ import annotations

import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SNRC_SERVICE_URL = (
    "https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/NTS_SNRC/MapServer"
)
PRINT_SERVICE_URL = (
    "https://geoappext.nrcan.gc.ca/arcgis/rest/services/GPtools/NRCanPrintingTools/GPServer/Export%20Web%20Map"
)
TOPORAMA_CONFIG_URL = "https://atlas.gc.ca/toporama/fr/config-toporama-fra-min.json"
TOPORAMA_WMS_URL = "https://maps.geogratis.gc.ca/wms/toporama_fr"
TOPORAMA_WMS_LAYER = "SCW-Toporama"
TOPORAMA_BASEMAP_URL = (
    "https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/BaseMaps/CBMT_CBCT_GEOM_3978/MapServer"
)
SPATIAL_REFERENCE = {"wkid": 3978}
SSL_CONTEXT = ssl._create_unverified_context()
INCH_TO_METERS = 0.0254
LEFT_MARGIN_IN = 0.5
RIGHT_MARGIN_IN = 0.5
TOP_MARGIN_IN = 0.5
BOTTOM_MARGIN_IN = 1.0
SCALE_BY_LAYER_ID = {
    2: 250000,
    3: 50000,
}


class ToporamaError(RuntimeError):
    pass


@dataclass(frozen=True)
class PrintProfile:
    width_px: int
    height_px: int
    dpi: int
    left_margin_px: int
    right_margin_px: int
    top_margin_px: int
    bottom_margin_px: int
    map_frame_width_px: int
    map_frame_height_px: int
    page_width_in: float
    page_height_in: float
    map_frame_width_in: float
    map_frame_height_in: float
    scale_denominator: int
    ground_width_m: float
    ground_height_m: float

    def as_dict(self) -> dict[str, Any]:
        return {
            "canvas": {
                "widthPx": self.width_px,
                "heightPx": self.height_px,
                "dpi": self.dpi,
                "pageWidthIn": self.page_width_in,
                "pageHeightIn": self.page_height_in,
            },
            "margins": {
                "leftPx": self.left_margin_px,
                "rightPx": self.right_margin_px,
                "topPx": self.top_margin_px,
                "bottomPx": self.bottom_margin_px,
                "leftIn": LEFT_MARGIN_IN,
                "rightIn": RIGHT_MARGIN_IN,
                "topIn": TOP_MARGIN_IN,
                "bottomIn": BOTTOM_MARGIN_IN,
            },
            "mapFrame": {
                "widthPx": self.map_frame_width_px,
                "heightPx": self.map_frame_height_px,
                "widthIn": self.map_frame_width_in,
                "heightIn": self.map_frame_height_in,
            },
            "scaleDenominator": self.scale_denominator,
            "groundCoverageMeters": {
                "width": self.ground_width_m,
                "height": self.ground_height_m,
            },
        }


def fetch_json(url: str, params: dict[str, Any] | None = None, *, method: str = "GET") -> dict[str, Any]:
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
        headers={"User-Agent": "toporama-print-generator/0.1"},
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
    request = urllib.request.Request(url, headers={"User-Agent": "toporama-print-generator/0.1"})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(request, timeout=120, context=SSL_CONTEXT) as response:
        output_path.write_bytes(response.read())


def margin_inches_to_px(inches: float, dpi: int) -> int:
    return int(round(inches * dpi))


def normalize_snrc(snrc: str) -> str:
    normalized = re.sub(r"[^0-9A-Za-z]", "", snrc).upper()
    if re.fullmatch(r"\d{3}[A-P]", normalized):
        return normalized
    if re.fullmatch(r"\d{3}[A-P]\d{2}", normalized):
        return normalized
    raise ToporamaError(
        "Unsupported SNRC format. Expected values like 031O or 031O/06."
    )


def snrc_layer_for_identif(identif: str) -> int:
    return 3 if len(identif) == 6 else 2


def query_snrc_feature(identif: str) -> dict[str, Any]:
    layer = snrc_layer_for_identif(identif)
    payload = fetch_json(
        f"{SNRC_SERVICE_URL}/{layer}/query",
        {
            "where": f"IDENTIF='{identif}'",
            "outFields": "IDENTIF,NAME",
            "returnGeometry": "true",
            "f": "pjson",
        },
    )
    features = payload.get("features", [])
    if len(features) != 1:
        raise ToporamaError(f"Expected exactly one SNRC feature for {identif}, got {len(features)}.")
    feature = features[0]
    feature["layerId"] = layer
    return feature


def query_snrc_extent(identif: str) -> dict[str, Any]:
    layer = snrc_layer_for_identif(identif)
    payload = fetch_json(
        f"{SNRC_SERVICE_URL}/{layer}/query",
        {
            "where": f"IDENTIF='{identif}'",
            "returnExtentOnly": "true",
            "f": "pjson",
        },
    )
    extent = payload.get("extent")
    if not extent:
        raise ToporamaError(f"No extent returned for {identif}.")
    return extent


def resolve_snrc(snrc: str) -> dict[str, Any]:
    identif = normalize_snrc(snrc)
    feature = query_snrc_feature(identif)
    extent = query_snrc_extent(identif)
    attributes = feature.get("attributes", {})
    return {
        "input": snrc,
        "identif": identif,
        "name": attributes.get("NAME"),
        "layerId": feature["layerId"],
        "layerName": "NTS_SNRC_50K" if feature["layerId"] == 3 else "NTS_SNRC_250K",
        "extent": extent,
        "geometry": feature.get("geometry"),
    }


def scale_denominator_for_layer(layer_id: int) -> int:
    try:
        return SCALE_BY_LAYER_ID[layer_id]
    except KeyError as exc:
        raise ToporamaError(f"No default scale configured for SNRC layer {layer_id}.") from exc


def build_print_profile(*, width: int, height: int, dpi: int, layer_id: int) -> PrintProfile:
    left_margin_px = margin_inches_to_px(LEFT_MARGIN_IN, dpi)
    right_margin_px = margin_inches_to_px(RIGHT_MARGIN_IN, dpi)
    top_margin_px = margin_inches_to_px(TOP_MARGIN_IN, dpi)
    bottom_margin_px = margin_inches_to_px(BOTTOM_MARGIN_IN, dpi)
    map_frame_width_px = width - left_margin_px - right_margin_px
    map_frame_height_px = height - top_margin_px - bottom_margin_px
    if map_frame_width_px <= 0 or map_frame_height_px <= 0:
        raise ToporamaError("Canvas is too small for the fixed physical margins.")

    page_width_in = width / dpi
    page_height_in = height / dpi
    map_frame_width_in = map_frame_width_px / dpi
    map_frame_height_in = map_frame_height_px / dpi
    scale_denominator = scale_denominator_for_layer(layer_id)
    ground_width_m = map_frame_width_in * INCH_TO_METERS * scale_denominator
    ground_height_m = map_frame_height_in * INCH_TO_METERS * scale_denominator

    return PrintProfile(
        width_px=width,
        height_px=height,
        dpi=dpi,
        left_margin_px=left_margin_px,
        right_margin_px=right_margin_px,
        top_margin_px=top_margin_px,
        bottom_margin_px=bottom_margin_px,
        map_frame_width_px=map_frame_width_px,
        map_frame_height_px=map_frame_height_px,
        page_width_in=page_width_in,
        page_height_in=page_height_in,
        map_frame_width_in=map_frame_width_in,
        map_frame_height_in=map_frame_height_in,
        scale_denominator=scale_denominator,
        ground_width_m=ground_width_m,
        ground_height_m=ground_height_m,
    )


def compute_render_extent(resolved_snrc: dict[str, Any], profile: PrintProfile) -> dict[str, Any]:
    source_extent = resolved_snrc["extent"]
    center_x = (source_extent["xmin"] + source_extent["xmax"]) / 2
    center_y = (source_extent["ymin"] + source_extent["ymax"]) / 2
    half_width = profile.ground_width_m / 2
    half_height = profile.ground_height_m / 2
    return {
        "xmin": center_x - half_width,
        "ymin": center_y - half_height,
        "xmax": center_x + half_width,
        "ymax": center_y + half_height,
        "spatialReference": SPATIAL_REFERENCE,
    }


def build_web_map_json(extent: dict[str, Any], *, width: int, height: int, dpi: int) -> dict[str, Any]:
    return {
        "mapOptions": {
            "showAttribution": False,
            "extent": {
                "xmin": extent["xmin"],
                "ymin": extent["ymin"],
                "xmax": extent["xmax"],
                "ymax": extent["ymax"],
                "spatialReference": SPATIAL_REFERENCE,
            },
            "spatialReference": SPATIAL_REFERENCE,
        },
        "operationalLayers": [
            {
                "id": "62e7429b-b08a-9325-45dd-4fbff4f67858",
                "title": "CBMT_CBCT_GEOM_3978",
                "opacity": 1,
                "minScale": 60000000,
                "maxScale": 12500,
                "url": TOPORAMA_BASEMAP_URL,
            },
            {
                "id": "bbbb469d-aaaa-c8f5-175c-645270a6b6fe",
                "title": "Toporama",
                "opacity": 1,
                "minScale": 0,
                "maxScale": 0,
                "url": TOPORAMA_WMS_URL,
                "type": "wms",
                "version": "1.3.0",
                "transparentBackground": True,
                "visibleLayers": [TOPORAMA_WMS_LAYER],
            },
            {
                "id": "gcviz-symbol",
                "opacity": 1,
                "minScale": 0,
                "maxScale": 0,
                "featureCollection": {"layers": []},
            },
            {
                "id": "map1_holder_graphics",
                "opacity": 1,
                "minScale": 0,
                "maxScale": 0,
                "featureCollection": {"layers": []},
            },
        ],
        "exportOptions": {
            "outputSize": [width, height],
            "dpi": dpi,
        },
    }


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


def wait_for_job(job_id: str, *, poll_interval: float = 1.0, timeout: float = 120.0) -> dict[str, Any]:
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
