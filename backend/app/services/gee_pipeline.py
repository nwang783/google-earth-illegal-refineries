from __future__ import annotations

from datetime import date, timedelta
from hashlib import sha256
from typing import Any
from urllib.parse import quote

import ee

from app.core.settings import Settings
from app.models.schemas import ThresholdSnapshot
from app.models.schemas import DetectionJobRequest
from app.services.gee_client import initialize_earth_engine
from app.services.scoring import active_indicator_count, combined_confidence, normalize_score
from app.services.validation_catalog import features_within_bbox, load_validation_catalog


def _deterministic_float(seed: str, low: float, high: float) -> float:
    digest = sha256(seed.encode("utf-8")).hexdigest()
    fraction = int(digest[:8], 16) / 0xFFFFFFFF
    return round(low + (high - low) * fraction, 3)


def _preview_data_uri(title: str, subtitle: str, tone: str) -> str:
    svg = f"""
<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{tone}" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
  </defs>
  <rect width="640" height="360" fill="url(#g)" />
  <rect x="40" y="40" width="560" height="280" rx="18" fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.18)" />
  <text x="60" y="95" fill="white" font-family="Arial, sans-serif" font-size="28" font-weight="700">{title}</text>
  <text x="60" y="140" fill="white" font-family="Arial, sans-serif" font-size="18">{subtitle}</text>
  <text x="60" y="290" fill="#cbd5e1" font-family="Arial, sans-serif" font-size="15">Placeholder preview generated locally for the MVP demo.</text>
</svg>
""".strip()
    return f"data:image/svg+xml;charset=utf-8,{quote(svg)}"


def _make_square(lon: float, lat: float, radius_deg: float) -> tuple[list[float], dict[str, Any]]:
    bbox = [
        round(lon - radius_deg, 6),
        round(lat - radius_deg, 6),
        round(lon + radius_deg, 6),
        round(lat + radius_deg, 6),
    ]
    polygon = {
        "type": "Polygon",
        "coordinates": [[
            [bbox[0], bbox[1]],
            [bbox[2], bbox[1]],
            [bbox[2], bbox[3]],
            [bbox[0], bbox[3]],
            [bbox[0], bbox[1]],
        ]],
    }
    return bbox, polygon


def _score_bundle(seed: str) -> dict[str, float]:
    ndvi_raw = _deterministic_float(f"{seed}:ndvi", 0.18, 0.48)
    thermal_raw = _deterministic_float(f"{seed}:thermal", 2.5, 10.0)
    sar_raw = _deterministic_float(f"{seed}:sar", 2.0, 5.2)
    hydro_raw = _deterministic_float(f"{seed}:hydro", 0.12, 0.7)
    return {
        "ndvi_score": normalize_score(ndvi_raw, 0.1, 0.5),
        "thermal_score": normalize_score(thermal_raw, 2.0, 12.0),
        "sar_score": normalize_score(sar_raw, 1.5, 6.0),
        "hydrocarbon_proxy_score": normalize_score(hydro_raw, 0.1, 0.75),
    }


def _threshold_snapshot(settings: Settings) -> dict[str, Any]:
    return ThresholdSnapshot(
        ndvi_active_threshold=settings.ndvi_active_threshold,
        thermal_active_threshold=settings.thermal_active_threshold,
        sar_active_threshold=settings.sar_active_threshold,
        hydrocarbon_proxy_active_threshold=settings.hydrocarbon_proxy_active_threshold,
        min_active_indicators=settings.min_active_indicators,
        cluster_merge_radius_m=settings.cluster_merge_radius_m,
        min_cluster_pixels=settings.min_cluster_pixels,
    ).model_dump()


def _normalize_image(image: ee.Image, min_value: float, max_value: float, band_name: str) -> ee.Image:
    return image.subtract(min_value).divide(max_value - min_value).clamp(0, 1).rename(band_name)


def _aoi_geometry(bbox: list[float]) -> ee.Geometry:
    return ee.Geometry.Rectangle(bbox, proj=None, geodesic=False)


def _mask_sentinel2(image: ee.Image) -> ee.Image:
    qa60 = image.select("QA60")
    scl = image.select("SCL")
    cloud_free = qa60.bitwiseAnd(1 << 10).eq(0).And(qa60.bitwiseAnd(1 << 11).eq(0))
    scl_mask = (
        scl.neq(3)
        .And(scl.neq(8))
        .And(scl.neq(9))
        .And(scl.neq(10))
        .And(scl.neq(11))
    )
    scaled = image.select(["B2", "B3", "B4", "B8"]).divide(10000).addBands(scl)
    return scaled.updateMask(cloud_free.And(scl_mask)).copyProperties(image, ["system:time_start"])


