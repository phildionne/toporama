from __future__ import annotations

import pytest

from toporama.client import (
    get_output_file_url,
    probe_services_summary,
    submit_export_job,
    wait_for_job,
)
from toporama.errors import ToporamaError


def test_submit_export_job_uses_job_id(monkeypatch):
    monkeypatch.setattr("toporama.client.fetch_json", lambda *args, **kwargs: {"jobId": "abc123"})

    assert submit_export_job({"mapOptions": {}}, output_format="jpg") == "abc123"
    assert submit_export_job({"mapOptions": {}}, output_format="svg") == "abc123"


def test_wait_for_job_polls_until_success(monkeypatch):
    responses = iter(
        [
            {"jobStatus": "esriJobExecuting"},
            {"jobStatus": "esriJobSucceeded"},
        ]
    )
    monkeypatch.setattr("toporama.client.fetch_json", lambda *args, **kwargs: next(responses))

    assert wait_for_job("abc123", poll_interval=0, timeout=1)["jobStatus"] == "esriJobSucceeded"


def test_wait_for_job_raises_for_failure(monkeypatch):
    monkeypatch.setattr(
        "toporama.client.fetch_json",
        lambda *args, **kwargs: {"jobStatus": "esriJobFailed"},
    )

    with pytest.raises(ToporamaError):
        wait_for_job("abc123", poll_interval=0, timeout=1)


def test_get_output_file_url_reads_result(monkeypatch):
    monkeypatch.setattr(
        "toporama.client.fetch_json",
        lambda *args, **kwargs: {"value": {"url": "https://example.com/out.jpg"}},
    )

    assert get_output_file_url("abc123") == "https://example.com/out.jpg"


def test_probe_services_summary_shapes_data(monkeypatch):
    def fake_fetch(url, *args, **kwargs):
        if "config-toporama" in url:
            return {"gcviz": {"mapframe": {"map": {"sr": {"wkid": 3978}}}}}
        if "Export%20Web%20Map" in url:
            return {
                "parameters": [
                    {"name": "Format", "choiceList": ["JPG", "PDF", "SVG"]},
                    {"name": "Layout_Template", "choiceList": ["MAP_ONLY"]},
                ]
            }
        return {
            "layers": [
                {"id": 2, "name": "NTS_SNRC_250K", "geometryType": "esriGeometryPolygon"},
                {"id": 3, "name": "NTS_SNRC_50K", "geometryType": "esriGeometryPolygon"},
            ]
        }

    monkeypatch.setattr("toporama.client.fetch_json", fake_fetch)

    summary = probe_services_summary()

    assert summary["mapSpatialReference"]["wkid"] == 3978
    assert "JPG" in summary["printFormats"]
    assert "SVG" in summary["printFormats"]
    assert len(summary["snrcLayers"]) == 2
