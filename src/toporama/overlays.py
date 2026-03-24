from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from pyproj import Transformer

from toporama.client import SPATIAL_REFERENCE
from toporama.errors import ToporamaError
from toporama.models import AOIOverlay, LineOverlay

LINE_INPUT_CRS_EPSG = 4326
LINE_OUTPUT_CRS_EPSG = 3978
LINE_HALO_WIDTH_PX = 6
LINE_CORE_WIDTH_PX = 3
LINE_HALO_COLOR = [255, 255, 255, 255]
LINE_CORE_COLOR = [214, 40, 40, 255]
INDEX_AOI_OUTLINE_WIDTH_PX = 2
INDEX_AOI_OUTLINE_COLOR = [0, 0, 0, 255]
INDEX_AOI_FILL_COLOR = [0, 0, 0, 0]


def _extract_line_parts_from_geojson(
    node: dict[str, Any],
) -> tuple[list[list[list[float]]], set[str]]:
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
    accepted_types = tuple(
        sorted(
            geometry_type
            for geometry_type in geometry_types
            if geometry_type in {"LineString", "MultiLineString"}
        )
    )
    if not parts:
        raise ToporamaError(
            "GeoJSON file does not contain any supported LineString or MultiLineString geometry."
        )
    return parts, accepted_types


def transform_line_parts(
    parts: list[list[list[float]]],
    *,
    from_epsg: int,
    to_epsg: int,
) -> list[list[list[float]]]:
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
    return math.isclose(left[0], right[0], abs_tol=tolerance) and math.isclose(
        left[1], right[1], abs_tol=tolerance
    )


def clip_line_parts_to_extent(
    parts: list[list[list[float]]],
    extent: dict[str, Any],
) -> list[list[list[float]]]:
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