def _s2_collection(aoi: ee.Geometry, start: str, end: str) -> ee.ImageCollection:
    return (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 70))
        .map(_mask_sentinel2)
    )


def _s1_collection(aoi: ee.Geometry, start: str, end: str) -> ee.ImageCollection:
    return (
        ee.ImageCollection("COPERNICUS/S1_GRD")
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VH"))
        .select(["VV", "VH"])
    )


def _mask_landsat_qa(image: ee.Image) -> ee.Image:
    qa = image.select("QA_PIXEL")
    mask = qa.bitwiseAnd(1 << 3).eq(0).And(qa.bitwiseAnd(1 << 4).eq(0)).And(qa.bitwiseAnd(1 << 5).eq(0))
    thermal = image.select("ST_B10").multiply(0.00341802).add(149.0).rename("thermal_k")
    return thermal.updateMask(mask).copyProperties(image, ["system:time_start"])


def _thermal_collection(aoi: ee.Geometry, start: str, end: str) -> ee.ImageCollection:
    return (
        ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
        .merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2"))
        .filterBounds(aoi)
        .filterDate(start, end)
        .filter(ee.Filter.eq("PROCESSING_LEVEL", "L2SP"))
        .map(_mask_landsat_qa)
    )


def _safe_collection_size(collection: ee.ImageCollection) -> int:
    return int(collection.size().getInfo())


def _coverage_pct(image: ee.Image, band_name: str, geometry: ee.Geometry, scale: int) -> float:
    value = image.select(band_name).mask().reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=scale,
        bestEffort=True,
        maxPixels=1_000_000,
    ).get(band_name).getInfo()
    if value is None:
        return 0.0
    return round(float(value) * 100, 1)


def _tile_layer(image: ee.Image, vis_params: dict[str, Any], layer_id: str, name: str, opacity: float, default_visible: bool) -> dict[str, Any]:
    map_id = image.getMapId(vis_params)
    return {
        "id": layer_id,
        "name": name,
        "type": "tile",
        "url": map_id["tile_fetcher"].url_format,
        "attribution": "Google Earth Engine",
        "opacity": opacity,
        "defaultVisible": default_visible,
    }


def _thumb_url(image: ee.Image, vis_params: dict[str, Any], region: dict[str, Any]) -> str:
    return image.getThumbURL({
        **vis_params,
        "region": region,
        "dimensions": "640x360",
        "format": "jpg",
    })


def _flatten_coordinates(coordinates: Any) -> list[list[float]]:
    if not isinstance(coordinates, list):
        return []
    if coordinates and isinstance(coordinates[0], (int, float)):
        return [coordinates]
    flattened: list[list[float]] = []
    for item in coordinates:
        flattened.extend(_flatten_coordinates(item))
    return flattened


def _bbox_from_geometry(geometry: dict[str, Any]) -> list[float]:
    points = _flatten_coordinates(geometry.get("coordinates", []))
    lons = [point[0] for point in points]
    lats = [point[1] for point in points]
    return [round(min(lons), 6), round(min(lats), 6), round(max(lons), 6), round(max(lats), 6)]


def _centroid_from_bbox(bbox: list[float]) -> list[float]:
    return [round((bbox[0] + bbox[2]) / 2, 6), round((bbox[1] + bbox[3]) / 2, 6)]


def _safe_number(value: Any) -> float:
    if value is None:
        return 0.0
    return round(float(value), 3)


