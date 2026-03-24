from __future__ import annotations

import argparse

from toporama.client import probe_services_summary
from toporama.errors import ToporamaError
from toporama.render import format_json_payload, render_command
from toporama.snrc import resolve_snrc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="toporama",
        description="Generate printable Toporama-style map artifacts from SNRC sheet identifiers.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    render_parser = subparsers.add_parser(
        "render",
        help="Render a Toporama map artifact from an SNRC id using the official GPServer.",
    )
    render_parser.add_argument("--snrc", required=True, help="SNRC id such as 031O/06 or 031O06.")
    render_parser.add_argument(
        "--format",
        required=True,
        choices=["jpg", "pdf", "svg"],
        help=(
            "Output format. JPG yields a composited raster page, "
            "PDF yields a single-page composited PDF, and SVG yields "
            "an editable vector-oriented page."
        ),
    )
    render_parser.add_argument("--output", required=True, help="Destination file path.")
    render_parser.add_argument("--width", type=int, default=2400, help="Page width in pixels.")
    render_parser.add_argument("--height", type=int, default=3150, help="Page height in pixels.")
    render_parser.add_argument("--dpi", type=int, default=300, help="Render DPI.")
    render_parser.add_argument(
        "--line-geojson",
        help=(
            "Optional GeoJSON file path containing a LineString or MultiLineString "
            "in standard GeoJSON lon/lat (EPSG:4326)."
        ),
    )
    render_parser.add_argument(
        "--index-map",
        action="store_true",
        help=(
            "Generate a sibling 250K index-map artifact named *-index.<ext> "
            "alongside the main output."
        ),
    )
    render_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the Web_Map_as_JSON payload instead of submitting the render job.",
    )

    resolve_parser = subparsers.add_parser(
        "resolve",
        help="Resolve an SNRC id to the official NTS_SNRC polygon extent.",
    )
    resolve_parser.add_argument("--snrc", required=True, help="SNRC id such as 031O/06 or 031O06.")
    resolve_parser.add_argument("--json", action="store_true", help="Emit JSON.")
    resolve_parser.add_argument(
        "--include-geometry",
        action="store_true",
        help="Include the polygon geometry in the JSON output.",
    )

    probe_parser = subparsers.add_parser(
        "probe",
        help="Inspect the upstream Toporama config, SNRC index service, and print service.",
    )
    probe_parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "render":
            payload = render_command(
                snrc=args.snrc,
                output_format=args.format,
                output=args.output,
                width=args.width,
                height=args.height,
                dpi=args.dpi,
                line_geojson=args.line_geojson,
                index_map=args.index_map,
                dry_run=args.dry_run,
            )
            print(format_json_payload(payload))
            return 0

        if args.command == "resolve":
            resolved = resolve_snrc(args.snrc)
            if not args.include_geometry:
                resolved = dict(resolved)
                resolved.pop("geometry", None)
            if args.json:
                print(format_json_payload(resolved))
                return 0

            extent = resolved["extent"]
            print(f"SNRC: {resolved['identif']}")
            print(f"Name: {resolved['name']}")
            print(f"Layer: {resolved['layerName']} ({resolved['layerId']})")
            print(
                "Extent (EPSG:3978): "
                f"xmin={extent['xmin']}, ymin={extent['ymin']}, "
                f"xmax={extent['xmax']}, ymax={extent['ymax']}"
            )
            return 0

        if args.command == "probe":
            summary = probe_services_summary()
            if args.json:
                print(format_json_payload(summary))
                return 0

            print("Toporama endpoint summary")
            print(f"- Config: {summary['configUrl']}")
            print(f"- Print service: {summary['printServiceUrl']}")
            print(f"- SNRC index service: {summary['snrcServiceUrl']}")
            print(f"- Toporama WMS: {summary['toporamaWmsUrl']}")
            print(f"- Toporama theme layers: {', '.join(summary['toporamaThemeLayers'])}")
            print(f"- Basemap: {summary['basemapUrl']}")
            print(f"- Spatial reference: WKID {summary['mapSpatialReference']['wkid']}")
            print(f"- Print formats: {', '.join(summary['printFormats'])}")
            print(f"- Print layouts: {', '.join(summary['printLayouts'])}")
            print("- SNRC layers:")
            for layer in summary["snrcLayers"]:
                print(f"  - {layer['id']}: {layer['name']} ({layer['geometryType']})")
            return 0
    except ToporamaError as exc:
        parser.error(str(exc))

    parser.error(f"Unsupported command: {args.command}")
    return 2
