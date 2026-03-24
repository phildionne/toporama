from __future__ import annotations

from dataclasses import dataclass
from typing import Any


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
                "leftIn": 0.5,
                "rightIn": 0.5,
                "topIn": 0.5,
                "bottomIn": 1.0,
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
