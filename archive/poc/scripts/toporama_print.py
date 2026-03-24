#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from toporama_common import (
    ToporamaError,
    build_aoi_overlay,
    build_line_overlay,
    build_print_profile,
    build_utm_rulers,
    build_web_map_json,
    compute_render_extent,
    derive_index_context_snrc,
    download_file,
    get_output_file_url,
    resolve_snrc,
    submit_export_job,
    wait_for_job,
)

SCALE_BAR_CONFIG = {
    50000: {
        "span_m": 2000,
        "subdivision_m": 500,
        "labeled_values_m": (0, 500, 1000, 1500, 2000),
        "unit_label": "km",
    },
    250000: {
        "span_m": 10000,
        "subdivision_m": 1000,
        "labeled_values_m": (0, 5000, 10000),
        "unit_label": "km",
    },
}
CROWN_COPYRIGHT_TEXT = "© Ressources naturelles Canada / Natural Resources Canada"


def load_page_font(
    dpi: int,
    *,
    scale_factor: float = 1.0,
    min_size: int = 12,
) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    font_size = max(min_size, int(round((dpi / 18) * scale_factor)))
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


def derive_index_output_path(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.stem}-index{output_path.suffix}")


def scale_bar_config_for_scale(scale_denominator: int) -> dict[str, object]:
    try:
        return SCALE_BAR_CONFIG[scale_denominator]
    except KeyError as exc:
        raise ToporamaError(f"No default scale bar configured for scale 1:{scale_denominator}.") from exc


def format_scale_label(distance_m: int, *, unit_label: str) -> str:
    if distance_m == 0:
        return "0"
    distance_km = distance_m / 1000
    if distance_km.is_integer():
        text = str(int(distance_km))
    else:
        text = f"{distance_km:.1f}".rstrip("0").rstrip(".")
    return f"{text} {unit_label}" if unit_label else text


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


