from __future__ import annotations

import json
from pathlib import Path

from toporama.snrc import (
    build_print_profile,
    build_utm_rulers,
    compute_render_extent,
    normalize_snrc,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load_json(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_normalize_snrc_accepts_50k_and_250k():
    assert normalize_snrc("031O/06") == "031O06"
    assert normalize_snrc("031o") == "031O"


def test_build_print_profile_uses_fixed_margins():
    profile = build_print_profile(width=2400, height=3150, dpi=300, layer_id=3)

    assert profile.left_margin_px == 150
    assert profile.bottom_margin_px == 300
    assert profile.map_frame_width_px == 2100
    assert profile.map_frame_height_px == 2700
    assert profile.scale_denominator == 50000


def test_compute_render_extent_is_centered_on_sheet_extent():
    extents = load_json("expected_extents.json")
    profile = build_print_profile(width=2400, height=3150, dpi=300, layer_id=3)
    resolved = {"extent": extents["031O06"]}

    render_extent = compute_render_extent(resolved, profile)

    source_center_x = (extents["031O06"]["xmin"] + extents["031O06"]["xmax"]) / 2
    source_center_y = (extents["031O06"]["ymin"] + extents["031O06"]["ymax"]) / 2
    render_center_x = (render_extent["xmin"] + render_extent["xmax"]) / 2
    render_center_y = (render_extent["ymin"] + render_extent["ymax"]) / 2

    assert render_center_x == source_center_x
    assert render_center_y == source_center_y


def test_build_utm_rulers_emits_suffix_labels():
    extents = load_json("expected_extents.json")
    profile = build_print_profile(width=2400, height=3150, dpi=300, layer_id=3)

    rulers = build_utm_rulers(extents["031O06"], profile)

    assert rulers.bottom_ticks
    assert rulers.left_ticks
    assert all(tick.label for tick in rulers.bottom_ticks)
    assert all(tick.label for tick in rulers.left_ticks)
