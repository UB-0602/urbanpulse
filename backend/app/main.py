"""UrbanPulse — Digital Twin Backend."""

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import init_db
from app.api.routes_twin import router as twin_router
from app.api.routes_flood import router as flood_router
from app.api.routes_traffic import router as traffic_router
from app.api.routes_assets import router as assets_router
from app.api.routes_scenario import router as scenario_router
from app.api.routes_alerts import router as alerts_router
from app.api.routes_verify import router as verify_router
from app.api.ws import router as ws_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize DB on startup."""
    logger.info("UrbanPulse starting up...")
    logger.info(f"Data mode: {settings.data_mode}")
    logger.info(f"Bounding box: {settings.bbox_tuple}")
    try:
        init_db()
        logger.info("Database initialized")
    except Exception as exc:
        logger.warning(f"Database init skipped/unavailable ({exc}); running with in-memory/simulated fallback")
    yield
    logger.info("UrbanPulse shutting down...")


app = FastAPI(
    title="UrbanPulse API",
    description=(
        "Digital twin of Indore's Vijay Nagar / Rajwada district — "
        "predicting floods, traffic congestion, and infrastructure "
        "cascading failures."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — allow all origins in development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(twin_router)
app.include_router(flood_router)
app.include_router(traffic_router)
app.include_router(assets_router)
app.include_router(scenario_router)
app.include_router(alerts_router)
app.include_router(verify_router)
app.include_router(ws_router)


@app.get("/", tags=["Health"])
def root() -> dict:
    """Root endpoint — service info."""
    return {
        "service": "urbanpulse",
        "version": "0.1.0",
        "status": "running",
        "data_mode": settings.data_mode,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health", tags=["Health"])
def health_check() -> dict:
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "urbanpulse",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
