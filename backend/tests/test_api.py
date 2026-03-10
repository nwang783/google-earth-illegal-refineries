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