def build_scale_bar_layout(*, profile, font, utm_layout) -> dict[str, object]:
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1), "white"))
    config = scale_bar_config_for_scale(profile.scale_denominator)
    pixels_per_meter = profile.map_frame_width_px / profile.ground_width_m
    preferred_bar_width = pixels_per_meter * config["span_m"]
    label_padding = max(6, int(round(profile.dpi * 0.02)))
    edge_padding = max(18, int(round(profile.dpi * 0.06)))
    baseline_y = profile.height_px - max(36, int(round(profile.dpi * 0.12)))
    tick_height = max(18, int(round(profile.dpi * 0.07)))
    scale_text = f"1:{profile.scale_denominator:,}"
    scale_bbox = draw.textbbox((0, 0), scale_text, font=font)
    scale_text_width = scale_bbox[2] - scale_bbox[0]
    scale_text_height = scale_bbox[3] - scale_bbox[1]

    label_widths: dict[int, int] = {}
    label_heights: dict[int, int] = {}
    label_texts: dict[int, str] = {}
    for value_m in config["labeled_values_m"]:
        if value_m == max(config["labeled_values_m"]):
            label = format_scale_label(value_m, unit_label=config["unit_label"])
        else:
            label = format_scale_label(value_m, unit_label="")
        bbox = draw.textbbox((0, 0), label, font=font)
        label_widths[value_m] = bbox[2] - bbox[0]
        label_heights[value_m] = bbox[3] - bbox[1]
        label_texts[value_m] = label

    left_limit = profile.left_margin_px + int(round(profile.map_frame_width_px * 0.55))
    right_limit = profile.width_px - edge_padding
    available_width = max(160, right_limit - left_limit - edge_padding)
    bar_width = min(preferred_bar_width, available_width - scale_text_width - label_padding * 2)
    if bar_width <= 0:
        bar_width = min(preferred_bar_width, max(120, available_width * 0.6))

    bar_start_x = right_limit - bar_width
    bar_end_x = right_limit
    text_x = bar_start_x - label_padding - scale_text_width
    if text_x < left_limit:
        bar_start_x = left_limit + scale_text_width + label_padding * 2
        bar_end_x = bar_start_x + bar_width
        if bar_end_x > right_limit:
            bar_end_x = right_limit
            bar_start_x = max(left_limit + scale_text_width + label_padding * 2, bar_end_x - bar_width)
            bar_width = bar_end_x - bar_start_x
        text_x = max(left_limit, bar_start_x - label_padding - scale_text_width)

    scale_text_y = baseline_y - tick_height - label_padding - scale_text_height
    label_y = baseline_y + label_padding
    subdivision_count = int(config["span_m"] // config["subdivision_m"])
    pixels_per_subdivision = bar_width / subdivision_count if subdivision_count else 0

    labeled_values = list(config["labeled_values_m"])
    drawn_labels: set[int] = set(labeled_values)
    endpoint_values = {0, max(labeled_values)}
    while True:
        previous_right = float("-inf")
        overlap_found = None
        for value_m in labeled_values:
            if value_m not in drawn_labels:
                continue
            label = label_texts[value_m]
            label_width = label_widths[value_m]
            text_x_for_tick = bar_start_x + (value_m / config["span_m"]) * bar_width - label_width / 2
            if value_m not in endpoint_values and (
                text_x_for_tick < bar_start_x - 2 or text_x_for_tick + label_width > bar_end_x + 2
            ):
                overlap_found = value_m
                break
            if text_x_for_tick < previous_right + label_padding:
                overlap_found = value_m
                break
            previous_right = text_x_for_tick + label_width
        if overlap_found is None:
            break
        removable = [value for value in labeled_values if value not in {0, max(labeled_values)} and value in drawn_labels]
        if not removable:
            break
        candidate = min(removable, key=lambda value: abs(value - config["span_m"] / 2))
        drawn_labels.remove(candidate)

    ticks = []
    for step in range(subdivision_count + 1):
        value_m = step * config["subdivision_m"]
        x = bar_start_x + step * pixels_per_subdivision
        label = label_texts.get(value_m)
        drawn_label = label if value_m in drawn_labels else None
        label_width = label_widths.get(value_m, 0)
        ticks.append(
            {
                "valueMeters": value_m,
                "positionPx": x,
                "tickStart": [x, baseline_y - tick_height],
                "tickEnd": [x, baseline_y],
                "label": label,
                "drawnLabel": drawn_label,
                "textPosition": [x - label_width / 2, label_y],
            }
        )

    return {
        "scaleText": scale_text,
        "scaleTextPosition": [text_x, scale_text_y],
        "baseline": [[bar_start_x, baseline_y], [bar_end_x, baseline_y]],
        "boundingBox": {
            "left": min(text_x, bar_start_x),
            "top": min(scale_text_y, baseline_y - tick_height),
            "right": bar_end_x,
            "bottom": label_y + max(label_heights.values(), default=0),
        },
        "pixelsPerMeter": pixels_per_meter,
        "config": {
            "spanMeters": config["span_m"],
            "subdivisionMeters": config["subdivision_m"],
            "unitLabel": config["unit_label"],
            "preferredBarWidthPx": preferred_bar_width,
            "barWidthPx": bar_width,
        },
        "ticks": ticks,
    }


def build_north_indicator_layout(*, profile, font) -> dict[str, object]:
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1), "white"))
    edge_padding = max(12, int(round(profile.dpi * 0.04)))
    right_margin_left = profile.left_margin_px + profile.map_frame_width_px
    left_bound = right_margin_left + edge_padding
    right_bound = profile.width_px - edge_padding
    top_bound = edge_padding
    bottom_bound = profile.top_margin_px - edge_padding
    center_x = (left_bound + right_bound) / 2

    north_label = "N"
    north_bbox = draw.textbbox((0, 0), north_label, font=font)
    north_width = north_bbox[2] - north_bbox[0]
    north_height = north_bbox[3] - north_bbox[1]
    north_text_x = center_x - north_width / 2
    north_text_y = top_bound

    arrow_tip_y = north_text_y + north_height + max(6, int(round(profile.dpi * 0.02)))
    arrow_tail_y = bottom_bound
    shaft_top_y = arrow_tip_y + max(10, int(round(profile.dpi * 0.035)))
    head_half_width = max(8, int(round(profile.dpi * 0.03)))
    head_base_y = shaft_top_y

    return {
        "label": north_label,
        "textPosition": [north_text_x, north_text_y],
        "shaft": [[center_x, shaft_top_y], [center_x, arrow_tail_y]],
        "head": [
            [center_x, arrow_tip_y],
            [center_x - head_half_width, head_base_y],
            [center_x + head_half_width, head_base_y],
        ],
        "boundingBox": {
            "left": center_x - head_half_width,
            "top": north_text_y,
            "right": center_x + head_half_width,
            "bottom": arrow_tail_y,
        },
    }


