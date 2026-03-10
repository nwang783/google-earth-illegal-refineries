from __future__ import annotations

from datetime import datetime
from math import cos, radians

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, status

from app.core.settings import Settings
from app.models.schemas import (
    DetectionMode,
    DetectionJobCreated,
    DetectionJobRequest,
    DetectionJobStatusResponse,
    DetectionResultResponse,
    ValidationCatalogResponse,
)
from app.services.gee_pipeline import run_detection_pipeline
from app.services.validation_catalog import load_validation_catalog_for_mode

router = APIRouter(prefix="/detections", tags=["detections"])


def _estimate_bbox_area_sq_km(bbox: list[float]) -> float:
    min_lon, min_lat, max_lon, max_lat = bbox
    mid_lat = (min_lat + max_lat) / 2
    height_km = (max_lat - min_lat) * 111.32
    width_km = (max_lon - min_lon) * 111.32 * cos(radians(mid_lat))
    return abs(height_km * width_km)


def _build_status_response(job: dict, result_url: str | None = None) -> DetectionJobStatusResponse:
    return DetectionJobStatusResponse(
        jobId=job["jobId"],
        status=job["status"],
        progressMessage=job["progressMessage"],
        resultUrl=result_url,
        error=job.get("error"),
        createdAt=datetime.fromisoformat(job["createdAt"]),
        updatedAt=datetime.fromisoformat(job["updatedAt"]),
    )


def _result_url(request: Request, job_id: str) -> str:
    return str(request.url_for("get_detection_result", job_id=job_id))


def _resolved_mode(payload: DetectionJobRequest) -> DetectionMode:
    return payload.detectionMode or "refinery"


def _run_job(request: Request, job_id: str, payload: DetectionJobRequest) -> None:
    store = request.app.state.job_store
    settings: Settings = request.app.state.settings
    detection_mode = _resolved_mode(payload)
    try:
        progress_message = (
            f"Running {detection_mode} Earth Engine anomaly pipeline"
            if settings.pipeline_mode == "gee"
            else f"Computing {detection_mode} anomaly layers"
        )
        store.update_job(job_id, status="running", progressMessage=progress_message)
        result = run_detection_pipeline(settings, payload)
        store.save_result(job_id, result)
        store.update_job(
            job_id,
            status="succeeded",
            progressMessage=f"{detection_mode.capitalize()} detection run complete",
        )
    except Exception as exc:  # pragma: no cover - defensive API guardrail
        store.update_job(
            job_id,
            status="failed",
            progressMessage=f"{detection_mode.capitalize()} detection run failed",
            error=str(exc),
        )


@router.post("/jobs", response_model=DetectionJobCreated, status_code=status.HTTP_202_ACCEPTED)
def create_detection_job(
    payload: DetectionJobRequest,
    background_tasks: BackgroundTasks,
    request: Request,
) -> DetectionJobCreated:
    settings: Settings = request.app.state.settings
    area_sq_km = _estimate_bbox_area_sq_km(payload.bbox)
    if area_sq_km > settings.max_aoi_sq_km:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"AOI is too large ({area_sq_km:.0f} sq km). Limit is {settings.max_aoi_sq_km:.0f} sq km.",
        )

    date_window_days = (payload.endDate - payload.startDate).days
    if date_window_days > settings.max_date_window_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date range is too large ({date_window_days} days). Limit is {settings.max_date_window_days} days.",
        )

    if payload.preset is None:
        payload.preset = settings.default_preset
    if payload.detectionMode is None:
        payload.detectionMode = "refinery"

    store = request.app.state.job_store
    job = store.create_job(payload)
    background_tasks.add_task(_run_job, request, job["jobId"], payload)
    return DetectionJobCreated(jobId=job["jobId"], status=job["status"])


@router.get("/jobs/{job_id}", response_model=DetectionJobStatusResponse)
def get_detection_job(job_id: str, request: Request) -> DetectionJobStatusResponse:
    store = request.app.state.job_store
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    result_url = _result_url(request, job_id) if job["status"] == "succeeded" else None
    return _build_status_response(job, result_url)


@router.get("/jobs/{job_id}/result", response_model=DetectionResultResponse, name="get_detection_result")
def get_detection_result(job_id: str, request: Request) -> DetectionResultResponse:
    store = request.app.state.job_store
    job = store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job["status"] != "succeeded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Job result is not ready yet",
        )
    result = store.get_result(job_id)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job result missing")
    return DetectionResultResponse.model_validate(result)


@router.get("/validation/sites", response_model=ValidationCatalogResponse)
def get_validation_sites(
    request: Request,
    detectionMode: DetectionMode = Query(default="refinery"),
) -> ValidationCatalogResponse:
    settings: Settings = request.app.state.settings
    catalog = load_validation_catalog_for_mode(settings, detectionMode)
    return ValidationCatalogResponse.model_validate(catalog)
