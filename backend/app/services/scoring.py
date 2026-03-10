from __future__ import annotations

from typing import Iterable

REFINERY_CONFIDENCE_WEIGHTS = {
    "ndvi_score": 0.30,
    "thermal_score": 0.20,
    "sar_score": 0.30,
    "hydrocarbon_proxy_score": 0.20,
}

MINE_CONFIDENCE_WEIGHTS = {
    "mine_ndvi_loss_score": 0.20,
    "mine_bare_soil_score": 0.25,
    "mine_pond_score": 0.20,
    "mine_sediment_score": 0.15,
    "sar_score": 0.20,
}


def clip01(value: float) -> float:
    return max(0.0, min(1.0, round(value, 3)))


def normalize_score(value: float, min_value: float, max_value: float) -> float:
    if max_value <= min_value:
        raise ValueError("max_value must be greater than min_value")
    return clip01((value - min_value) / (max_value - min_value))


def blended_object_score(
    max_score: float,
    percentile_score: float,
    percentile_weight: float = 0.8,
) -> float:
    if not 0 <= percentile_weight <= 1:
        raise ValueError("percentile_weight must be between 0 and 1")
    blended = (max_score * (1 - percentile_weight)) + (percentile_score * percentile_weight)
    return clip01(blended)


def is_active(score: float, threshold: float) -> bool:
    return score >= threshold


def combined_confidence(
    scores: dict[str, float],
    missing_penalty: float = 0.0,
    weights: dict[str, float] | None = None,
) -> float:
    weights = weights or REFINERY_CONFIDENCE_WEIGHTS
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
