from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

try:
    import ee
except ModuleNotFoundError:  # pragma: no cover - exercised only in mock-only environments
    ee = None


def _resolve_credentials_path() -> Path | None:
    env_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if env_path:
        return Path(env_path)

    return None


def _load_service_account_email(credentials_path: Path) -> str:
    with credentials_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    email = payload.get("client_email")
    if not email:
        raise RuntimeError("Earth Engine credentials file is missing client_email.")
    return email


@lru_cache
def initialize_earth_engine(
    pipeline_mode: str,
    gee_project: str | None,
    gee_service_account_json_path: str | None,
) -> bool:
    if pipeline_mode != "gee":
        return False
    if ee is None:
        raise RuntimeError("earthengine-api is required when ILLEGAL_REFINERY_PIPELINE_MODE=gee")

    if not gee_project:
        raise RuntimeError(
            "Set ILLEGAL_REFINERY_GEE_PROJECT to the Google Cloud project "
            "registered for Earth Engine."
        )

    credentials_path = Path(gee_service_account_json_path) if gee_service_account_json_path else _resolve_credentials_path()
    if credentials_path is None:
        raise RuntimeError(
            "Set ILLEGAL_REFINERY_GEE_SERVICE_ACCOUNT_JSON_PATH or "
            "GOOGLE_APPLICATION_CREDENTIALS to a service account JSON key."
        )
    if not credentials_path.exists():
        raise RuntimeError(f"Earth Engine credentials file not found: {credentials_path}")

    service_account = _load_service_account_email(credentials_path)
    credentials = ee.ServiceAccountCredentials(service_account, str(credentials_path))
    ee.Initialize(credentials=credentials, project=gee_project)
    return True
