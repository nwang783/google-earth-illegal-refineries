from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.detections import router as detections_router
from app.core.settings import get_settings
from app.services.job_store import FileJobStore


settings = get_settings()
app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.settings = settings
app.state.job_store = FileJobStore(settings.jobs_dir)

app.include_router(detections_router, prefix=settings.api_prefix)


@app.get("/healthz")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
