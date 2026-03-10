import type {
  DetectionMode,
  DetectionJobCreated,
  DetectionJobRequest,
  DetectionJobStatusResponse,
  DetectionResultResponse,
  ValidationCatalogResponse,
} from "./types";

async function requestJson<T>(input: RequestInfo, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init);
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    const detail =
      payload && typeof payload.detail === "string"
        ? payload.detail
        : `Request failed with ${response.status}`;
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function createDetectionJob(payload: DetectionJobRequest) {
  return requestJson<DetectionJobCreated>("/api/detections/jobs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getDetectionJob(jobId: string) {
  return requestJson<DetectionJobStatusResponse>(`/api/detections/jobs/${jobId}`);
}

export function getDetectionResult(jobId: string) {
  return requestJson<DetectionResultResponse>(`/api/detections/jobs/${jobId}/result`);
}

export function getValidationSites(detectionMode: DetectionMode) {
  return requestJson<ValidationCatalogResponse>(
    `/api/detections/validation/sites?detectionMode=${encodeURIComponent(detectionMode)}`,
  );
}
