from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest

from toporama.errors import ToporamaError
from toporama.page import compose_svg_page
from toporama.render import build_web_map_json, render_command, validate_output_path


def test_build_web_map_json_uses_expected_layer_stack():
    payload = build_web_map_json(
        {
            "xmin": 1,
            "ymin": 2,
            "xmax": 3,
            "ymax": 4,
        },
        width=2100,
        height=2700,
        dpi=300,
    )

    assert payload["mapOptions"]["extent"]["spatialReference"]["wkid"] == 3978
    assert payload["operationalLayers"][0]["title"] == "CBME_CBCE_HS_RO_3978"
    assert payload["operationalLayers"][1]["type"] == "wms"
    assert payload["exportOptions"]["outputSize"] == [2100, 2700]


def test_validate_output_path_accepts_svg(tmp_path):
    validate_output_path(tmp_path / "out.svg", "svg")
    with pytest.raises(ToporamaError):
        validate_output_path(tmp_path / "out.jpg", "svg")


def test_compose_svg_page_outputs_svg_document(tmp_path):
    rendered_map_path = tmp_path / "rendered-map.svg"
    rendered_map_path.write_text(
        (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2100 2700">'
            '<g id="map"><rect x="0" y="0" width="2100" height="2700" fill="#ddd"/></g>'
            "</svg>"
        ),
        encoding="utf-8",
    )
    output_path = tmp_path / "out.svg"
    profile = type(
        "Profile",
        (),
        {
            "width_px": 2400,
            "height_px": 3150,
            "map_frame_width_px": 2100,
            "map_frame_height_px": 2700,
            "left_margin_px": 150,
            "top_margin_px": 150,
            "dpi": 300,
        },
    )()
    compose_svg_page(
        rendered_map_path,
        output_path,
        profile=profile,
        utm_layout={
            "bottom": {"baseline": [[150, 2924], [2250, 2924]], "ticks": []},
            "left": {"baseline": [[126, 150], [126, 2850]], "ticks": []},
        },
        scale_bar_layout={
            "baseline": [[1800, 3020], [2200, 3020]],
            "scaleText": "1:50,000",
            "scaleTextPosition": [1650, 2970],
            "ticks": [],
        },
        north_indicator_layout={
            "label": "N",
            "textPosition": [2300, 12],
            "shaft": [[2350, 50], [2350, 120]],
            "head": [[2350, 32], [2340, 50], [2360, 50]],
        },
        copyright_layout={"text": "copyright", "textPosition": [900, 3120]},
    )

    root = ET.parse(output_path).getroot()
    assert root.tag.endswith("svg")
    assert any(element.tag.endswith("text") for element in root.iter())
    assert sum(1 for element in root.iter() if element.tag.endswith("svg")) >= 2


def test_compose_svg_page_rejects_non_svg_input(tmp_path):
    rendered_map_path = tmp_path / "rendered-map.svg"
    rendered_map_path.write_text("<html></html>", encoding="utf-8")
    output_path = tmp_path / "out.svg"
    profile = type(
        "Profile",
        (),
        {
            "width_px": 2400,
            "height_px": 3150,
            "map_frame_width_px": 2100,
            "map_frame_height_px": 2700,
            "left_margin_px": 150,
            "top_margin_px": 150,
            "dpi": 300,
        },
    )()

    with pytest.raises(ToporamaError):
        compose_svg_page(
            rendered_map_path,
            output_path,
            profile=profile,
            utm_layout={
                "bottom": {"baseline": [[0, 0], [1, 1]], "ticks": []},
                "left": {"baseline": [[0, 0], [1, 1]], "ticks": []},
            },
            scale_bar_layout={
                "baseline": [[0, 0], [1, 1]],
                "scaleText": "1:50,000",
                "scaleTextPosition": [0, 0],
                "ticks": [],
            },
            north_indicator_layout={
                "label": "N",
                "textPosition": [0, 0],
                "shaft": [[0, 0], [1, 1]],
                "head": [[0, 0], [1, 1], [2, 2]],
            },
            copyright_layout={"text": "copyright", "textPosition": [0, 0]},
        )


def test_render_command_dry_run_is_offline_with_stubbed_resolve(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "toporama.render.resolve_snrc",
        lambda snrc: {
            "input": snrc,
            "identif": "031O06",
            "name": "LAC DUPLESSIS",
            "layerId": 3,
            "layerName": "NTS_SNRC_50K",
            "extent": {
                "xmin": 1455091.6493000016,
                "ymin": 30843.8973999992,
                "xmax": 1499833.2215000016,
                "ymax": 69097.9664999992,
                "spatialReference": {"wkid": 3978},
            },
            "geometry": None,
        },
    )

    payload = render_command(
        snrc="031O/06",
        output_format="svg",
        output=str(tmp_path / "out.svg"),
        width=2400,
        height=3150,
        dpi=300,
        line_geojson=None,
        index_map=False,
        dry_run=True,
    )

    assert payload["resolved"]["identif"] == "031O06"
    assert payload["printProfile"]["scaleDenominator"] == 50000
    assert payload["output"]["format"] == "svg"
    json.dumps(payload)


