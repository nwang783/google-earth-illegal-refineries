from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


JobStatus = Literal["queued", "running", "succeeded", "failed"]


class DetectionJobRequest(BaseModel):
    bbox: list[float] = Field(min_length=4, max_length=4)
    startDate: date
    endDate: date
    preset: str | None = None

    @model_validator(mode="after")
    def validate_dates_and_bbox(self) -> "DetectionJobRequest":
        min_lon, min_lat, max_lon, max_lat = self.bbox
        if not (min_lon < max_lon and min_lat < max_lat):
            raise ValueError("bbox must be [minLon, minLat, maxLon, maxLat]")
        if self.startDate > self.endDate:
            raise ValueError("startDate must be before endDate")
        return self


class DetectionJobCreated(BaseModel):
    jobId: str
    status: JobStatus


class DetectionJobStatusResponse(BaseModel):
    jobId: str
    status: JobStatus
    progressMessage: str
    resultUrl: str | None = None
    error: str | None = None
    createdAt: datetime
    updatedAt: datetime


class DetectionFeatureProperties(BaseModel):
    site_id: str
    centroid: list[float]
    bbox: list[float]
    first_detection_at: str
    combined_confidence: float
    active_indicator_count: int
    ndvi_score: float
    thermal_score: float
    sar_score: float
    hydrocarbon_proxy_score: float
    source_dates: list[str]
    preview_before_url: str
    preview_after_url: str
    notes: str | None = None
    cluster_area_m2: float
    optical_confidence: Literal["good", "degraded"]
    tier: str | None = None
    source_name: str | None = None
    preview_source: str | None = None


class GeoJSONFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: dict[str, Any]
    properties: DetectionFeatureProperties


class ThresholdSnapshot(BaseModel):
    ndvi_active_threshold: float
    thermal_active_threshold: float
    sar_active_threshold: float
    hydrocarbon_proxy_active_threshold: float
    min_active_indicators: int
    cluster_merge_radius_m: int
    min_cluster_pixels: int


class MapLayerDefinition(BaseModel):
    id: str
    name: str
    type: Literal["tile"]
    url: str
    attribution: str | None = None
    opacity: float = 1.0
    defaultVisible: bool = False


class ImageryCoverage(BaseModel):
    opticalCoveragePct: float
    sarCoveragePct: float
    thermalCoveragePct: float
    opticalStatus: str


class ResultSummary(BaseModel):
    totalDetections: int
    imageryCoverage: ImageryCoverage
    runParameters: dict[str, Any]
    thresholdSnapshot: ThresholdSnapshot
    mapLayers: list[MapLayerDefinition] = Field(default_factory=list)


class DetectionResultResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[GeoJSONFeature]
    summary: ResultSummary


class ValidationCatalogResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict[str, Any]]