def build_index_north_indicator_layout(*, profile, font, title_block_layout: dict[str, object]) -> dict[str, object]:
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1), "white"))
    edge_padding = max(12, int(round(profile.dpi * 0.04)))
    north_label = "N"
    north_bbox = draw.textbbox((0, 0), north_label, font=font)
    north_width = north_bbox[2] - north_bbox[0]
    north_height = north_bbox[3] - north_bbox[1]

    title_left = title_block_layout["boundingBox"]["left"]
    right_bound = max(profile.left_margin_px + 40, title_left - edge_padding)
    left_bound = max(edge_padding, right_bound - max(42, int(round(profile.dpi * 0.18))))
    center_x = (left_bound + right_bound) / 2
    top_bound = edge_padding
    bottom_bound = max(profile.top_margin_px - edge_padding, top_bound + north_height + 30)

    north_text_x = center_x - north_width / 2
    north_text_y = top_bound
    arrow_tip_y = north_text_y + north_height + max(4, int(round(profile.dpi * 0.015)))
    arrow_tail_y = bottom_bound
    shaft_top_y = arrow_tip_y + max(8, int(round(profile.dpi * 0.03)))
    head_half_width = max(7, int(round(profile.dpi * 0.025)))
    head_base_y = shaft_top_y

    return {
        "label": north_label,
        "textPosition": [north_text_x, north_text_y],
        "shaft": [[center_x, shaft_top_y], [center_x, arrow_tail_y]],
        "head": [
            [center_x, arrow_tip_y],
            [center_x - head_half_width, head_base_y],
            [center_x + head_half_width, head_base_y],
        ],
        "boundingBox": {
            "left": center_x - head_half_width,
            "top": north_text_y,
            "right": center_x + head_half_width,
            "bottom": arrow_tail_y,
        },
    }


def build_index_title_block_layout(*, profile, title_text: str, title_font, subtitle_font) -> dict[str, object]:
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1), "white"))
    lines = [title_text, "Index des cartes"]
    title_bbox = draw.textbbox((0, 0), lines[0], font=title_font)
    subtitle_bbox = draw.textbbox((0, 0), lines[1], font=subtitle_font)
    text_width = max(title_bbox[2] - title_bbox[0], subtitle_bbox[2] - subtitle_bbox[0])
    title_height = title_bbox[3] - title_bbox[1]
    subtitle_height = subtitle_bbox[3] - subtitle_bbox[1]
    edge_padding = max(18, int(round(profile.dpi * 0.06)))
    box_padding_x = max(18, int(round(profile.dpi * 0.06)))
    box_padding_y = max(10, int(round(profile.dpi * 0.035)))
    line_gap = max(6, int(round(profile.dpi * 0.02)))
    box_width = min(
        int(round(profile.width_px * 0.4)),
        text_width + box_padding_x * 2,
    )
    box_height = title_height + subtitle_height + line_gap + box_padding_y * 2
    left = profile.width_px - edge_padding - box_width
    top = edge_padding
    return {
        "lines": lines,
        "box": {
            "left": left,
            "top": top,
            "right": left + box_width,
            "bottom": top + box_height,
        },
        "titlePosition": [left + (box_width - (title_bbox[2] - title_bbox[0])) / 2, top + box_padding_y],
        "subtitlePosition": [
            left + (box_width - (subtitle_bbox[2] - subtitle_bbox[0])) / 2,
            top + box_padding_y + title_height + line_gap,
        ],
        "boundingBox": {
            "left": left,
            "top": top,
            "right": left + box_width,
            "bottom": top + box_height,
        },
    }


