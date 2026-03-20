#!/usr/bin/env python3

from __future__ import annotations

import json
import math
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pyproj import Transformer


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
INCH_TO_METERS = 0.0254
LEFT_MARGIN_IN = 0.5
RIGHT_MARGIN_IN = 0.5
TOP_MARGIN_IN = 0.5
BOTTOM_MARGIN_IN = 1.0
SCALE_BY_LAYER_ID = {
    2: 250000,
    3: 50000,
}
UTM_TICK_INTERVAL_BY_SCALE = {
    50000: 1000,
    250000: 10000,
}
UTM_SAMPLE_COUNT = 257
LINE_INPUT_CRS_EPSG = 4326
LINE_OUTPUT_CRS_EPSG = 3978
LINE_HALO_WIDTH_PX = 6
LINE_CORE_WIDTH_PX = 3
LINE_HALO_COLOR = [255, 255, 255, 255]
LINE_CORE_COLOR = [214, 40, 40, 255]
INDEX_AOI_OUTLINE_WIDTH_PX = 2
INDEX_AOI_OUTLINE_COLOR = [0, 0, 0, 255]
INDEX_AOI_FILL_COLOR = [0, 0, 0, 0]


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


@dataclass(frozen=True)
class UTMRulerTick:
    value_m: int
    value_km: int
    position_px: float
    label: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "valueMeters": self.value_m,
            "valueKilometers": self.value_km,
            "positionPx": self.position_px,
            "label": self.label,
        }


@dataclass(frozen=True)
class UTMRulers:
    zone: int
    hemisphere: str
    epsg: int
    center_lon: float
    center_lat: float
    tick_interval_m: int
    bottom_ticks: tuple[UTMRulerTick, ...]
    left_ticks: tuple[UTMRulerTick, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "crs": {
                "zone": self.zone,
                "hemisphere": self.hemisphere,
                "epsg": self.epsg,
                "centerLon": self.center_lon,
                "centerLat": self.center_lat,
            },
            "tickIntervalMeters": self.tick_interval_m,
            "bottom": [tick.as_dict() for tick in self.bottom_ticks],
            "left": [tick.as_dict() for tick in self.left_ticks],
        }


@dataclass(frozen=True)
class LineOverlay:
    source_path: str
    source_geometry_types: tuple[str, ...]
    input_part_count: int
    transformed_part_count: int
    clipped_part_count: int
    transformed_bbox: dict[str, float] | None
    clipped_bbox: dict[str, float] | None
    feature_collection_layers: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "sourcePath": self.source_path,
            "sourceGeometryTypes": list(self.source_geometry_types),
            "inputPartCount": self.input_part_count,
            "transformedPartCount": self.transformed_part_count,
            "clippedPartCount": self.clipped_part_count,
            "transformedBbox": self.transformed_bbox,
            "clippedBbox": self.clipped_bbox,
            "injectedIntoWebMap": bool(self.feature_collection_layers),
        }


@dataclass(frozen=True)
class AOIOverlay:
    feature_collection_layers: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "injectedIntoWebMap": bool(self.feature_collection_layers),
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


def derive_index_context_snrc(resolved_snrc: dict[str, Any]) -> dict[str, Any]:
    identif = resolved_snrc["identif"]
    if resolved_snrc["layerId"] == 2:
        return resolved_snrc
    return resolve_snrc(identif[:4])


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


def utm_tick_interval_for_scale(scale_denominator: int) -> int:
    try:
        return UTM_TICK_INTERVAL_BY_SCALE[scale_denominator]
    except KeyError as exc:
        raise ToporamaError(
            f"No default UTM tick interval configured for scale 1:{scale_denominator}."
        ) from exc


def derive_utm_crs(extent: dict[str, Any]) -> dict[str, float | int | str]:
    center_x = (extent["xmin"] + extent["xmax"]) / 2
    center_y = (extent["ymin"] + extent["ymax"]) / 2
    lon_lat_transformer = Transformer.from_crs(3978, 4326, always_xy=True)
    center_lon, center_lat = lon_lat_transformer.transform(center_x, center_y)
    zone = max(1, min(60, int(math.floor((center_lon + 180.0) / 6.0)) + 1))
    hemisphere = "N" if center_lat >= 0 else "S"
    epsg = 32600 + zone if hemisphere == "N" else 32700 + zone
    return {
        "zone": zone,
        "hemisphere": hemisphere,
        "epsg": epsg,
        "centerLon": center_lon,
        "centerLat": center_lat,
    }


