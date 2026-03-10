from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


def _load_geojson(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


@lru_cache
def load_validation_catalog(path: Path) -> dict[str, Any]:
    return _load_geojson(path)


def features_within_bbox(catalog: dict[str, Any], bbox: list[float]) -> list[dict[str, Any]]:
    min_lon, min_lat, max_lon, max_lat = bbox
    results: list[dict[str, Any]] = []
    for feature in catalog["features"]:
        geometry = feature.get("geometry", {})
        coordinates = geometry.get("coordinates", [])
        if geometry.get("type") == "Point" and len(coordinates) == 2:
            lon, lat = coordinates
            if min_lon <= lon <= max_lon and min_lat <= lat <= max_lat:
                results.append(feature)
    return results