def test_render_command_svg_index_map_uses_svg_suffixes(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "toporama.render.resolve_snrc",
        lambda snrc: {
            "input": snrc,
            "identif": "031O06",
            "name": "LAC DUPLESSIS",
            "layerId": 3,
            "layerName": "NTS_SNRC_50K",
            "extent": {
                "xmin": 1455091.6493000016,
                "ymin": 30843.8973999992,
                "xmax": 1499833.2215000016,
                "ymax": 69097.9664999992,
                "spatialReference": {"wkid": 3978},
            },
            "geometry": None,
        },
    )

    payload = render_command(
        snrc="031O/06",
        output_format="svg",
        output=str(tmp_path / "sheet.svg"),
        width=2400,
        height=3150,
        dpi=300,
        line_geojson=None,
        index_map=True,
        dry_run=True,
    )

    assert payload["output"]["path"].endswith("sheet.svg")
    assert payload["indexMap"]["outputPath"].endswith("sheet-index.svg")


def test_render_command_svg_requests_upstream_svg(monkeypatch, tmp_path):
    captured = {"format": None}
    monkeypatch.setattr(
        "toporama.render.resolve_snrc",
        lambda snrc: {
            "input": snrc,
            "identif": "031O06",
            "name": "LAC DUPLESSIS",
            "layerId": 3,
            "layerName": "NTS_SNRC_50K",
            "extent": {
                "xmin": 1455091.6493000016,
                "ymin": 30843.8973999992,
                "xmax": 1499833.2215000016,
                "ymax": 69097.9664999992,
                "spatialReference": {"wkid": 3978},
            },
            "geometry": None,
        },
    )
    monkeypatch.setattr(
        "toporama.render.submit_export_job",
        lambda web_map_json, *, output_format: captured.update(format=output_format) or "job-123",
    )
    monkeypatch.setattr(
        "toporama.render.wait_for_job",
        lambda job_id: {"jobStatus": "esriJobSucceeded"},
    )
    monkeypatch.setattr(
        "toporama.render.get_output_file_url",
        lambda job_id: "https://example.com/rendered-map.svg",
    )
    monkeypatch.setattr(
        "toporama.render.download_file",
        lambda url, output_path: output_path.write_text(
            (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2100 2700">'
                '<rect width="2100" height="2700"/></svg>'
            ),
            encoding="utf-8",
        ),
    )

    payload = render_command(
        snrc="031O/06",
        output_format="svg",
        output=str(tmp_path / "out.svg"),
        width=2400,
        height=3150,
        dpi=300,
        line_geojson=None,
        index_map=False,
        dry_run=False,
    )

    assert captured["format"] == "svg"
    assert payload["outputPath"].endswith("out.svg")


def test_render_command_svg_fails_on_malformed_upstream_svg(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "toporama.render.resolve_snrc",
        lambda snrc: {
            "input": snrc,
            "identif": "031O06",
            "name": "LAC DUPLESSIS",
            "layerId": 3,
            "layerName": "NTS_SNRC_50K",
            "extent": {
                "xmin": 1455091.6493000016,
                "ymin": 30843.8973999992,
                "xmax": 1499833.2215000016,
                "ymax": 69097.9664999992,
                "spatialReference": {"wkid": 3978},
            },
            "geometry": None,
        },
    )
    monkeypatch.setattr(
        "toporama.render.submit_export_job",
        lambda web_map_json, *, output_format: "job-123",
    )
    monkeypatch.setattr(
        "toporama.render.wait_for_job",
        lambda job_id: {"jobStatus": "esriJobSucceeded"},
    )
    monkeypatch.setattr(
        "toporama.render.get_output_file_url",
        lambda job_id: "https://example.com/rendered-map.svg",
    )
    monkeypatch.setattr(
        "toporama.render.download_file",
        lambda url, output_path: output_path.write_text("<html></html>", encoding="utf-8"),
    )

    with pytest.raises(ToporamaError):
        render_command(
            snrc="031O/06",
            output_format="svg",
            output=str(tmp_path / "out.svg"),
            width=2400,
            height=3150,
            dpi=300,
            line_geojson=None,
            index_map=False,
            dry_run=False,
        )
