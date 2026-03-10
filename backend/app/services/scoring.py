from __future__ import annotations

from typing import Iterable


def clip01(value: float) -> float:
    return max(0.0, min(1.0, round(value, 3)))


def normalize_score(value: float, min_value: float, max_value: float) -> float:
    if max_value <= min_value:
        raise ValueError("max_value must be greater than min_value")
    return clip01((value - min_value) / (max_value - min_value))


def is_active(score: float, threshold: float) -> bool:
    return score >= threshold


def combined_confidence(scores: dict[str, float], missing_penalty: float = 0.0) -> float:
    weights = {
        "ndvi_score": 0.30,
        "thermal_score": 0.20,
        "sar_score": 0.30,
        "hydrocarbon_proxy_score": 0.20,
    }
    weighted = sum(scores[key] * weights[key] for key in weights)
    confidence = weighted - missing_penalty
    return clip01(confidence)


def active_indicator_count(scores: dict[str, float], thresholds: dict[str, float]) -> int:
    return sum(
        1
        for score_name, threshold in thresholds.items()
        if is_active(scores[score_name], threshold)
    )


def average_centroid(points: Iterable[list[float]]) -> list[float]:
    points = list(points)
    if not points:
        raise ValueError("points cannot be empty")
    lon = sum(point[0] for point in points) / len(points)
    lat = sum(point[1] for point in points) / len(points)
    return [round(lon, 6), round(lat, 6)]
