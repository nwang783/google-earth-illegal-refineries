from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.models.schemas import DetectionJobRequest


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FileJobStore:
    def __init__(self, jobs_dir: Path) -> None:
        self.jobs_dir = jobs_dir
        self.jobs_dir.mkdir(parents=True, exist_ok=True)

    def _job_path(self, job_id: str) -> Path:
        return self.jobs_dir / f"{job_id}.json"

    def _result_path(self, job_id: str) -> Path:
        return self.jobs_dir / f"{job_id}.result.json"

    def create_job(self, payload: DetectionJobRequest) -> dict[str, Any]:
        now = utc_now()
        job_id = str(uuid4())
        detection_mode = payload.detectionMode or "refinery"
        record = {
            "jobId": job_id,
            "status": "queued",
            "progressMessage": f"Queued {detection_mode} detection job",
            "error": None,
            "resultPath": None,
            "createdAt": now.isoformat(),
            "updatedAt": now.isoformat(),
            "request": payload.model_dump(mode="json"),
        }
        self._write_json(self._job_path(job_id), record)
        return record

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        path = self._job_path(job_id)
        if not path.exists():
            return None
        return self._read_json(path)

    def update_job(self, job_id: str, **changes: Any) -> dict[str, Any]:
        record = self.get_job(job_id)
        if record is None:
            raise KeyError(f"Unknown job {job_id}")
        record.update(changes)
        record["updatedAt"] = utc_now().isoformat()
        self._write_json(self._job_path(job_id), record)
        return record

    def save_result(self, job_id: str, result: dict[str, Any]) -> Path:
        path = self._result_path(job_id)
        self._write_json(path, result)
        self.update_job(job_id, resultPath=str(path))
        return path

    def get_result(self, job_id: str) -> dict[str, Any] | None:
        job = self.get_job(job_id)
        if job is None or not job.get("resultPath"):
            return None
        path = Path(job["resultPath"])
        if not path.exists():
            return None
        return self._read_json(path)

    def _read_json(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2)