def _build_mock_feature(
    settings: Settings,
    request: DetectionJobRequest,
    source_feature: dict[str, Any],
    index: int,
) -> dict[str, Any]:
    lon, lat = source_feature["geometry"]["coordinates"]
    seed = f"{lon}:{lat}:{request.endDate.isoformat()}"
    scores = _score_bundle(seed)
    thresholds = {
        "ndvi_score": settings.ndvi_active_threshold,
        "thermal_score": settings.thermal_active_threshold,
        "sar_score": settings.sar_active_threshold,
        "hydrocarbon_proxy_score": settings.hydrocarbon_proxy_active_threshold,
    }
    active_count = active_indicator_count(scores, thresholds)
    if active_count < settings.min_active_indicators:
        scores["hydrocarbon_proxy_score"] = max(
            settings.hydrocarbon_proxy_active_threshold,
            scores["hydrocarbon_proxy_score"],
        )
        active_count = active_indicator_count(scores, thresholds)

    cluster_area = round(_deterministic_float(f"{seed}:area", 25000, 120000), 2)
    bbox, geometry = _make_square(lon, lat, radius_deg=0.02 + (index * 0.002))
    first_detection_at = (request.endDate - timedelta(days=7 + index)).isoformat()
    confidence = combined_confidence(scores, missing_penalty=0.08 if index % 3 == 0 else 0.0)
    source_name = source_feature.get("properties", {}).get("name")
    tier = source_feature.get("properties", {}).get("tier", "tier_2")

    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "site_id": f"site-{index + 1:03d}",
            "centroid": [lon, lat],
            "bbox": bbox,
            "first_detection_at": first_detection_at,
            "combined_confidence": confidence,
            "active_indicator_count": active_count,
            "ndvi_score": scores["ndvi_score"],
            "thermal_score": scores["thermal_score"],
            "sar_score": scores["sar_score"],
            "hydrocarbon_proxy_score": scores["hydrocarbon_proxy_score"],
            "source_dates": [
                (request.endDate - timedelta(days=14)).isoformat(),
                (request.endDate - timedelta(days=4)).isoformat(),
            ],
            "preview_before_url": _preview_data_uri(
                "Before window",
                f"{source_name or 'Candidate site'} baseline imagery summary",
                "#14532d",
            ),
            "preview_after_url": _preview_data_uri(
                "Detection window",
                f"{source_name or 'Candidate site'} anomaly-focused preview",
                "#7c2d12",
            ),
            "notes": source_feature.get("properties", {}).get(
                "notes",
                "Mocked candidate derived from the validation catalog for local MVP review.",
            ),
            "cluster_area_m2": cluster_area,
            "optical_confidence": "degraded" if index % 3 == 0 else "good",
            "tier": tier,
            "source_name": source_name,
            "preview_source": "mock",
        },
    }


def _run_mock_pipeline(settings: Settings, request: DetectionJobRequest) -> dict[str, Any]:
    catalog = load_validation_catalog(settings.validation_catalog_path)
    source_features = features_within_bbox(catalog, request.bbox)
    if not source_features:
        source_features = catalog["features"][:2]

    features = [
        _build_mock_feature(settings, request, feature, index)
        for index, feature in enumerate(source_features[:5])
    ]

    summary = {
        "totalDetections": len(features),
        "imageryCoverage": {
            "opticalCoveragePct": 72.0,
            "sarCoveragePct": 94.0,
            "thermalCoveragePct": 38.0,
            "opticalStatus": "degraded if persistent clouds limit usable Sentinel-2 scenes",
        },
        "runParameters": {
            "bbox": request.bbox,
            "startDate": request.startDate.isoformat(),
            "endDate": request.endDate.isoformat(),
            "preset": request.preset or settings.default_preset,
            "pipelineMode": settings.pipeline_mode,
        },
        "thresholdSnapshot": _threshold_snapshot(settings),
        "mapLayers": [],
    }
    return {"type": "FeatureCollection", "features": features, "summary": summary}


def _date_string(value: date) -> str:
    return value.isoformat()


