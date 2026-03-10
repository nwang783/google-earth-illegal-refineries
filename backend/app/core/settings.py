from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ILLEGAL_REFINERY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Illegal Refinery and Mine Detection MVP"
    api_prefix: str = "/api"
    frontend_origin: str = "http://localhost:5173"
    pipeline_mode: str = "mock"
    default_preset: str = "loreto_mvp"
    default_bbox: list[float] = Field(
        default_factory=lambda: [-75.4, -4.95, -73.9, -3.35]
    )
    max_aoi_sq_km: float = 40000
    max_date_window_days: int = 210
    jobs_dir: Path = BACKEND_ROOT / "data" / "jobs"
    validation_catalog_path: Path = REPO_ROOT / "data" / "validation" / "known_sites.geojson"
    mine_validation_catalog_path: Path = REPO_ROOT / "data" / "validation" / "mining_sites.geojson"
    gee_project: str | None = None
    gee_service_account_json_path: Path | None = None

    ndvi_active_threshold: float = 0.55
    thermal_active_threshold: float = 0.50
    sar_active_threshold: float = 0.50
    hydrocarbon_proxy_active_threshold: float = 0.60
    min_active_indicators: int = 3
    cluster_merge_radius_m: int = 500
    min_cluster_pixels: int = 20

    mine_ndvi_active_threshold: float = 0.45
    mine_bare_soil_active_threshold: float = 0.50
    mine_pond_active_threshold: float = 0.35
    mine_sediment_active_threshold: float = 0.40
    mine_sar_active_threshold: float = 0.45
    mine_min_active_indicators: int = 3
    mine_river_buffer_m: int = 450
    mine_max_stable_water_fraction: float = 0.7
    mine_max_cluster_area_m2: float = 15_000_000
    mine_min_new_pond_fraction: float = 0.01


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.jobs_dir.mkdir(parents=True, exist_ok=True)
    return settings
