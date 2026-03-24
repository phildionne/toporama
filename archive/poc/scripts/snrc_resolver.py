#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json

from toporama_common import ToporamaError, resolve_snrc


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Resolve an SNRC id to the official NTS_SNRC polygon extent.",
    )
    parser.add_argument("--snrc", required=True, help="SNRC id such as 031O/06 or 031O06.")
    parser.add_argument("--json", action="store_true", help="Emit JSON.")
    parser.add_argument(
        "--include-geometry",
        action="store_true",
        help="Include the polygon geometry in the JSON output.",
    )
    args = parser.parse_args()

    try:
        resolved = resolve_snrc(args.snrc)
    except ToporamaError as exc:
        parser.error(str(exc))

    if not args.include_geometry:
        resolved = dict(resolved)
        resolved.pop("geometry", None)

    if args.json:
        print(json.dumps(resolved, indent=2))
        return 0

    extent = resolved["extent"]
    print(f"SNRC: {resolved['identif']}")
    print(f"Name: {resolved['name']}")
    print(f"Layer: {resolved['layerName']} ({resolved['layerId']})")
    print(
        "Extent (EPSG:3978): "
        f"xmin={extent['xmin']}, ymin={extent['ymin']}, xmax={extent['xmax']}, ymax={extent['ymax']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
