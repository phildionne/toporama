#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from PIL import Image

from toporama_common import (
    ToporamaError,
    build_print_profile,
    build_web_map_json,
    compute_render_extent,
    download_file,
    get_output_file_url,
    resolve_snrc,
    submit_export_job,
    wait_for_job,
)


def compose_page(rendered_map_path: Path, output_path: Path, *, profile) -> None:
    map_image = Image.open(rendered_map_path).convert("RGB")
    expected_size = (profile.map_frame_width_px, profile.map_frame_height_px)
    if map_image.size != expected_size:
        raise ToporamaError(
            f"Rendered map size {map_image.size} does not match expected map frame {expected_size}."
        )

    page = Image.new("RGB", (profile.width_px, profile.height_px), "white")
    page.paste(map_image, (profile.left_margin_px, profile.top_margin_px))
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
            compose_page(rendered_map_path, output_path, profile=profile)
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
