from __future__ import annotations

import pytest

from toporama.client import probe_services_summary
from toporama.render import render_command
from toporama.snrc import resolve_snrc


@pytest.mark.live
def test_live_resolve_snrc():
    resolved = resolve_snrc("031O/06")
    assert resolved["identif"] == "031O06"
    assert resolved["layerId"] == 3


@pytest.mark.live
def test_live_probe_services_summary():
    summary = probe_services_summary()
    assert "JPG" in summary["printFormats"]
    assert "SVG" in summary["printFormats"]
    assert summary["mapSpatialReference"]["wkid"] == 3978


@pytest.mark.live
def test_live_render_dry_run(tmp_path):
    payload = render_command(
        snrc="031O/06",
        output_format="jpg",
        output=str(tmp_path / "out.jpg"),
        width=2400,
        height=3150,
        dpi=300,
        line_geojson=None,
        index_map=False,
        dry_run=True,
    )
    assert payload["resolved"]["identif"] == "031O06"


@pytest.mark.live
def test_live_render_svg_output(tmp_path):
    output_path = tmp_path / "out.svg"
    payload = render_command(
        snrc="031O/06",
        output_format="svg",
        output=str(output_path),
        width=2400,
        height=3150,
        dpi=300,
        line_geojson=None,
        index_map=False,
        dry_run=False,
    )

    assert payload["outputPath"] == str(output_path)
    assert "<svg" in output_path.read_text(encoding="utf-8")
