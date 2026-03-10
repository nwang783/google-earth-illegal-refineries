from app.services.scoring import (
    MINE_CONFIDENCE_WEIGHTS,
    active_indicator_count,
    blended_object_score,
    combined_confidence,
    normalize_score,
)


def test_normalize_score_clips_bounds() -> None:
    assert normalize_score(0.05, 0.1, 0.5) == 0.0
    assert normalize_score(0.3, 0.1, 0.5) == 0.5
    assert normalize_score(0.9, 0.1, 0.5) == 1.0


def test_active_indicator_count_matches_thresholds() -> None:
    scores = {
        "ndvi_score": 0.7,
        "thermal_score": 0.3,
        "sar_score": 0.9,
        "hydrocarbon_proxy_score": 0.62,
    }
    thresholds = {
        "ndvi_score": 0.55,
        "thermal_score": 0.5,
        "sar_score": 0.5,
        "hydrocarbon_proxy_score": 0.6,
    }
    assert active_indicator_count(scores, thresholds) == 3


def test_combined_confidence_applies_missing_penalty() -> None:
    scores = {
        "ndvi_score": 0.8,
        "thermal_score": 0.7,
        "sar_score": 0.9,
        "hydrocarbon_proxy_score": 0.6,
    }
    assert combined_confidence(scores) == 0.77
    assert combined_confidence(scores, missing_penalty=0.1) == 0.67


def test_mine_combined_confidence_uses_mode_specific_weights() -> None:
    scores = {
        "mine_ndvi_loss_score": 0.8,
        "mine_bare_soil_score": 0.9,
        "mine_pond_score": 0.7,
        "mine_sediment_score": 0.5,
        "sar_score": 0.6,
    }
    assert combined_confidence(scores, weights=MINE_CONFIDENCE_WEIGHTS) == 0.72


def test_active_indicator_count_matches_mine_thresholds() -> None:
    scores = {
        "mine_ndvi_loss_score": 0.65,
        "mine_bare_soil_score": 0.55,
        "mine_pond_score": 0.2,
        "mine_sediment_score": 0.51,
        "sar_score": 0.48,
    }
    thresholds = {
        "mine_ndvi_loss_score": 0.45,
        "mine_bare_soil_score": 0.5,
        "mine_pond_score": 0.35,
        "mine_sediment_score": 0.4,
        "sar_score": 0.45,
    }
    assert active_indicator_count(scores, thresholds) == 4


def test_blended_object_score_prefers_high_percentile_over_peak() -> None:
    assert blended_object_score(1.0, 0.25) == 0.4
    assert blended_object_score(0.8, 0.6, percentile_weight=0.75) == 0.65
