from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


JobStatus = Literal["queued", "running", "succeeded", "failed"]
DetectionMode = Literal["refinery", "mine"]


class DetectionJobRequest(BaseModel):
    bbox: list[float] = Field(min_length=4, max_length=4)
    startDate: date
    endDate: date
    preset: str | None = None
    detectionMode: DetectionMode | None = None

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


class ScoreBreakdownItem(BaseModel):
    id: str
    label: str
    value: float
    active: bool


class DetectionFeatureProperties(BaseModel):
    site_id: str
    detection_mode: DetectionMode
    centroid: list[float]
    bbox: list[float]
    first_detection_at: str
    combined_confidence: float
    active_indicator_count: int
    score_breakdown: list[ScoreBreakdownItem] = Field(default_factory=list)
    ndvi_score: float | None = None
    thermal_score: float | None = None
    sar_score: float | None = None
    hydrocarbon_proxy_score: float | None = None
    mine_ndvi_loss_score: float | None = None
    mine_bare_soil_score: float | None = None
    mine_pond_score: float | None = None
    mine_sediment_score: float | None = None
    source_dates: list[str]
    preview_before_url: str
    preview_after_url: str
    notes: str | None = None
    cluster_area_m2: float
    estimated_pixel_count: float | None = None
    water_fraction: float | None = None
    land_fraction: float | None = None
    new_pond_fraction: float | None = None
    river_distance_m: float | None = None
    elongation_ratio: float | None = None
    bbox_width_m: float | None = None
    bbox_height_m: float | None = None
    optical_confidence: Literal["good", "degraded"]
    tier: str | None = None
    source_name: str | None = None
    preview_source: str | None = None


class GeoJSONFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: dict[str, Any]
    properties: DetectionFeatureProperties


class ThresholdSnapshot(BaseModel):
    detection_mode: DetectionMode
    ndvi_active_threshold: float | None = None
    thermal_active_threshold: float | None = None
    sar_active_threshold: float | None = None
    hydrocarbon_proxy_active_threshold: float | None = None
    min_active_indicators: int | None = None
    mine_ndvi_active_threshold: float | None = None
    mine_bare_soil_active_threshold: float | None = None
    mine_pond_active_threshold: float | None = None
    mine_sediment_active_threshold: float | None = None
    mine_sar_active_threshold: float | None = None
    mine_min_active_indicators: int | None = None
    cluster_merge_radius_m: int
    min_cluster_pixels: int
    mine_river_buffer_m: int | None = None
    mine_max_stable_water_fraction: float | None = None
    mine_max_cluster_area_m2: float | None = None
    mine_min_new_pond_fraction: float | None = None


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
