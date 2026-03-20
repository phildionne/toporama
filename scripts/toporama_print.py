#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from toporama_common import (
    ToporamaError,
    build_print_profile,
    build_utm_rulers,
    build_web_map_json,
    compute_render_extent,
    download_file,
    get_output_file_url,
    resolve_snrc,
    submit_export_job,
    wait_for_job,
)


def load_page_font(dpi: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    font_size = max(12, int(round(dpi / 18)))
    font_candidates = [
        "DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Supplemental/Tahoma.ttf",
        "/System/Library/Fonts/SFNS.ttf",
    ]
    for candidate in font_candidates:
        try:
            return ImageFont.truetype(candidate, font_size)
        except OSError:
            continue
    return ImageFont.load_default()


def build_utm_ruler_layout(utm_rulers, *, profile, font) -> dict[str, object]:
    scratch = Image.new("RGB", (1, 1), "white")
    draw = ImageDraw.Draw(scratch)
    map_left = profile.left_margin_px
    map_top = profile.top_margin_px
    map_right = profile.left_margin_px + profile.map_frame_width_px
    map_bottom = profile.top_margin_px + profile.map_frame_height_px
    baseline_offset = max(12, int(round(profile.dpi * 0.08)))
    bottom_baseline_y = map_bottom + baseline_offset
    left_baseline_x = map_left - baseline_offset
    tick_inset = 3
    label_padding = max(6, int(round(profile.dpi * 0.02)))
    overlap_padding = max(8, int(round(profile.dpi * 0.025)))

    bottom_ticks: list[dict[str, object]] = []
    last_right = float("-inf")
    for tick in sorted(utm_rulers.bottom_ticks, key=lambda item: item.position_px):
        label = tick.label
        text_bbox = draw.textbbox((0, 0), label, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        text_x = tick.position_px - text_width / 2
        text_y = bottom_baseline_y + label_padding
        drawn_label = label
        if text_x < 0 or text_x + text_width > profile.width_px or text_x < last_right + overlap_padding:
            drawn_label = None
        else:
            last_right = text_x + text_width
        bottom_ticks.append(
            {
                "valueMeters": tick.value_m,
                "valueKilometers": tick.value_km,
                "positionPx": tick.position_px,
                "label": tick.label,
                "drawnLabel": drawn_label,
                "tickStart": [tick.position_px, map_bottom + tick_inset],
                "tickEnd": [tick.position_px, bottom_baseline_y],
                "textPosition": [text_x, text_y],
                "textSize": [text_width, text_height],
            }
        )

    left_ticks: list[dict[str, object]] = []
    last_bottom = float("-inf")
    for tick in sorted(utm_rulers.left_ticks, key=lambda item: item.position_px):
        label = tick.label
        text_bbox = draw.textbbox((0, 0), label, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        intended_text_x = left_baseline_x - label_padding - text_width
        text_x = max(2, intended_text_x)
        text_y = tick.position_px - text_height / 2
        drawn_label = label
        if (
            text_y < 0
            or text_y + text_height > profile.height_px
            or text_y < last_bottom + overlap_padding
            or text_x + text_width > left_baseline_x - label_padding
        ):
            drawn_label = None
        else:
            last_bottom = text_y + text_height
        left_ticks.append(
            {
                "valueMeters": tick.value_m,
                "valueKilometers": tick.value_km,
                "positionPx": tick.position_px,
                "label": tick.label,
                "drawnLabel": drawn_label,
                "tickStart": [map_left - tick_inset, tick.position_px],
                "tickEnd": [left_baseline_x, tick.position_px],
                "textPosition": [text_x, text_y],
                "textSize": [text_width, text_height],
            }
        )

    return {
        "crs": utm_rulers.as_dict()["crs"],
        "tickIntervalMeters": utm_rulers.tick_interval_m,
        "fontSizePx": getattr(font, "size", None),
        "bottom": {
            "baseline": [[map_left, bottom_baseline_y], [map_right, bottom_baseline_y]],
            "ticks": bottom_ticks,
        },
        "left": {
            "baseline": [[left_baseline_x, map_top], [left_baseline_x, map_bottom]],
            "ticks": left_ticks,
        },
    }


def draw_utm_rulers(page: Image.Image, utm_layout: dict[str, object], *, font) -> None:
    draw = ImageDraw.Draw(page)
    line_width = max(1, int(round(page.width / 2400)))
    bottom = utm_layout["bottom"]
    left = utm_layout["left"]
    draw.line([tuple(bottom["baseline"][0]), tuple(bottom["baseline"][1])], fill="black", width=line_width)
    draw.line([tuple(left["baseline"][0]), tuple(left["baseline"][1])], fill="black", width=line_width)

    for tick in bottom["ticks"]:
        draw.line([tuple(tick["tickStart"]), tuple(tick["tickEnd"])], fill="black", width=line_width)
        if tick["drawnLabel"]:
            draw.text(tuple(tick["textPosition"]), tick["drawnLabel"], fill="black", font=font)

    for tick in left["ticks"]:
        draw.line([tuple(tick["tickStart"]), tuple(tick["tickEnd"])], fill="black", width=line_width)
        if tick["drawnLabel"]:
            draw.text(tuple(tick["textPosition"]), tick["drawnLabel"], fill="black", font=font)


def compose_page(rendered_map_path: Path, output_path: Path, *, profile, utm_layout) -> None:
    map_image = Image.open(rendered_map_path).convert("RGB")
    expected_size = (profile.map_frame_width_px, profile.map_frame_height_px)
    if map_image.size != expected_size:
        raise ToporamaError(
            f"Rendered map size {map_image.size} does not match expected map frame {expected_size}."
        )

    page = Image.new("RGB", (profile.width_px, profile.height_px), "white")
    page.paste(map_image, (profile.left_margin_px, profile.top_margin_px))
    font = load_page_font(profile.dpi)
    draw_utm_rulers(page, utm_layout, font=font)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    suffix = output_path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        page.save(output_path, format="JPEG", quality=95, dpi=(profile.dpi, profile.dpi))
        return
    if suffix == ".pdf":
        page.save(output_path, format="PDF", resolution=profile.dpi)
        return
    raise ToporamaError(f"Unsupported output file extension {output_path.suffix}.")


def validate_output_path(output_path: Path, output_format: str) -> None:
    suffix = output_path.suffix.lower()
    if output_format == "jpg" and suffix not in {".jpg", ".jpeg"}:
        raise ToporamaError("JPG output requires a .jpg or .jpeg output path.")
    if output_format == "pdf" and suffix != ".pdf":
        raise ToporamaError("PDF output requires a .pdf output path.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a Toporama map artifact from an SNRC id using the official GPServer.",
    )
    parser.add_argument("--snrc", required=True, help="SNRC id such as 031O/06 or 031O06.")
    parser.add_argument(
        "--format",
        required=True,
        choices=["jpg", "pdf"],
        help="Output format. JPG yields a composited raster page, PDF yields a single-page composited PDF.",
    )
    parser.add_argument("--output", required=True, help="Destination file path.")
    parser.add_argument("--width", type=int, default=2400, help="Map width in pixels.")
    parser.add_argument("--height", type=int, default=3150, help="Map height in pixels.")
    parser.add_argument("--dpi", type=int, default=300, help="Render DPI.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the Web_Map_as_JSON payload instead of submitting the render job.",
    )
    args = parser.parse_args()

    try:
        output_path = Path(args.output).resolve()
        validate_output_path(output_path, args.format)
        resolved = resolve_snrc(args.snrc)
        profile = build_print_profile(
            width=args.width,
            height=args.height,
            dpi=args.dpi,
            layer_id=resolved["layerId"],
        )
        render_extent = compute_render_extent(resolved, profile)
        utm_rulers = build_utm_rulers(render_extent, profile)
        utm_layout = build_utm_ruler_layout(utm_rulers, profile=profile, font=load_page_font(profile.dpi))
        web_map_json = build_web_map_json(
            render_extent,
            width=profile.map_frame_width_px,
            height=profile.map_frame_height_px,
            dpi=args.dpi,
        )

        if args.dry_run:
            print(
                json.dumps(
                    {
                        "resolved": resolved,
                        "printProfile": profile.as_dict(),
                        "renderExtent": render_extent,
                        "utmRulers": utm_layout,
                        "webMap": web_map_json,
                    },
                    indent=2,
                )
            )
            return 0

        job_id = submit_export_job(web_map_json, output_format="jpg")
        wait_for_job(job_id)
        output_url = get_output_file_url(job_id)
        with tempfile.TemporaryDirectory(prefix="toporama-print-") as tmp_dir:
            rendered_map_path = Path(tmp_dir) / "rendered-map.jpg"
            download_file(output_url, rendered_map_path)
            compose_page(rendered_map_path, output_path, profile=profile, utm_layout=utm_layout)
    except ToporamaError as exc:
        parser.error(str(exc))

    print(
        json.dumps(
            {
                "snrc": resolved["identif"],
                "name": resolved["name"],
                "scaleDenominator": profile.scale_denominator,
                "jobId": job_id,
                "outputUrl": output_url,
                "outputPath": str(output_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
