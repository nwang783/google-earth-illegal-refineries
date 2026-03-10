export type JobStatus = "queued" | "running" | "succeeded" | "failed";
export type DetectionMode = "refinery" | "mine";

export interface DetectionJobRequest {
  bbox: [number, number, number, number];
  startDate: string;
  endDate: string;
  preset?: string;
  detectionMode?: DetectionMode;
}

export interface ScoreBreakdownItem {
  id: string;
  label: string;
  value: number;
  active: boolean;
}

export interface DetectionJobCreated {
  jobId: string;
  status: JobStatus;
}

export interface DetectionJobStatusResponse {
  jobId: string;
  status: JobStatus;
  progressMessage: string;
  resultUrl?: string | null;
  error?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface DetectionFeatureProperties {
  site_id: string;
  detection_mode: DetectionMode;
  centroid: [number, number];
  bbox: [number, number, number, number];
  first_detection_at: string;
  combined_confidence: number;
  active_indicator_count: number;
  score_breakdown: ScoreBreakdownItem[];
  ndvi_score?: number | null;
  thermal_score?: number | null;
  sar_score?: number | null;
  hydrocarbon_proxy_score?: number | null;
  mine_ndvi_loss_score?: number | null;
  mine_bare_soil_score?: number | null;
  mine_pond_score?: number | null;
  mine_sediment_score?: number | null;
  source_dates: string[];
  preview_before_url: string;
  preview_after_url: string;
  notes?: string | null;
  cluster_area_m2: number;
  estimated_pixel_count?: number | null;
  water_fraction?: number | null;
  land_fraction?: number | null;
  new_pond_fraction?: number | null;
  river_distance_m?: number | null;
  elongation_ratio?: number | null;
  bbox_width_m?: number | null;
  bbox_height_m?: number | null;
  optical_confidence: "good" | "degraded";
  tier?: string | null;
  source_name?: string | null;
  preview_source?: string | null;
}

export interface GeoJsonFeature {
  type: "Feature";
  geometry: GeoJSON.Geometry;
  properties: DetectionFeatureProperties;
}

export interface MapLayerDefinition {
  id: string;
  name: string;
  type: "tile";
  url: string;
  attribution?: string | null;
  opacity: number;
  defaultVisible: boolean;
}

export interface ImageryCoverage {
  opticalCoveragePct: number;
  sarCoveragePct: number;
  thermalCoveragePct: number;
  opticalStatus: string;
}

export interface DetectionResultResponse {
  type: "FeatureCollection";
  features: GeoJsonFeature[];
  summary: {
    totalDetections: number;
    imageryCoverage: ImageryCoverage;
    runParameters: Record<string, unknown>;
    thresholdSnapshot: Record<string, unknown>;
    mapLayers: MapLayerDefinition[];
  };
}

export interface ValidationCatalogResponse {
  type: "FeatureCollection";
  features: GeoJSON.Feature[];
}
