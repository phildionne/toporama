#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json

from toporama_common import (
    PRINT_SERVICE_URL,
    SNRC_SERVICE_URL,
    TOPORAMA_BASEMAP_URL,
    TOPORAMA_CONFIG_URL,
    TOPORAMA_WMS_LAYER,
    TOPORAMA_WMS_URL,
    fetch_json,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect the upstream Toporama config, SNRC index service, and print service.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    args = parser.parse_args()

    config = fetch_json(TOPORAMA_CONFIG_URL)
    print_service = fetch_json(f"{PRINT_SERVICE_URL}?f=pjson")
    snrc_service = fetch_json(f"{SNRC_SERVICE_URL}?f=pjson")

    summary = {
        "configUrl": TOPORAMA_CONFIG_URL,
        "printServiceUrl": PRINT_SERVICE_URL,
        "snrcServiceUrl": SNRC_SERVICE_URL,
        "toporamaWmsUrl": TOPORAMA_WMS_URL,
        "toporamaWmsLayer": TOPORAMA_WMS_LAYER,
        "basemapUrl": TOPORAMA_BASEMAP_URL,
        "mapSpatialReference": config["gcviz"]["mapframe"]["map"]["sr"],
        "printFormats": next(
            parameter["choiceList"]
            for parameter in print_service["parameters"]
            if parameter["name"] == "Format"
        ),
        "printLayouts": next(
            parameter["choiceList"]
            for parameter in print_service["parameters"]
            if parameter["name"] == "Layout_Template"
        ),
        "snrcLayers": [
            {
                "id": layer["id"],
                "name": layer["name"],
                "geometryType": layer["geometryType"],
            }
            for layer in snrc_service["layers"]
        ],
    }

    if args.json:
        print(json.dumps(summary, indent=2))
        return 0

    print("Toporama endpoint summary")
    print(f"- Config: {summary['configUrl']}")
    print(f"- Print service: {summary['printServiceUrl']}")
    print(f"- SNRC index service: {summary['snrcServiceUrl']}")
    print(f"- Toporama WMS: {summary['toporamaWmsUrl']} ({summary['toporamaWmsLayer']})")
    print(f"- Basemap: {summary['basemapUrl']}")
    print(f"- Spatial reference: WKID {summary['mapSpatialReference']['wkid']}")
    print(f"- Print formats: {', '.join(summary['printFormats'])}")
    print(f"- Print layouts: {', '.join(summary['printLayouts'])}")
    print("- SNRC layers:")
    for layer in summary["snrcLayers"]:
        print(f"  - {layer['id']}: {layer['name']} ({layer['geometryType']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
