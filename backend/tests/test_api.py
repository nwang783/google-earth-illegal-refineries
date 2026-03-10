from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_healthcheck() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_job_lifecycle_returns_result() -> None:
    response = client.post(
        "/api/detections/jobs",
        json={
            "bbox": [-75.4, -4.95, -73.9, -3.35],
            "startDate": "2025-05-01",
            "endDate": "2025-05-30",
            "preset": "loreto_mvp",
        },
    )
    assert response.status_code == 202
    job_id = response.json()["jobId"]

    status_response = client.get(f"/api/detections/jobs/{job_id}")
    assert status_response.status_code == 200
    status_payload = status_response.json()
    assert status_payload["status"] == "succeeded"
    assert status_payload["resultUrl"].endswith(f"/api/detections/jobs/{job_id}/result")

    result_response = client.get(f"/api/detections/jobs/{job_id}/result")
    assert result_response.status_code == 200
    result_payload = result_response.json()
    assert result_payload["type"] == "FeatureCollection"
    assert result_payload["summary"]["totalDetections"] >= 1
    assert result_payload["features"][0]["properties"]["site_id"]
    assert result_payload["features"][0]["properties"]["detection_mode"] == "refinery"
    assert result_payload["summary"]["runParameters"]["detectionMode"] == "refinery"


def test_mine_job_lifecycle_returns_mode_aware_result() -> None:
    response = client.post(
        "/api/detections/jobs",
        json={
            "bbox": [-70.6, -13.05, -70.1, -12.55],
            "startDate": "2025-05-01",
            "endDate": "2025-05-30",
            "preset": "madre_de_dios_mvp",
            "detectionMode": "mine",
        },
    )
    assert response.status_code == 202
    job_id = response.json()["jobId"]

    result_response = client.get(f"/api/detections/jobs/{job_id}/result")
    assert result_response.status_code == 200
    result_payload = result_response.json()
    assert result_payload["summary"]["runParameters"]["detectionMode"] == "mine"
    assert result_payload["summary"]["mapLayers"]
    feature_properties = result_payload["features"][0]["properties"]
    assert feature_properties["detection_mode"] == "mine"
    assert feature_properties["score_breakdown"]
    assert feature_properties["mine_bare_soil_score"] is not None


def test_validation_catalog_is_mode_aware() -> None:
    response = client.get("/api/detections/validation/sites?detectionMode=mine")
    assert response.status_code == 200
    payload = response.json()
    assert payload["features"]
    assert payload["features"][0]["properties"]["name"]


def test_aoi_limit_rejects_large_bbox() -> None:
    response = client.post(
        "/api/detections/jobs",
        json={
            "bbox": [-80.0, -10.0, -60.0, 5.0],
            "startDate": "2025-05-01",
            "endDate": "2025-05-30",
        },
    )
    assert response.status_code == 400
