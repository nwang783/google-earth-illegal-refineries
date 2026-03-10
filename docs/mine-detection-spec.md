# Mine Detection Extension Spec

## Purpose

Extend the existing illegal refinery MVP so the same local-first web app can also detect and review likely mining disturbance sites, with an emphasis on Amazonian alluvial and surface mining patterns that are visually and spectrally clearer than small hydrocarbon-processing sites.

The goal is not to merge all disturbance types into one opaque score. The goal is to let the current product support multiple analyst-selectable detection modes while preserving the same FastAPI job flow, GeoJSON result contract, Earth Engine imagery overlays, and detail drawer UX already implemented in this repository.

## Why This Fits The Current Codebase

The current application already has the right seams for this work:

- `backend/app/api/routes/detections.py` accepts one job payload and returns a single result document.
- `backend/app/core/settings.py` centralizes configuration and thresholds.
- `backend/app/services/gee_pipeline.py` already contains the Earth Engine orchestration, score generation, clustering, and map-layer creation in one place.
- `backend/app/models/schemas.py` already defines a flexible result schema with score fields, imagery metadata, and map layers.
- `frontend/src/app/App.tsx` exposes a simple form-driven workflow with one page and one result state.
- `frontend/src/features/map/DetectionMap.tsx` can already render multiple map layers from backend metadata.

That means the most natural implementation is to add a mode-aware extension to the existing pipeline rather than introducing a second API or separate frontend route.

## Product Goals

- Allow the user to choose between `refinery` and `mine` detection modes from the current single-page UI.
- Return mine candidates using the same job lifecycle and the same `FeatureCollection` response shape already used for refinery candidates.
- Show mode-appropriate imagery and score layers in the map control.
- Make mine candidates easier to explain than the current hydrocarbon-focused detections by surfacing more interpretable mining indicators.
- Preserve the current refinery mode unchanged unless the user explicitly selects mine mode.

## Non-Goals

- Multi-class classification of all extractive activity in one pass.
- Underground mining detection.
- Legal-versus-illegal adjudication.
- Concession boundary analysis in the first build.
- ML training or model fine-tuning.

## Target Mining Use Cases

The initial mining scope should focus on disturbance types the current sensors can observe reliably:

- alluvial gold mining near rivers
- open-surface clearing with pond formation
- tailings or sediment plume disturbance
- rapidly expanding bare-soil extraction patches

The first version should explicitly deprioritize:

- tunnel or shaft mining without visible surface disturbance
- dense urban quarry confusion handling beyond basic negative controls
- commodity-specific labeling

## Core Product Change

Add a mode selector to the existing request and UI:

- `refinery`: current hydrocarbon-disturbance workflow
- `mine`: new mining-disturbance workflow

The same endpoints should remain in place:

- `POST /api/detections/jobs`
- `GET /api/detections/jobs/{jobId}`
- `GET /api/detections/jobs/{jobId}/result`

The request body should be extended with:

- `detectionMode: "refinery" | "mine"`

If omitted, the backend should default to `refinery` to preserve backward compatibility with the current UI and tests.

## Detection Philosophy For Mine Mode

Mine mode should not reuse the hydrocarbon proxy as a core signal. Instead, it should use indicators that better fit river-adjacent and open-surface mining signatures:

1. Vegetation loss score
2. Bare soil / exposed substrate score
3. Water-pond excavation score
4. Sediment / turbidity plume score
5. SAR surface-disturbance score

Thermal should be optional or absent in the initial mine mode. It is less central for mines than for combustion-associated refinery activity.

## Proposed Mine Indicators

### Indicator 1: Vegetation Loss

Reuse the existing NDVI baseline-versus-detection window pattern in `backend/app/services/gee_pipeline.py`.

Purpose:

- capture clearing at new mine fronts
- remain comparable with the current refinery logic

Expected implementation:

- keep Sentinel-2 baseline and detection composites
- compute `baseline_ndvi - current_ndvi`
- normalize to `mine_ndvi_loss_score`

### Indicator 2: Bare Soil / Exposed Surface

Add a soil-oriented optical indicator from Sentinel-2. A practical MVP option is a normalized soil index or a simple SWIR/NIR-visible composite if the necessary bands are added to the masked Sentinel-2 selection.

Recommended approach:

- expand `_mask_sentinel2()` to retain `B11` and optionally `B12`
- compute a bare-soil proxy from baseline versus detection windows
- normalize positive change to `mine_bare_soil_score`

Purpose:

- distinguish excavation and spoil areas from ordinary vegetation change

### Indicator 3: Excavation Pond / Water Expansion

Mine sites often create small pond clusters rather than only river-surface anomalies.

Recommended approach:

- derive a water mask from Sentinel-2 classification and/or NDWI-style logic
- compare new water presence in previously non-water pixels
- emphasize fragmented inland pond emergence over stable river-channel water
- normalize to `mine_pond_score`