def _sample_boundary(
    extent: dict[str, Any],
    *,
    edge: str,
    transformer: Transformer,
) -> list[dict[str, float]]:
    if edge not in {"bottom", "left"}:
        raise ToporamaError(f"Unsupported edge {edge}.")

    xmin = extent["xmin"]
    xmax = extent["xmax"]
    ymin = extent["ymin"]
    ymax = extent["ymax"]
    samples: list[dict[str, float]] = []
    for index in range(UTM_SAMPLE_COUNT):
        fraction = index / (UTM_SAMPLE_COUNT - 1)
        if edge == "bottom":
            x_3978 = xmin + (xmax - xmin) * fraction
            y_3978 = ymin
        else:
            x_3978 = xmin
            y_3978 = ymax - (ymax - ymin) * fraction
        easting, northing = transformer.transform(x_3978, y_3978)
        samples.append(
            {
                "fraction": fraction,
                "easting": easting,
                "northing": northing,
            }
        )
    return samples


def _collect_axis_ticks(
    samples: list[dict[str, float]],
    *,
    axis_key: str,
    interval_m: int,
) -> list[tuple[int, float]]:
    seen: dict[int, float] = {}
    for left_sample, right_sample in zip(samples, samples[1:]):
        left_value = left_sample[axis_key]
        right_value = right_sample[axis_key]
        if math.isclose(left_value, right_value):
            continue

        low = min(left_value, right_value)
        high = max(left_value, right_value)
        next_value = math.ceil((low - 1e-9) / interval_m) * interval_m
        while next_value <= high + 1e-9:
            tick_value = int(round(next_value))
            if tick_value not in seen:
                segment_fraction = (next_value - left_value) / (right_value - left_value)
                if -1e-9 <= segment_fraction <= 1 + 1e-9:
                    page_fraction = left_sample["fraction"] + segment_fraction * (
                        right_sample["fraction"] - left_sample["fraction"]
                    )
                    seen[tick_value] = page_fraction
            next_value += interval_m
    return sorted(seen.items())


def _suffix_labels(values_km: list[int]) -> list[str]:
    texts = [str(value) for value in values_km]
    if not texts:
        return []
    common_prefix = texts[0]
    for text in texts[1:]:
        prefix_length = 0
        max_prefix = min(len(common_prefix), len(text))
        while prefix_length < max_prefix and common_prefix[prefix_length] == text[prefix_length]:
            prefix_length += 1
        common_prefix = common_prefix[:prefix_length]
        if not common_prefix:
            break
    suffixes = [text[len(common_prefix) :] for text in texts]
    if any(not suffix for suffix in suffixes):
        return texts
    return suffixes


