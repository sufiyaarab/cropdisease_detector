"""FastAPI entry point. Run locally with:  uvicorn app.main:app --reload"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errors
from app.api import admin, auth, notifications, outbreaks, plants, requests, scans
from app.config import settings
from app.deps import get_model, get_store
from app.treatment.table import table

app = FastAPI(title="Crop Disease Monitoring API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
errors.install(app)
for module in (auth, scans, plants, outbreaks, requests, admin, notifications):
    app.include_router(module.router)

# Administrator edits to the treatment table are kept in the store, so they survive restarts.
table.apply_changes(get_store().treatment_changes())


@app.get("/health", tags=["health"])
def health() -> dict:
    model = get_model()
    return {"status": "ok", "model_version": model.version, "threshold": settings.confidence_threshold,
            "healthy_threshold": getattr(model, "healthy_threshold", {}), "tile_scan": settings.tile_scan,
            "database": "postgres" if settings.database_url else "memory"}
