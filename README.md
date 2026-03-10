# Illegal Oil Refinery Detection MVP

Local demo for reviewing hydrocarbon-disturbance candidates in Loreto, Peru.

## What is implemented

- FastAPI backend with async job submission, polling, and result retrieval.
- File-backed job store for local runs.
- Config-driven thresholds and result schema that match the MVP spec.
- React + Vite frontend with:
  - AOI and date controls
  - polling job status
  - map rendering for detections and validation sites
  - detail drawer with confidence breakdown and preview imagery
- Mock pipeline mode that returns deterministic candidate detections from the local validation catalog so you can visualize the flow without Earth Engine credentials.
- Real `gee` pipeline mode that computes anomaly scores from Sentinel-2, Sentinel-1, and Landsat thermal imagery when Earth Engine credentials are configured.
- Earth Engine-backed map layers so you can toggle real satellite imagery and score overlays in the visualization.

## Repository layout

- `backend/`: FastAPI API, services, settings, and tests
- `frontend/`: Vite/React map UI
- `data/validation/known_sites.geojson`: starter validation catalog
- `docs/mvp-spec.md`: checked-in MVP summary
- `docs/validation-sources.md`: validation catalog notes

## Local setup

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The backend starts on `http://localhost:8000`.

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend starts on `http://localhost:5173`.

## Manual setup you still need to do

- Install Python 3.12+ and Node 20+ if they are not already available.
- Create the backend virtual environment and install Python dependencies.
- Install the frontend npm dependencies.
- Copy `backend/.env.example` to `backend/.env`.

## Important limitation

The app now supports both:

- `ILLEGAL_REFINERY_PIPELINE_MODE=mock` for a no-credentials local demo
- `ILLEGAL_REFINERY_PIPELINE_MODE=gee` for real Earth Engine processing

That means:

- you can spin up the local server and visualize realistic-looking results
- you can inspect the API and UI end to end
- with GEE configured, the map can show real satellite imagery layers and score overlays

## Manual GEE setup

To use the real Earth Engine path, do this before starting the backend:

1. Create or choose a Google Cloud project that is registered for Earth Engine.
2. Enable the Earth Engine API for that project.
3. Create a service account that has access to Earth Engine in that project.
4. Download the service-account JSON key to your machine.
5. Set these values in `backend/.env`:

```bash
ILLEGAL_REFINERY_PIPELINE_MODE=gee
ILLEGAL_REFINERY_GEE_PROJECT=your-gcp-project-id
ILLEGAL_REFINERY_GEE_SERVICE_ACCOUNT_JSON_PATH=/absolute/path/to/service-account.json
```

If you prefer, you can also set `GOOGLE_APPLICATION_CREDENTIALS` instead of `ILLEGAL_REFINERY_GEE_SERVICE_ACCOUNT_JSON_PATH`.

## What the real GEE path does

- builds a 180-day baseline window before your requested start date
- computes real NDVI-loss, SAR-change, thermal-anomaly, and water-surface hydrocarbon-proxy score layers in Earth Engine
- thresholds and clusters candidate polygons in Earth Engine
- returns map tile URLs for RGB imagery and derived score overlays
- returns preview thumbnail URLs for each detected polygon

## Using imagery in the UI

After a successful `gee` run:

- open the layer control in the upper-right of the map
- toggle `Detection Window RGB`, `Baseline RGB`, and any derived score layers
- click a detection polygon to open before/after preview thumbnails in the detail drawer

## Testing

Backend:

```bash
cd backend
source .venv/bin/activate
pytest
```

Frontend:

```bash
cd frontend
npm run build
```