def build_copyright_layout(*, profile, font) -> dict[str, object]:
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1), "white"))
    text_bbox = draw.textbbox((0, 0), CROWN_COPYRIGHT_TEXT, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    text_height = text_bbox[3] - text_bbox[1]
    bottom_padding = max(4, int(round(profile.dpi * 0.015)))
    text_x = (profile.width_px - text_width) / 2
    text_y = profile.height_px - text_height - bottom_padding
    return {
        "text": CROWN_COPYRIGHT_TEXT,
        "textPosition": [text_x, text_y],
        "boundingBox": {
            "left": text_x,
            "top": text_y,
            "right": text_x + text_width,
            "bottom": text_y + text_height,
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


def draw_north_indicator(page: Image.Image, north_indicator_layout: dict[str, object], *, font) -> None:
    draw = ImageDraw.Draw(page)
    line_width = max(1, int(round(page.width / 2400)))
    draw.text(
        tuple(north_indicator_layout["textPosition"]),
        north_indicator_layout["label"],
        fill="black",
        font=font,
    )
    draw.line(
        [tuple(north_indicator_layout["shaft"][0]), tuple(north_indicator_layout["shaft"][1])],
        fill="black",
        width=line_width,
    )
    draw.polygon([tuple(point) for point in north_indicator_layout["head"]], fill="black")


def draw_title_block(
    page: Image.Image,
    title_block_layout: dict[str, object],
    *,
    title_font,
    subtitle_font,
) -> None:
    draw = ImageDraw.Draw(page)
    box = title_block_layout["box"]
    draw.rectangle(
        [box["left"], box["top"], box["right"], box["bottom"]],
        fill="white",
        outline="black",
        width=max(1, int(round(page.width / 1200))),
    )
    draw.text(tuple(title_block_layout["titlePosition"]), title_block_layout["lines"][0], fill="black", font=title_font)
    draw.text(
        tuple(title_block_layout["subtitlePosition"]),
        title_block_layout["lines"][1],
        fill="black",
        font=subtitle_font,
    )


def draw_scale_bar(page: Image.Image, scale_bar_layout: dict[str, object], *, font) -> None:
    draw = ImageDraw.Draw(page)
    line_width = max(1, int(round(page.width / 2400)))
    draw.line(
        [tuple(scale_bar_layout["baseline"][0]), tuple(scale_bar_layout["baseline"][1])],
        fill="black",
        width=line_width,
    )
    draw.text(
        tuple(scale_bar_layout["scaleTextPosition"]),
        scale_bar_layout["scaleText"],
        fill="black",
        font=font,
    )
    for tick in scale_bar_layout["ticks"]:
        draw.line([tuple(tick["tickStart"]), tuple(tick["tickEnd"])], fill="black", width=line_width)
        if tick["drawnLabel"]:
            draw.text(tuple(tick["textPosition"]), tick["drawnLabel"], fill="black", font=font)


def draw_copyright_notice(page: Image.Image, copyright_layout: dict[str, object], *, font) -> None:
    draw = ImageDraw.Draw(page)
    draw.text(
        tuple(copyright_layout["textPosition"]),
        copyright_layout["text"],
        fill="black",
        font=font,
    )


def compose_page(
    rendered_map_path: Path,
    output_path: Path,
    *,
    profile,
    utm_layout,
    scale_bar_layout,
    north_indicator_layout,
    copyright_layout,
) -> None:
    map_image = Image.open(rendered_map_path).convert("RGB")
    expected_size = (profile.map_frame_width_px, profile.map_frame_height_px)
    if map_image.size != expected_size:
        raise ToporamaError(
            f"Rendered map size {map_image.size} does not match expected map frame {expected_size}."
        )

    page = Image.new("RGB", (profile.width_px, profile.height_px), "white")
    page.paste(map_image, (profile.left_margin_px, profile.top_margin_px))
    font = load_page_font(profile.dpi)
    small_font = load_page_font(profile.dpi, scale_factor=0.65, min_size=9)
    draw_north_indicator(page, north_indicator_layout, font=font)
    draw_utm_rulers(page, utm_layout, font=font)
    draw_scale_bar(page, scale_bar_layout, font=font)
    draw_copyright_notice(page, copyright_layout, font=small_font)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    suffix = output_path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        page.save(output_path, format="JPEG", quality=95, dpi=(profile.dpi, profile.dpi))
        return
    if suffix == ".pdf":
        page.save(output_path, format="PDF", resolution=profile.dpi)
        return
    raise ToporamaError(f"Unsupported output file extension {output_path.suffix}.")


def compose_index_page(
    rendered_map_path: Path,
    output_path: Path,
    *,
    profile,
    title_block_layout,
    north_indicator_layout,
    copyright_layout,
) -> None:
    map_image = Image.open(rendered_map_path).convert("RGB")
    expected_size = (profile.map_frame_width_px, profile.map_frame_height_px)
    if map_image.size != expected_size:
        raise ToporamaError(
            f"Rendered map size {map_image.size} does not match expected map frame {expected_size}."
        )

    page = Image.new("RGB", (profile.width_px, profile.height_px), "white")
    page.paste(map_image, (profile.left_margin_px, profile.top_margin_px))
    font = load_page_font(profile.dpi)
    title_font = load_page_font(profile.dpi, scale_factor=1.2, min_size=16)
    small_font = load_page_font(profile.dpi, scale_factor=0.65, min_size=9)
    draw_title_block(page, title_block_layout, title_font=title_font, subtitle_font=font)
    draw_north_indicator(page, north_indicator_layout, font=font)
    draw_copyright_notice(page, copyright_layout, font=small_font)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    suffix = output_path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        page.save(output_path, format="JPEG", quality=95, dpi=(profile.dpi, profile.dpi))
        return
    if suffix == ".pdf":
        page.save(output_path, format="PDF", resolution=profile.dpi)
        return
    raise ToporamaError(f"Unsupported output file extension {output_path.suffix}.")


def render_map_artifact(
    web_map_json: dict[str, object],
    output_path: Path,
    *,
    profile,
    compose_fn,
    compose_kwargs: dict[str, object],
) -> tuple[str, str]:
    job_id = submit_export_job(web_map_json, output_format="jpg")
    wait_for_job(job_id)
    output_url = get_output_file_url(job_id)
    with tempfile.TemporaryDirectory(prefix="toporama-print-") as tmp_dir:
        rendered_map_path = Path(tmp_dir) / "rendered-map.jpg"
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
        "--line-geojson",
        help="Optional GeoJSON file path containing a LineString or MultiLineString in standard GeoJSON lon/lat (EPSG:4326).",
    )
    parser.add_argument(
        "--index-map",
        action="store_true",
        help="Generate a sibling 250K index-map artifact named *-index.<ext> alongside the main output.",
    )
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
        index_output_path = derive_index_output_path(output_path)
        font = load_page_font(profile.dpi)
        small_font = load_page_font(profile.dpi, scale_factor=0.65, min_size=9)
        line_overlay = None
        if args.line_geojson:
            line_overlay = build_line_overlay(Path(args.line_geojson).resolve(), render_extent)
        utm_rulers = build_utm_rulers(render_extent, profile)
        utm_layout = build_utm_ruler_layout(utm_rulers, profile=profile, font=font)
        scale_bar_layout = build_scale_bar_layout(profile=profile, font=font, utm_layout=utm_layout)
        north_indicator_layout = build_north_indicator_layout(profile=profile, font=font)
        copyright_layout = build_copyright_layout(profile=profile, font=small_font)
        web_map_json = build_web_map_json(
            render_extent,
            width=profile.map_frame_width_px,
            height=profile.map_frame_height_px,
            dpi=args.dpi,
            line_overlay=line_overlay,
        )
        index_context_resolved = None
        index_context_extent = None
        index_title_block_layout = None
        index_north_indicator_layout = None
        index_web_map_json = None
        index_aoi_overlay = None
        if args.index_map:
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
                dpi=args.dpi,
                overlay_layers=index_aoi_overlay.feature_collection_layers,
            )

        if args.dry_run:
            dry_run_payload = {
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
                dry_run_payload["lineOverlay"] = line_overlay.as_dict()
            if args.index_map:
                dry_run_payload["indexMap"] = {
                    "outputPath": str(index_output_path),
                    "resolved": index_context_resolved,
                    "contextExtent": index_context_extent,
                    "aoiExtent": render_extent,
                    "titleBlock": index_title_block_layout,
                    "northIndicator": index_north_indicator_layout,
                    "copyrightNotice": copyright_layout,
                    "aoiOverlay": index_aoi_overlay.as_dict(),
                    "webMap": index_web_map_json,
                }
            print(
                json.dumps(
                    dry_run_payload,
                    indent=2,
                )
            )
            return 0

        job_id, output_url = render_map_artifact(
            web_map_json,
            output_path,
            profile=profile,
            compose_fn=compose_page,
            compose_kwargs={
                "utm_layout": utm_layout,
                "scale_bar_layout": scale_bar_layout,
                "north_indicator_layout": north_indicator_layout,
                "copyright_layout": copyright_layout,
            },
        )
        index_job_id = None
        index_output_url = None
        if args.index_map:
            index_job_id, index_output_url = render_map_artifact(
                index_web_map_json,
                index_output_path,
                profile=profile,
                compose_fn=compose_index_page,
                compose_kwargs={
                    "title_block_layout": index_title_block_layout,
                    "north_indicator_layout": index_north_indicator_layout,
                    "copyright_layout": copyright_layout,
                },
            )
    except ToporamaError as exc:
        parser.error(str(exc))

    result_payload = {
        "snrc": resolved["identif"],
        "name": resolved["name"],
        "scaleDenominator": profile.scale_denominator,
        "jobId": job_id,
        "outputUrl": output_url,
        "outputPath": str(output_path),
    }
    if args.index_map:
        result_payload["indexMap"] = {
            "snrc": index_context_resolved["identif"],
            "name": index_context_resolved["name"],
            "jobId": index_job_id,
            "outputUrl": index_output_url,
            "outputPath": str(index_output_path),
            "aoiExtent": render_extent,
        }
    print(json.dumps(result_payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