def _run_gee_pipeline(settings: Settings, request: DetectionJobRequest) -> dict[str, Any]:
    initialize_earth_engine(
        settings.pipeline_mode,
        settings.gee_project,
        str(settings.gee_service_account_json_path) if settings.gee_service_account_json_path else None,
    )

    aoi = _aoi_geometry(request.bbox)
    baseline_start = _date_string(request.startDate - timedelta(days=180))
    baseline_end = _date_string(request.startDate)
    detection_start = _date_string(request.startDate)
    detection_end = _date_string(request.endDate + timedelta(days=1))

    baseline_s2_collection = _s2_collection(aoi, baseline_start, baseline_end)
    detection_s2_collection = _s2_collection(aoi, detection_start, detection_end)
    baseline_s1_collection = _s1_collection(aoi, baseline_start, baseline_end)
    detection_s1_collection = _s1_collection(aoi, detection_start, detection_end)
    baseline_thermal_collection = _thermal_collection(aoi, baseline_start, baseline_end)
    detection_thermal_collection = _thermal_collection(aoi, detection_start, detection_end)

    baseline_s2_count = _safe_collection_size(baseline_s2_collection)
    detection_s2_count = _safe_collection_size(detection_s2_collection)
    baseline_s1_count = _safe_collection_size(baseline_s1_collection)
    detection_s1_count = _safe_collection_size(detection_s1_collection)
    baseline_thermal_count = _safe_collection_size(baseline_thermal_collection)
    detection_thermal_count = _safe_collection_size(detection_thermal_collection)

    zero = ee.Image.constant(0).clip(aoi).toFloat()

    if baseline_s2_count > 0 and detection_s2_count > 0:
        baseline_s2 = baseline_s2_collection.median().clip(aoi)
        detection_s2 = detection_s2_collection.median().clip(aoi)
        baseline_ndvi = baseline_s2.normalizedDifference(["B8", "B4"]).rename("baseline_ndvi")
        detection_ndvi = detection_s2.normalizedDifference(["B8", "B4"]).rename("current_ndvi")
        ndvi_drop = baseline_ndvi.subtract(detection_ndvi).max(0)
        ndvi_score = _normalize_image(ndvi_drop, 0.1, 0.5, "ndvi_score")

        baseline_osi = baseline_s2.select("B3").add(baseline_s2.select("B4")).divide(
            baseline_s2.select("B2").max(0.0001)
        )
        detection_osi = detection_s2.select("B3").add(detection_s2.select("B4")).divide(
            detection_s2.select("B2").max(0.0001)
        )
        water_mask = detection_s2.select("SCL").eq(6).focalMax(radius=45, units="meters")
        hydro_delta = detection_osi.subtract(baseline_osi).max(0).updateMask(water_mask)
        hydrocarbon_proxy_score = _normalize_image(hydro_delta, 0.05, 0.4, "hydrocarbon_proxy_score")
        optical_confidence = "good"
        preview_source = "sentinel2_rgb"
    else:
        baseline_s2 = ee.Image.constant([0, 0, 0, 0, 0]).rename(["B2", "B3", "B4", "B8", "SCL"]).clip(aoi).toFloat()
        detection_s2 = baseline_s2
        ndvi_score = zero.rename("ndvi_score")
        hydrocarbon_proxy_score = zero.rename("hydrocarbon_proxy_score")
        optical_confidence = "degraded"
        preview_source = "sentinel1_vv"

    if baseline_s1_count > 0 and detection_s1_count > 0:
        baseline_s1 = baseline_s1_collection.median().clip(aoi)
        detection_s1 = detection_s1_collection.median().clip(aoi)
        sar_delta = (
            baseline_s1.select("VV").subtract(detection_s1.select("VV")).abs().multiply(0.6)
            .add(baseline_s1.select("VH").subtract(detection_s1.select("VH")).abs().multiply(0.4))
        )
        sar_score = _normalize_image(sar_delta, 1.5, 6.0, "sar_score")
    else:
        baseline_s1 = ee.Image.constant([0, 0]).rename(["VV", "VH"]).clip(aoi).toFloat()
        detection_s1 = baseline_s1
        sar_score = zero.rename("sar_score")

    if baseline_thermal_count > 0 and detection_thermal_count > 0:
        baseline_thermal = baseline_thermal_collection.median().clip(aoi)
        detection_thermal = detection_thermal_collection.median().clip(aoi)
        thermal_delta = detection_thermal.select("thermal_k").subtract(baseline_thermal.select("thermal_k")).max(0)
        thermal_score = _normalize_image(thermal_delta, 2.0, 12.0, "thermal_score")
    else:
        baseline_thermal = zero.rename("thermal_k")
        detection_thermal = zero.rename("thermal_k")
        thermal_score = zero.rename("thermal_score")

    ndvi_active = ndvi_score.gte(settings.ndvi_active_threshold)
    thermal_active = thermal_score.gte(settings.thermal_active_threshold)
    sar_active = sar_score.gte(settings.sar_active_threshold)
    hydro_active = hydrocarbon_proxy_score.gte(settings.hydrocarbon_proxy_active_threshold)

    active_indicator_count_image = (
        ndvi_active.add(thermal_active).add(sar_active).add(hydro_active).rename("active_indicator_count")
    )

    missing_penalty = 0.0
    if baseline_s2_count == 0 or detection_s2_count == 0:
        missing_penalty += 0.15
    if baseline_thermal_count == 0 or detection_thermal_count == 0:
        missing_penalty += 0.08

    combined_confidence_image = (
        ndvi_score.multiply(0.3)
        .add(thermal_score.multiply(0.2))
        .add(sar_score.multiply(0.3))
        .add(hydrocarbon_proxy_score.multiply(0.2))
        .subtract(missing_penalty)
        .clamp(0, 1)
        .rename("combined_confidence")
    )

    candidate_mask = active_indicator_count_image.gte(settings.min_active_indicators).selfMask()
    merged_mask = candidate_mask.focalMax(radius=settings.cluster_merge_radius_m, units="meters").selfMask()

    score_stack = ee.Image.cat([
        ndvi_score,
        thermal_score,
        sar_score,
        hydrocarbon_proxy_score,
        active_indicator_count_image,
        combined_confidence_image,
    ])

    vectors = merged_mask.reduceToVectors(
        geometry=aoi,
        scale=90,
        geometryType="bb",
        eightConnected=True,
        reducer=ee.Reducer.countEvery(),
        bestEffort=True,
        maxPixels=1e10,
        tileScale=4,
    )

    def enrich_feature(feature: ee.Feature) -> ee.Feature:
        stats = score_stack.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=feature.geometry(),
            scale=90,
            bestEffort=True,
            maxPixels=1e8,
        )
        return (
            feature.set(stats)
            .set("cluster_area_m2", feature.geometry().area(1))
            .set("estimated_pixel_count", feature.geometry().area(1).divide(30 * 30))
            .set("first_detection_at", detection_start)
        )

    enriched_vectors = (
        vectors.map(enrich_feature)
        .filter(ee.Filter.gte("estimated_pixel_count", settings.min_cluster_pixels))
        .sort("combined_confidence", False)
        .limit(12)
    )
    vectors_info = enriched_vectors.getInfo()

    optical_layers_available = baseline_s2_count > 0 and detection_s2_count > 0
    map_layers: list[dict[str, Any]] = []
    if optical_layers_available:
        map_layers.extend([
            _tile_layer(
                detection_s2,
                {"bands": ["B4", "B3", "B2"], "min": 0.02, "max": 0.3, "gamma": 1.1},
                "detection-optical",
                "Detection Window RGB",
                1.0,
                True,
            ),
            _tile_layer(
                baseline_s2,
                {"bands": ["B4", "B3", "B2"], "min": 0.02, "max": 0.3, "gamma": 1.1},
                "baseline-optical",
                "Baseline RGB",
                0.85,
                False,
            ),
        ])
    elif detection_s1_count > 0:
        map_layers.extend([
            _tile_layer(
                detection_s1.select("VV"),
                {"min": -22, "max": -5, "palette": ["#020617", "#dbeafe"]},
                "detection-sar-vv",
                "Detection Window SAR VV",
                1.0,
                True,
            ),
            _tile_layer(
                baseline_s1.select("VV"),
                {"min": -22, "max": -5, "palette": ["#020617", "#dbeafe"]},
                "baseline-sar-vv",
                "Baseline SAR VV",
                0.85,
                False,
            ),
        ])

    if baseline_s2_count > 0 and detection_s2_count > 0:
        map_layers.append(
            _tile_layer(
                ndvi_score,
                {"min": 0, "max": 1, "palette": ["#0f172a", "#f59e0b", "#ef4444"]},
                "ndvi-loss-score",
                "NDVI Loss Score",
                0.75,
                False,
            )
        )
        map_layers.append(
            _tile_layer(
                hydrocarbon_proxy_score,
                {"min": 0, "max": 1, "palette": ["#082f49", "#38bdf8", "#fde68a", "#f97316"]},
                "hydrocarbon-proxy-score",
                "Water-Surface Hydrocarbon Proxy",
                0.75,
                False,
            )
        )
    if detection_s1_count > 0 and baseline_s1_count > 0:
        map_layers.append(
            _tile_layer(
                sar_score,
                {"min": 0, "max": 1, "palette": ["#020617", "#2563eb", "#d946ef", "#f8fafc"]},
                "sar-change-score",
                "SAR Change Score",
                0.7,
                False,
            )
        )
    if detection_thermal_count > 0 and baseline_thermal_count > 0:
        map_layers.append(
            _tile_layer(
                thermal_score,
                {"min": 0, "max": 1, "palette": ["#111827", "#22c55e", "#f59e0b", "#ef4444"]},
                "thermal-score",
                "Thermal Anomaly Score",
                0.7,
                False,
            )
        )

    if optical_layers_available:
        before_preview_image = baseline_s2
        before_preview_vis = {"bands": ["B4", "B3", "B2"], "min": 0.02, "max": 0.3, "gamma": 1.1}
        after_preview_image = detection_s2
        after_preview_vis = before_preview_vis
    else:
        before_preview_image = baseline_s1.select("VV")
        before_preview_vis = {"min": -22, "max": -5, "palette": ["#020617", "#dbeafe"]}
        after_preview_image = detection_s1.select("VV")
        after_preview_vis = before_preview_vis

    features: list[dict[str, Any]] = []
    for index, feature_info in enumerate(vectors_info.get("features", [])):
        geometry = feature_info["geometry"]
        bbox = _bbox_from_geometry(geometry)
        centroid = _centroid_from_bbox(bbox)
        region = ee.Geometry(geometry).bounds(1).getInfo()
        properties = feature_info.get("properties", {})
        features.append({
            "type": "Feature",
            "geometry": geometry,
            "properties": {
                "site_id": f"gee-site-{index + 1:03d}",
                "centroid": centroid,
                "bbox": bbox,
                "first_detection_at": properties.get("first_detection_at", detection_start),
                "combined_confidence": _safe_number(properties.get("combined_confidence")),
                "active_indicator_count": int(round(float(properties.get("active_indicator_count", 0)))),
                "ndvi_score": _safe_number(properties.get("ndvi_score")),
                "thermal_score": _safe_number(properties.get("thermal_score")),
                "sar_score": _safe_number(properties.get("sar_score")),
                "hydrocarbon_proxy_score": _safe_number(properties.get("hydrocarbon_proxy_score")),
                "source_dates": [detection_start, request.endDate.isoformat()],
                "preview_before_url": _thumb_url(before_preview_image, before_preview_vis, region),
                "preview_after_url": _thumb_url(after_preview_image, after_preview_vis, region),
                "notes": (
                    "Earth Engine-derived candidate based on multi-indicator anomaly fusion. "
                    "Treat water-surface hydrocarbon proxy as supporting evidence only."
                ),
                "cluster_area_m2": round(float(properties.get("cluster_area_m2", 0.0)), 2),
                "optical_confidence": optical_confidence,
                "tier": None,
                "source_name": None,
                "preview_source": preview_source,
            },
        })

    imagery_coverage = {
        "opticalCoveragePct": (
            _coverage_pct(detection_s2, "B4", aoi, 60) if optical_layers_available else 0.0
        ),
        "sarCoveragePct": (
            _coverage_pct(detection_s1, "VV", aoi, 60) if detection_s1_count > 0 else 0.0
        ),
        "thermalCoveragePct": (
            _coverage_pct(detection_thermal, "thermal_k", aoi, 120) if detection_thermal_count > 0 else 0.0
        ),
        "opticalStatus": (
            "good optical coverage for the selected detection window"
            if optical_layers_available
            else "degraded because no usable Sentinel-2 observations were available in the detection window"
        ),
    }

    summary = {
        "totalDetections": len(features),
        "imageryCoverage": imagery_coverage,
        "runParameters": {
            "bbox": request.bbox,
            "startDate": request.startDate.isoformat(),
            "endDate": request.endDate.isoformat(),
            "preset": request.preset or settings.default_preset,
            "pipelineMode": settings.pipeline_mode,
            "baselineStartDate": baseline_start,
            "baselineEndDate": baseline_end,
            "collections": {
                "sentinel2DetectionScenes": detection_s2_count,
                "sentinel1DetectionScenes": detection_s1_count,
                "landsatDetectionScenes": detection_thermal_count,
            },
        },
        "thresholdSnapshot": _threshold_snapshot(settings),
        "mapLayers": map_layers,
    }
    return {"type": "FeatureCollection", "features": features, "summary": summary}


def run_detection_pipeline(settings: Settings, request: DetectionJobRequest) -> dict[str, Any]:
    if settings.pipeline_mode == "mock":
        return _run_mock_pipeline(settings, request)
    if settings.pipeline_mode == "gee":
        return _run_gee_pipeline(settings, request)
    raise NotImplementedError(
        "Unsupported pipeline mode. Use ILLEGAL_REFINERY_PIPELINE_MODE=mock or gee."
    )
