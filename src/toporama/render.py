from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from toporama.client import (
    SPATIAL_REFERENCE,
    TOPORAMA_BASEMAP_ID,
    TOPORAMA_BASEMAP_OPACITY,
    TOPORAMA_BASEMAP_TITLE,
    TOPORAMA_BASEMAP_URL,
    TOPORAMA_THEME_LAYERS,
    TOPORAMA_WMS_URL,
    download_file,
    get_output_file_url,
    submit_export_job,
    wait_for_job,
)
from toporama.errors import ToporamaError
from toporama.models import LineOverlay
from toporama.overlays import build_aoi_overlay, build_line_overlay
from toporama.page import (
    build_copyright_layout,
    build_index_north_indicator_layout,
    build_index_title_block_layout,
    build_north_indicator_layout,
    build_scale_bar_layout,
    build_utm_ruler_layout,
    compose_index_page,
    compose_index_svg_page,
    compose_page,
    compose_svg_page,
    derive_index_output_path,
    load_page_font,
)
from toporama.snrc import (
    build_print_profile,
    build_utm_rulers,
    compute_render_extent,
    derive_index_context_snrc,
    resolve_snrc,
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


def render_map_artifact(
    web_map_json: dict[str, object],
    output_path: Path,
    *,
    profile,
    remote_output_format: str,
    remote_file_extension: str,
    compose_fn,
    compose_kwargs: dict[str, object],
) -> tuple[str, str]:
    job_id = submit_export_job(web_map_json, output_format=remote_output_format)
    wait_for_job(job_id)
    output_url = get_output_file_url(job_id)
    with tempfile.TemporaryDirectory(prefix="toporama-print-") as tmp_dir:
        rendered_map_path = Path(tmp_dir) / f"rendered-map.{remote_file_extension}"
        download_file(output_url, rendered_map_path)
        compose_fn(
            rendered_map_path,
            output_path,
            profile=profile,
            **compose_kwargs,
        )
    return job_id, output_url


def validate_output_path(output_path: Path, output_format: str) -> None:
    suffix = output_path.suffix.lower()
    if output_format == "jpg" and suffix not in {".jpg", ".jpeg"}:
        raise ToporamaError("JPG output requires a .jpg or .jpeg output path.")
    if output_format == "pdf" and suffix != ".pdf":
        raise ToporamaError("PDF output requires a .pdf output path.")
    if output_format == "svg" and suffix != ".svg":
        raise ToporamaError("SVG output requires a .svg output path.")


def render_command(
    *,
    snrc: str,
    output_format: str,
    output: str,
    width: int,
    height: int,
    dpi: int,
    line_geojson: str | None,
    index_map: bool,
    dry_run: bool,
) -> dict[str, Any]:
    output_path = Path(output).resolve()
    validate_output_path(output_path, output_format)
    resolved = resolve_snrc(snrc)
    profile = build_print_profile(width=width, height=height, dpi=dpi, layer_id=resolved["layerId"])
    render_extent = compute_render_extent(resolved, profile)
    index_output_path = derive_index_output_path(output_path)
    font = load_page_font(profile.dpi)
    small_font = load_page_font(profile.dpi, scale_factor=0.65, min_size=9)

    line_overlay = None
    if line_geojson:
        line_overlay = build_line_overlay(Path(line_geojson).resolve(), render_extent)

    utm_rulers = build_utm_rulers(render_extent, profile)
    utm_layout = build_utm_ruler_layout(utm_rulers, profile=profile, font=font)
    scale_bar_layout = build_scale_bar_layout(profile=profile, font=font)
    north_indicator_layout = build_north_indicator_layout(profile=profile, font=font)
    copyright_layout = build_copyright_layout(profile=profile, font=small_font)
    web_map_json = build_web_map_json(
        render_extent,
        width=profile.map_frame_width_px,
        height=profile.map_frame_height_px,
        dpi=dpi,
        line_overlay=line_overlay,
    )

    index_context_resolved = None
    index_context_extent = None
    index_title_block_layout = None
    index_north_indicator_layout = None
    index_web_map_json = None
    index_aoi_overlay = None
    if index_map:
        index_context_resolved = derive_index_context_snrc(resolved)
        index_context_extent = index_context_resolved["extent"]
        index_aoi_overlay = build_aoi_overlay(render_extent)
        title_font = load_page_font(profile.dpi, scale_factor=1.2, min_size=16)
        index_title_block_layout = build_index_title_block_layout(
            profile=profile,
            title_text=resolved["name"] or resolved["identif"],
            title_font=title_font,
            subtitle_font=font,
        )
        index_north_indicator_layout = build_index_north_indicator_layout(
            profile=profile,
            font=font,
            title_block_layout=index_title_block_layout,
        )
        index_web_map_json = build_web_map_json(
            index_context_extent,
            width=profile.map_frame_width_px,
            height=profile.map_frame_height_px,
            dpi=dpi,
            overlay_layers=index_aoi_overlay.feature_collection_layers,
        )

    if dry_run:
        payload: dict[str, Any] = {
            "output": {
                "format": output_format,
                "path": str(output_path),
            },
            "resolved": resolved,
            "printProfile": profile.as_dict(),
            "renderExtent": render_extent,
            "utmRulers": utm_layout,
            "scaleBar": scale_bar_layout,
            "northIndicator": north_indicator_layout,
            "copyrightNotice": copyright_layout,
            "webMap": web_map_json,
        }
        if line_overlay is not None:
            payload["lineOverlay"] = line_overlay.as_dict()
        if index_map:
            payload["indexMap"] = {
                "outputPath": str(index_output_path),
                "outputFormat": output_format,
                "resolved": index_context_resolved,
                "contextExtent": index_context_extent,
                "aoiExtent": render_extent,
                "titleBlock": index_title_block_layout,
                "northIndicator": index_north_indicator_layout,
                "copyrightNotice": copyright_layout,
                "aoiOverlay": index_aoi_overlay.as_dict(),
                "webMap": index_web_map_json,
            }
        return payload

    if output_format == "svg":
        job_id, output_url = render_map_artifact(
            web_map_json,
            output_path,
            profile=profile,
            remote_output_format="svg",
            remote_file_extension="svg",
            compose_fn=compose_svg_page,
            compose_kwargs={
                "utm_layout": utm_layout,
                "scale_bar_layout": scale_bar_layout,
                "north_indicator_layout": north_indicator_layout,
                "copyright_layout": copyright_layout,
            },
        )
    else:
        job_id, output_url = render_map_artifact(
            web_map_json,
            output_path,
            profile=profile,
            remote_output_format="jpg",
            remote_file_extension="jpg",
            compose_fn=compose_page,
            compose_kwargs={
                "utm_layout": utm_layout,
                "scale_bar_layout": scale_bar_layout,
                "north_indicator_layout": north_indicator_layout,
                "copyright_layout": copyright_layout,
            },
        )

    result_payload: dict[str, Any] = {
        "snrc": resolved["identif"],
        "name": resolved["name"],
        "scaleDenominator": profile.scale_denominator,
        "jobId": job_id,
        "outputUrl": output_url,
        "outputPath": str(output_path),
    }

    if index_map:
        if output_format == "svg":
            index_job_id, index_output_url = render_map_artifact(
                index_web_map_json,
                index_output_path,
                profile=profile,
                remote_output_format="svg",
                remote_file_extension="svg",
                compose_fn=compose_index_svg_page,
                compose_kwargs={
                    "title_block_layout": index_title_block_layout,
                    "north_indicator_layout": index_north_indicator_layout,
                    "copyright_layout": copyright_layout,
                },
            )
        else:
            index_job_id, index_output_url = render_map_artifact(
                index_web_map_json,
                index_output_path,
                profile=profile,
                remote_output_format="jpg",
                remote_file_extension="jpg",
                compose_fn=compose_index_page,
                compose_kwargs={
                    "title_block_layout": index_title_block_layout,
                    "north_indicator_layout": index_north_indicator_layout,
                    "copyright_layout": copyright_layout,
                },
            )
        result_payload["indexMap"] = {
            "snrc": index_context_resolved["identif"],
            "name": index_context_resolved["name"],
            "jobId": index_job_id,
            "outputUrl": index_output_url,
            "outputPath": str(index_output_path),
            "aoiExtent": render_extent,
        }

    return result_payload


def format_json_payload(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2)
