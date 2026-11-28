"""API routes for cascading scenario execution and comparison."""

import logging
from datetime import datetime, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends
from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.city import RoadSegment
from app.services.cascade.engine import CascadeEngine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/scenario", tags=["Cascade Scenarios"])
MODEL_VERSION = "0.5.0"


@lru_cache(maxsize=1)
def _get_engine() -> CascadeEngine:
    return CascadeEngine()


class ScenarioRunRequest(BaseModel):
    """Request body for POST /api/scenario/run."""

    rain_mm_per_hr: list[float] = Field(default_factory=lambda: [60.0] * 6)
    closed_segment_ids: list[str] = Field(default_factory=list)
    fault_asset_ids: list[str] = Field(default_factory=list)
    drain_capacity_mm_hr: float = Field(default=20.0, ge=0.0, le=200.0)
    num_trips: int = Field(default=800, ge=100, le=2500)


class ScenarioCompareRequest(BaseModel):
    """Request body for POST /api/scenario/compare."""

    baseline: ScenarioRunRequest
    intervention: ScenarioRunRequest


def _load_roads_optional(db: Session) -> list[dict] | None:
    try:
        rows = db.query(RoadSegment).all()
        if rows:
            return [
                {
                    "segment_id": r.segment_id,
                    "name": r.name,
                    "road_type": r.road_type,
                    "is_underpass": bool(r.is_underpass),
                    "coordinates": [list(pt) for pt in to_shape(r.geometry).coords],
                }
                for r in rows
            ]
    except Exception as exc:
        logger.warning("DB road load skipped (%s); using graph roads.", exc)
    return None


@router.post("/run")
def run_scenario(req: ScenarioRunRequest, db: Session = Depends(get_db)) -> dict:
    """Run the full cascading failure pipeline (flood -> reroute -> assets -> top 5)."""
    engine = _get_engine()
    roads = _load_roads_optional(db)
    result = engine.run_scenario(
        rain_mm_per_hr=req.rain_mm_per_hr,
        closed_segment_ids=req.closed_segment_ids,
        fault_asset_ids=req.fault_asset_ids,
        roads=roads,
        drain_capacity_mm_hr=req.drain_capacity_mm_hr,
        num_trips=req.num_trips,
    )
    return {
        **result,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/compare")
def compare_scenarios(req: ScenarioCompareRequest, db: Session = Depends(get_db)) -> dict:
    """Compare two scenarios (e.g. no-action vs junction diversion)."""
    engine = _get_engine()
    roads = _load_roads_optional(db)
    result = engine.compare_scenarios(
        baseline_kwargs={
            "rain_mm_per_hr": req.baseline.rain_mm_per_hr,
            "closed_segment_ids": req.baseline.closed_segment_ids,
            "fault_asset_ids": req.baseline.fault_asset_ids,
            "roads": roads,
            "drain_capacity_mm_hr": req.baseline.drain_capacity_mm_hr,
            "num_trips": req.baseline.num_trips,
        },
        intervention_kwargs={
            "rain_mm_per_hr": req.intervention.rain_mm_per_hr,
            "closed_segment_ids": req.intervention.closed_segment_ids,
            "fault_asset_ids": req.intervention.fault_asset_ids,
            "roads": roads,
            "drain_capacity_mm_hr": req.intervention.drain_capacity_mm_hr,
            "num_trips": req.intervention.num_trips,
        },
    )
    return {
        **result,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
