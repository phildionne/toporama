from __future__ import annotations

from toporama.cli import main


def test_cli_resolve_json_smoke(monkeypatch, capsys):
    monkeypatch.setattr(
        "toporama.cli.resolve_snrc",
        lambda snrc: {
            "input": snrc,
            "identif": "031O06",
            "name": "LAC DUPLESSIS",
            "layerId": 3,
            "layerName": "NTS_SNRC_50K",
            "extent": {
                "xmin": 1,
                "ymin": 2,
                "xmax": 3,
                "ymax": 4,
                "spatialReference": {"wkid": 3978},
            },
            "geometry": None,
        },
    )

    assert main(["resolve", "--snrc", "031O/06", "--json"]) == 0
    assert '"identif": "031O06"' in capsys.readouterr().out


def test_cli_probe_json_smoke(monkeypatch, capsys):
    monkeypatch.setattr(
        "toporama.cli.probe_services_summary",
        lambda: {
            "configUrl": "config",
            "printServiceUrl": "print",
            "snrcServiceUrl": "snrc",
            "toporamaWmsUrl": "wms",
            "toporamaThemeLayers": ["a", "b"],
            "basemapUrl": "base",
            "mapSpatialReference": {"wkid": 3978},
            "printFormats": ["JPG"],
            "printLayouts": ["MAP_ONLY"],
            "snrcLayers": [
                {
                    "id": 3,
                    "name": "NTS_SNRC_50K",
                    "geometryType": "esriGeometryPolygon",
                }
            ],
        },
    )

    assert main(["probe", "--json"]) == 0
    assert '"toporamaThemeLayers"' in capsys.readouterr().out


def test_cli_render_dry_run_smoke(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(
        "toporama.cli.render_command",
        lambda **kwargs: {"ok": True, "output": kwargs["output"]},
    )

    assert (
        main(
            [
                "render",
                "--snrc",
                "031O/06",
                "--format",
                "jpg",
                "--output",
                str(tmp_path / "out.jpg"),
                "--dry-run",
            ]
        )
        == 0
    )
    assert '"ok": true' in capsys.readouterr().out
