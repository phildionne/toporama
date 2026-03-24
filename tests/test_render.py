from __future__ import annotations

import json

from toporama.render import build_web_map_json, render_command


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
    assert payload["printProfile"]["scaleDenominator"] == 50000
    json.dumps(payload)
