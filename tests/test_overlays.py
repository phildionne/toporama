from __future__ import annotations

from pathlib import Path

import pytest

from toporama.errors import ToporamaError
from toporama.overlays import (
    build_line_overlay,
    clip_line_parts_to_extent,
    compute_line_parts_bbox,
    load_geojson_line_parts,
    transform_line_parts,
)

FIXTURES = Path(__file__).parent / "fixtures"
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_load_geojson_line_parts_accepts_example_file():
    parts, geometry_types = load_geojson_line_parts(EXAMPLES / "example.geojson")

    assert parts
    assert geometry_types == ("LineString",)


def test_load_geojson_line_parts_rejects_missing_file():
    with pytest.raises(ToporamaError):
        load_geojson_line_parts(FIXTURES / "missing.geojson")


def test_transform_and_clip_line_parts():
    parts, _ = load_geojson_line_parts(EXAMPLES / "example.geojson")
    transformed = transform_line_parts(parts, from_epsg=4326, to_epsg=3978)
    bbox = compute_line_parts_bbox(transformed)

    assert bbox is not None

    clipped = clip_line_parts_to_extent(
        transformed,
        {
            "xmin": bbox["xmin"],
            "ymin": bbox["ymin"],
            "xmax": (bbox["xmin"] + bbox["xmax"]) / 2,
            "ymax": bbox["ymax"],
        },
    )

    assert clipped


def test_build_line_overlay_reports_injected_layers():
    parts, _ = load_geojson_line_parts(EXAMPLES / "example.geojson")
    transformed = transform_line_parts(parts, from_epsg=4326, to_epsg=3978)
    bbox = compute_line_parts_bbox(transformed)

    overlay = build_line_overlay(
        EXAMPLES / "example.geojson",
        {
            "xmin": bbox["xmin"],
            "ymin": bbox["ymin"],
            "xmax": bbox["xmax"],
            "ymax": bbox["ymax"],
        },
    )

    assert overlay.input_part_count >= 1
    assert overlay.transformed_part_count >= 1
    assert overlay.feature_collection_layers