def build_utm_rulers(extent: dict[str, Any], profile: PrintProfile) -> UTMRulers:
    utm_crs = derive_utm_crs(extent)
    tick_interval_m = utm_tick_interval_for_scale(profile.scale_denominator)
    transformer = Transformer.from_crs(3978, utm_crs["epsg"], always_xy=True)

    bottom_samples = _sample_boundary(extent, edge="bottom", transformer=transformer)
    left_samples = _sample_boundary(extent, edge="left", transformer=transformer)
    bottom_ticks_raw = _collect_axis_ticks(bottom_samples, axis_key="easting", interval_m=tick_interval_m)
    left_ticks_raw = _collect_axis_ticks(left_samples, axis_key="northing", interval_m=tick_interval_m)

    bottom_values_km = [value_m // 1000 for value_m, _ in bottom_ticks_raw]
    left_values_km = [value_m // 1000 for value_m, _ in left_ticks_raw]
    bottom_labels = _suffix_labels(bottom_values_km)
    left_labels = _suffix_labels(left_values_km)

    bottom_ticks = tuple(
        UTMRulerTick(
            value_m=value_m,
            value_km=value_m // 1000,
            position_px=profile.left_margin_px + fraction * profile.map_frame_width_px,
            label=label,
        )
        for (value_m, fraction), label in zip(bottom_ticks_raw, bottom_labels)
    )
    left_ticks = tuple(
        UTMRulerTick(
            value_m=value_m,
            value_km=value_m // 1000,
            position_px=profile.top_margin_px + fraction * profile.map_frame_height_px,
            label=label,
        )
        for (value_m, fraction), label in zip(left_ticks_raw, left_labels)
    )

    return UTMRulers(
        zone=int(utm_crs["zone"]),
        hemisphere=str(utm_crs["hemisphere"]),
        epsg=int(utm_crs["epsg"]),
        center_lon=float(utm_crs["centerLon"]),
        center_lat=float(utm_crs["centerLat"]),
        tick_interval_m=tick_interval_m,
        bottom_ticks=bottom_ticks,
        left_ticks=left_ticks,
    )


def _extract_line_parts_from_geojson(node: dict[str, Any]) -> tuple[list[list[list[float]]], set[str]]:
    node_type = node.get("type")
    if not node_type:
        raise ToporamaError("GeoJSON object is missing a type.")

    if node_type == "FeatureCollection":
        parts: list[list[list[float]]] = []
        geometry_types: set[str] = set()
        for feature in node.get("features", []):
            if not isinstance(feature, dict):
                continue
            child_parts, child_types = _extract_line_parts_from_geojson(feature)
            parts.extend(child_parts)
            geometry_types.update(child_types)
        return parts, geometry_types

    if node_type == "Feature":
        geometry = node.get("geometry")
        if geometry is None:
            return [], set()
        if not isinstance(geometry, dict):
            raise ToporamaError("GeoJSON feature geometry must be an object.")
        return _extract_line_parts_from_geojson(geometry)

    if node_type == "LineString":
        coordinates = node.get("coordinates")
        if not isinstance(coordinates, list):
            raise ToporamaError("GeoJSON LineString coordinates must be an array.")
        return [_validate_line_part(coordinates)], {"LineString"}

    if node_type == "MultiLineString":
        coordinates = node.get("coordinates")
        if not isinstance(coordinates, list):
            raise ToporamaError("GeoJSON MultiLineString coordinates must be an array.")
        return [_validate_line_part(part) for part in coordinates], {"MultiLineString"}

    return [], {node_type}


def _validate_line_part(coordinates: list[Any]) -> list[list[float]]:
    if len(coordinates) < 2:
        raise ToporamaError("Line geometries must contain at least two coordinates.")
    part: list[list[float]] = []
    for point in coordinates:
        if not isinstance(point, list) or len(point) < 2:
            raise ToporamaError("GeoJSON line coordinates must be [x, y] pairs.")
        x, y = point[0], point[1]
        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            raise ToporamaError("GeoJSON line coordinates must be numeric.")
        part.append([float(x), float(y)])
    return part


def load_geojson_line_parts(source_path: Path) -> tuple[list[list[list[float]]], tuple[str, ...]]:
    try:
        payload = json.loads(source_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ToporamaError(f"GeoJSON file not found: {source_path}") from exc
    except json.JSONDecodeError as exc:
        raise ToporamaError(f"Invalid GeoJSON in {source_path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise ToporamaError("GeoJSON root must be an object.")

    parts, geometry_types = _extract_line_parts_from_geojson(payload)
    accepted_types = tuple(sorted(geometry_type for geometry_type in geometry_types if geometry_type in {"LineString", "MultiLineString"}))
    if not parts:
        raise ToporamaError(
            "GeoJSON file does not contain any supported LineString or MultiLineString geometry."
        )
    return parts, accepted_types


def transform_line_parts(parts: list[list[list[float]]], *, from_epsg: int, to_epsg: int) -> list[list[list[float]]]:
    transformer = Transformer.from_crs(from_epsg, to_epsg, always_xy=True)
    transformed_parts: list[list[list[float]]] = []
    for part in parts:
        transformed_part = []
        for x, y in part:
            tx, ty = transformer.transform(x, y)
            transformed_part.append([float(tx), float(ty)])
        transformed_parts.append(transformed_part)
    return transformed_parts


def _compute_region_code(x: float, y: float, extent: dict[str, Any]) -> int:
    code = 0
    if x < extent["xmin"]:
        code |= 1
    elif x > extent["xmax"]:
        code |= 2
    if y < extent["ymin"]:
        code |= 4
    elif y > extent["ymax"]:
        code |= 8
    return code


def clip_segment_to_extent(
    start: list[float],
    end: list[float],
    extent: dict[str, Any],
) -> tuple[list[float], list[float]] | None:
    x1, y1 = start
    x2, y2 = end
    code1 = _compute_region_code(x1, y1, extent)
    code2 = _compute_region_code(x2, y2, extent)

    while True:
        if not (code1 | code2):
            return [x1, y1], [x2, y2]
        if code1 & code2:
            return None

        code_out = code1 or code2
        if code_out & 8:
            x = x1 + (x2 - x1) * (extent["ymax"] - y1) / (y2 - y1)
            y = extent["ymax"]
        elif code_out & 4:
            x = x1 + (x2 - x1) * (extent["ymin"] - y1) / (y2 - y1)
            y = extent["ymin"]
        elif code_out & 2:
            y = y1 + (y2 - y1) * (extent["xmax"] - x1) / (x2 - x1)
            x = extent["xmax"]
        else:
            y = y1 + (y2 - y1) * (extent["xmin"] - x1) / (x2 - x1)
            x = extent["xmin"]

        if code_out == code1:
            x1, y1 = x, y
            code1 = _compute_region_code(x1, y1, extent)
        else:
            x2, y2 = x, y
            code2 = _compute_region_code(x2, y2, extent)


def _points_match(left: list[float], right: list[float], *, tolerance: float = 1e-6) -> bool:
    return math.isclose(left[0], right[0], abs_tol=tolerance) and math.isclose(left[1], right[1], abs_tol=tolerance)


def clip_line_parts_to_extent(parts: list[list[list[float]]], extent: dict[str, Any]) -> list[list[list[float]]]:
    clipped_parts: list[list[list[float]]] = []
    for part in parts:
        current_part: list[list[float]] = []
        for start, end in zip(part, part[1:]):
            clipped_segment = clip_segment_to_extent(start, end, extent)
            if clipped_segment is None:
                if len(current_part) >= 2:
                    clipped_parts.append(current_part)
                current_part = []
                continue

            clipped_start, clipped_end = clipped_segment
            if not current_part:
                current_part = [clipped_start, clipped_end]
                continue
            if _points_match(current_part[-1], clipped_start):
                if not _points_match(current_part[-1], clipped_end):
                    current_part.append(clipped_end)
                continue
            if len(current_part) >= 2:
                clipped_parts.append(current_part)
            current_part = [clipped_start, clipped_end]
        if len(current_part) >= 2:
            clipped_parts.append(current_part)
    return clipped_parts


def compute_line_parts_bbox(parts: list[list[list[float]]]) -> dict[str, float] | None:
    if not parts:
        return None
    xs = [point[0] for part in parts for point in part]
    ys = [point[1] for part in parts for point in part]
    return {
        "xmin": min(xs),
        "ymin": min(ys),
        "xmax": max(xs),
        "ymax": max(ys),
        "spatialReference": SPATIAL_REFERENCE,
    }


def _make_polyline_feature_collection_layer(
    parts: list[list[list[float]]],
    *,
    layer_id: str,
    title: str,
    color: list[int],
    width_px: int,
) -> dict[str, Any]:
    features = [
        {
            "geometry": {
                "paths": [part],
                "spatialReference": SPATIAL_REFERENCE,
            },
            "attributes": {"OBJECTID": index},
        }
        for index, part in enumerate(parts, start=1)
    ]
    return {
        "id": layer_id,
        "title": title,
        "opacity": 1,
        "minScale": 0,
        "maxScale": 0,
        "featureCollection": {
            "layers": [
                {
                    "layerDefinition": {
                        "name": title,
                        "geometryType": "esriGeometryPolyline",
                        "objectIdField": "OBJECTID",
                        "fields": [
                            {
                                "name": "OBJECTID",
                                "type": "esriFieldTypeOID",
                                "alias": "OBJECTID",
                            }
                        ],
                        "drawingInfo": {
                            "renderer": {
                                "type": "simple",
                                "symbol": {
                                    "type": "esriSLS",
                                    "style": "esriSLSSolid",
                                    "color": color,
                                    "width": width_px,
                                },
                            }
                        },
                    },
                    "featureSet": {
                        "geometryType": "esriGeometryPolyline",
                        "features": features,
                    },
                }
            ]
        },
    }


def _make_polygon_feature_collection_layer(
    rings: list[list[list[float]]],
    *,
    layer_id: str,
    title: str,
    outline_color: list[int],
    outline_width_px: int,
    fill_color: list[int],
) -> dict[str, Any]:
    features = [
        {
            "geometry": {
                "rings": [ring],
                "spatialReference": SPATIAL_REFERENCE,
            },
            "attributes": {"OBJECTID": index},
        }
        for index, ring in enumerate(rings, start=1)
    ]
    return {
        "id": layer_id,
        "title": title,
        "opacity": 1,
        "minScale": 0,
        "maxScale": 0,
        "featureCollection": {
            "layers": [
                {
                    "layerDefinition": {
                        "name": title,
                        "geometryType": "esriGeometryPolygon",
                        "objectIdField": "OBJECTID",
                        "fields": [
                            {
                                "name": "OBJECTID",
                                "type": "esriFieldTypeOID",
                                "alias": "OBJECTID",
                            }
                        ],
                        "drawingInfo": {
                            "renderer": {
                                "type": "simple",
                                "symbol": {
                                    "type": "esriSFS",
                                    "style": "esriSFSSolid",
                                    "color": fill_color,
                                    "outline": {
                                        "type": "esriSLS",
                                        "style": "esriSLSSolid",
                                        "color": outline_color,
                                        "width": outline_width_px,
                                    },
                                },
                            }
                        },
                    },
                    "featureSet": {
                        "geometryType": "esriGeometryPolygon",
                        "features": features,
                    },
                }
            ]
        },
    }


def build_line_overlay(source_path: Path, extent: dict[str, Any]) -> LineOverlay:
    input_parts, accepted_geometry_types = load_geojson_line_parts(source_path)
    transformed_parts = transform_line_parts(
        input_parts,
        from_epsg=LINE_INPUT_CRS_EPSG,
        to_epsg=LINE_OUTPUT_CRS_EPSG,
    )
    clipped_parts = clip_line_parts_to_extent(transformed_parts, extent)
    feature_collection_layers: tuple[dict[str, Any], ...] = ()
    if clipped_parts:
        feature_collection_layers = (
            _make_polyline_feature_collection_layer(
                clipped_parts,
                layer_id="gcviz-symbol",
                title="Line Overlay Halo",
                color=LINE_HALO_COLOR,
                width_px=LINE_HALO_WIDTH_PX,
            ),
            _make_polyline_feature_collection_layer(
                clipped_parts,
                layer_id="map1_holder_graphics",
                title="Line Overlay Core",
                color=LINE_CORE_COLOR,
                width_px=LINE_CORE_WIDTH_PX,
            ),
        )

    return LineOverlay(
        source_path=str(source_path),
        source_geometry_types=accepted_geometry_types,
        input_part_count=len(input_parts),
        transformed_part_count=len(transformed_parts),
        clipped_part_count=len(clipped_parts),
        transformed_bbox=compute_line_parts_bbox(transformed_parts),
        clipped_bbox=compute_line_parts_bbox(clipped_parts),
        feature_collection_layers=feature_collection_layers,
    )


def build_aoi_overlay(extent: dict[str, Any]) -> AOIOverlay:
    ring = [
        [extent["xmin"], extent["ymin"]],
        [extent["xmin"], extent["ymax"]],
        [extent["xmax"], extent["ymax"]],
        [extent["xmax"], extent["ymin"]],
        [extent["xmin"], extent["ymin"]],
    ]
    return AOIOverlay(
        feature_collection_layers=(
            _make_polygon_feature_collection_layer(
                [ring],
                layer_id="gcviz-symbol",
                title="AOI Overlay",
                outline_color=INDEX_AOI_OUTLINE_COLOR,
                outline_width_px=INDEX_AOI_OUTLINE_WIDTH_PX,
                fill_color=INDEX_AOI_FILL_COLOR,
            ),
        )
    )


def build_web_map_json(
    extent: dict[str, Any],
    *,
    width: int,
    height: int,
    dpi: int,
    line_overlay: LineOverlay | None = None,
    overlay_layers: tuple[dict[str, Any], ...] | None = None,
) -> dict[str, Any]:
    resolved_overlay_layers = overlay_layers
    if resolved_overlay_layers is None:
        resolved_overlay_layers = line_overlay.feature_collection_layers if line_overlay else ()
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
                "id": TOPORAMA_BASEMAP_ID,
                "title": TOPORAMA_BASEMAP_TITLE,
                "opacity": TOPORAMA_BASEMAP_OPACITY,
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
                "visibleLayers": TOPORAMA_THEME_LAYERS,
            },
            resolved_overlay_layers[0]
            if len(resolved_overlay_layers) > 0
            else {
                "id": "gcviz-symbol",
                "opacity": 1,
                "minScale": 0,
                "maxScale": 0,
                "featureCollection": {"layers": []},
            },
            resolved_overlay_layers[1]
            if len(resolved_overlay_layers) > 1
            else {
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