Purpose:

- capture alluvial pit and pond formation
- reduce confusion with stable lakes and main river channels

### Indicator 4: Sediment / Turbidity Disturbance

This should replace the refinery-specific hydrocarbon wording in mine mode.

Recommended approach:

- compute a visible-band sediment proxy over water and near-water buffers
- compare baseline versus detection windows
- combine with a distance-to-river buffer to focus on likely wash zones
- normalize to `mine_sediment_score`

Purpose:

- capture disturbed runoff and plume patterns near active extraction

### Indicator 5: SAR Disturbance

Reuse the existing Sentinel-1 delta pattern with slightly different interpretation.

Purpose:

- capture roughness and structure changes under persistent cloud cover
- support mining detection when optical imagery is sparse

Expected implementation:

- reuse the current `_s1_collection()` and SAR delta logic
- rename the mode-specific interpretation in the result payload and docs

## Mode-Specific Fusion Rules

The current refinery logic is score-first and cluster-second. Mine mode should follow the same pattern, with mode-specific thresholds.

Recommended default mine rule:

- candidate pixels where at least `3 of 5` mining indicators are active
- stronger weight on bare-soil and pond indicators than thermal
- confidence bonus when pond and bare-soil signals co-occur near river corridors

Recommended initial confidence weights:

- `mine_ndvi_loss_score`: `0.20`
- `mine_bare_soil_score`: `0.25`
- `mine_pond_score`: `0.20`
- `mine_sediment_score`: `0.15`
- `sar_score`: `0.20`

## Object-Level Robustness Rules

This is the most important quality improvement for mine mode and for the existing refinery mode.

After vectorization or bounding-box extraction, compute object-level attributes and filter obvious false positives:

- `cluster_area_m2`
- `estimated_pixel_count`
- `water_fraction`
- `land_fraction`
- `new_pond_fraction`
- `river_distance_m`
- `elongation_ratio`
- `bbox_width_m` and `bbox_height_m`

Recommended mine-specific filters:

- reject candidates dominated by stable open water
- reject very large simple river polygons
- require either:
  - clearing plus pond emergence, or
  - clearing plus bare soil plus SAR disturbance

## API And Schema Changes

### Request schema

Modify `backend/app/models/schemas.py`:

- add `DetectionMode = Literal["refinery", "mine"]`
- extend `DetectionJobRequest` with `detectionMode: DetectionMode | None = None`

### Feature properties

The current `DetectionFeatureProperties` is refinery-biased because it hardcodes:

- `ndvi_score`
- `thermal_score`
- `sar_score`
- `hydrocarbon_proxy_score`

To support mine mode cleanly, replace hardcoded scalar fields with a score bundle plus lightweight summary fields.

Recommended shape:

- keep shared properties such as `site_id`, `bbox`, `centroid`, `combined_confidence`
- add `detection_mode`
- add `score_breakdown: list[{ id, label, value, active }]`
- keep `active_indicator_count`

Backward-compatible migration option:

- retain the current fields for refinery mode
- add optional mine-specific fields:
  - `mine_bare_soil_score`
  - `mine_pond_score`
  - `mine_sediment_score`
  - `detection_mode`

The preferred medium-term direction is the generic `score_breakdown` list, but the first mine build can use optional fields if you want to minimize frontend churn.

### Summary metadata

Extend `ResultSummary.runParameters` to include:

- `detectionMode`

Extend `thresholdSnapshot` to become mode-aware:

- either separate refinery and mine threshold snapshots
- or include only the active mode snapshot per run

## Backend File-Level Plan

### `backend/app/models/schemas.py`

- add `detectionMode` to the request model
- add mode metadata to the result schema
- optionally generalize score representation

### `backend/app/core/settings.py`

- add mine-specific thresholds:
  - `mine_ndvi_active_threshold`
  - `mine_bare_soil_active_threshold`
  - `mine_pond_active_threshold`
  - `mine_sediment_active_threshold`
  - `mine_sar_active_threshold`
  - `mine_min_active_indicators`
- optionally add river-buffer and water-fraction configuration

### `backend/app/services/gee_pipeline.py`

- split the current monolithic `run_detection_pipeline()` into:
  - shared collection/composite helpers
  - `_run_refinery_pipeline()`
  - `_run_mine_pipeline()`
- reuse existing Sentinel-2, Sentinel-1, thumbnail, tile-layer, and geometry helpers
- add mine-specific score layers and map-layer definitions

### `backend/app/api/routes/detections.py`

- pass `detectionMode` through the job lifecycle
- improve progress messages to mention the active mode

### `backend/tests/test_api.py`

- add request coverage for mine mode
- assert response shape and `detection_mode`

### `backend/tests/test_scoring.py`

- add unit tests for mine thresholds and confidence combination

## Frontend File-Level Plan

### `frontend/src/lib/types.ts`

