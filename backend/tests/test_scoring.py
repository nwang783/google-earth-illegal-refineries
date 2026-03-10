from app.services.scoring import active_indicator_count, combined_confidence, normalize_score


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
