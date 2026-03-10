export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export interface DetectionJobRequest {
  bbox: [number, number, number, number];
  startDate: string;
  endDate: string;
  preset?: string;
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
  centroid: [number, number];
  bbox: [number, number, number, number];
  first_detection_at: string;
  combined_confidence: number;
  active_indicator_count: number;
  ndvi_score: number;
  thermal_score: number;
  sar_score: number;
  hydrocarbon_proxy_score: number;
  source_dates: string[];
  preview_before_url: string;
  preview_after_url: string;
  notes?: string | null;
  cluster_area_m2: number;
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