- add `detectionMode` to the request type
- extend result typing for mode-aware score fields

### `frontend/src/lib/api.ts`

- no structural change beyond passing the new field

### `frontend/src/app/App.tsx`

- add a mode selector to the existing form
- preserve `refinery` as the default
- update hero and status copy so the run reflects the selected target

### `frontend/src/features/map/DetectionMap.tsx`

- no structural rewrite needed
- render mine-specific map layers from the backend just like refinery layers

### `frontend/src/features/detections/DetectionDrawer.tsx`

- make the score section mode-aware
- show human-readable score labels for mine mode:
  - vegetation loss
  - bare soil
  - pond formation
  - sediment disturbance
  - SAR change

## Validation Data Strategy

Create a separate validation catalog for mine mode rather than overloading the current hydrocarbon one.

Recommended files:

- `data/validation/mining_sites.geojson`
- `docs/mining-validation-sources.md`

Catalog contents:

- known or likely alluvial mining sites
- negative controls:
  - oxbow lakes
  - sandbars
  - fish ponds
  - seasonally flooded forest
  - river settlements
  - legal dredging or infrastructure if known

The backend should support selecting the appropriate validation catalog by `detectionMode`.

## Map Layers For Mine Mode

Return the same style of Earth Engine layers already used in refinery mode, but tailored to mines:

- `Detection Window RGB`
- `Baseline RGB`
- `Mine Bare Soil Score`
- `Mine Pond Formation Score`
- `Mine Sediment Score`
- `SAR Change Score`

Nice-to-have overlays:

- river buffer layer
- water-mask diagnostic layer
- candidate heatmap

## UX Changes

Keep the single-page design.

Minimal UI additions:

- mode selector beside `Preset`
- detail drawer title should show `Mine candidate` or `Refinery candidate`
- caveat text should change by mode

Mine caveat example:

- “Candidates indicate probable mining disturbance, not a legal determination and not proof of active extraction.”

## Testing Strategy

### Backend unit tests

- mine threshold activation
- bare-soil normalization
- pond-emergence scoring
- mode routing between refinery and mine pipelines

### Backend integration tests

- submit a mine-mode job and assert:
  - request accepted
  - succeeded lifecycle
  - mine score fields or score breakdown present
  - mine map layers returned

### Frontend tests

- mode selector updates request payload
- mine-mode result panel renders mine labels
- map layer list includes mine-specific layers

### Manual acceptance tests

- run mine mode over a known alluvial mining area and confirm candidate overlap within an agreed tolerance
- run mine mode over river lakes and floodplain negatives and confirm they are not overwhelmingly flagged
- run refinery mode after the change and confirm no regression in current behavior

## Performance Considerations

Mine mode can become slower if pond and sediment logic are evaluated over all water pixels.

Guardrails:

- keep AOI caps already enforced in `backend/app/api/routes/detections.py`
- apply river or water-edge buffers only where needed
- prefer lightweight raster filtering and bounding-box extraction over expensive full polygonization
- cap returned feature count, as the current refinery implementation already does

## Risks

### False positives from normal river dynamics

Mitigation:

- persistent-water masking
- negative controls
- object-level filters
- river-distance and pond-shape heuristics

### Overfitting to one mining style

Mitigation:

- start with alluvial mining as the explicit scope
- document that hard-rock, quarry, and underground signatures are out of scope

### Schema bloat from multi-mode support

Mitigation:

- move toward a generic `score_breakdown` representation if the UI begins to support more than two modes

## Recommended Delivery Phases

### Phase 1: mode plumbing

- add `detectionMode` to request and UI
- route refinery and mine modes through the same API flow
- add mine validation catalog placeholders

### Phase 2: mine indicators

- add bare-soil, pond, and sediment scores
- return mine-specific map layers and previews

### Phase 3: robustness

- add object-level filters
- add negative controls
- tune thresholds against validation sites

### Phase 4: result-model cleanup

- consolidate refinery and mine score output into a generic score breakdown if needed

## Acceptance Criteria

- A user can choose `mine` mode from the existing UI and submit a job without leaving the current page.
- The backend returns a valid `FeatureCollection` for mine jobs through the existing endpoints.
- The map shows mine-specific Earth Engine imagery and score layers.
- The detail drawer clearly explains why each mine candidate was flagged.
- Mine mode reduces obvious river/lake false positives compared with naively reusing the refinery rule set.
- Refinery mode continues to work without behavioral regression.

## Must Do

- add mode selection to request, settings, pipeline routing, and UI
- implement at least three mine-specific indicators beyond reusing refinery thresholds
- add a separate mine validation catalog and negative controls
- return interpretable mine layers and detail metadata
- preserve refinery mode compatibility

## Nice To Have

- generic score-breakdown schema shared across all modes
- embedding-based change ranking as an auxiliary mining signal
- concession and settlement context overlays
- side-by-side refinery-versus-mine comparison for the same AOI
