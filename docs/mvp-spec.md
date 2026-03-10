# Illegal Oil Refinery Detection MVP

## Goal

Provide a local-first demo that lets a user choose a region and date range, submit a detection job, and review hydrocarbon-disturbance candidates on an interactive map.

## Current implementation

- FastAPI backend with async job creation, polling, and result retrieval.
- File-backed job metadata and result storage under `backend/data/jobs/`.
- Config-driven thresholds in `backend/app/core/settings.py`.
- Dual pipeline modes:
  - `mock` for local demos without external credentials
  - `gee` for actual Google Earth Engine-backed processing
- React + Vite frontend with a map, validation-site toggle, job progress state, and a detection detail drawer.
- Earth Engine imagery layer metadata is returned with each real run so the frontend can overlay detection-window RGB, baseline RGB, and derived score layers directly in the map.

## API

- `POST /api/detections/jobs`
- `GET /api/detections/jobs/{jobId}`
- `GET /api/detections/jobs/{jobId}/result`
- `GET /api/detections/validation/sites`

## Manual setup for the Earth Engine path

To run the real Earth Engine flow:

- register a Google Cloud project for Earth Engine
- enable the Earth Engine API on that project
- create a service account with Earth Engine access
- download the service-account JSON key locally
- set `ILLEGAL_REFINERY_PIPELINE_MODE=gee`
- set `ILLEGAL_REFINERY_GEE_PROJECT` to the registered Cloud project ID
- set `ILLEGAL_REFINERY_GEE_SERVICE_ACCOUNT_JSON_PATH` to the absolute path of the downloaded JSON key

## Remaining limitations

- This is still an MVP rule-based pipeline and has not been analyst-tuned against a production validation set.
- Detection polygons are derived from Earth Engine threshold masks and connected components, not a mature case-review workflow.
- For cloud-heavy windows, the app falls back toward SAR-backed visualization and marks optical confidence as degraded.
