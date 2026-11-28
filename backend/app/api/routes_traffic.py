"""API routes for traffic prediction and graph rerouting simulation."""

import logging
from datetime import datetime, timezone
from functools import lru_cache

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.city import RoadSegment
from app.services.traffic.graph import load_road_graph
from app.services.traffic.predictor import TrafficPredictor
from app.services.traffic.rerouting import TrafficRerouter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/traffic", tags=["Traffic & Rerouting"])
MODEL_VERSION = "0.3.0"


@lru_cache(maxsize=1)
def _get_predictor() -> TrafficPredictor:
    return TrafficPredictor()


@lru_cache(maxsize=1)
def _get_rerouter() -> TrafficRerouter:
    return TrafficRerouter()


class RerouteRequest(BaseModel):
    """Request body for POST /api/traffic/reroute."""

    blocked_segment_ids: list[str] = Field(default_factory=list)
    slow_segment_ids: list[str] = Field(default_factory=list)
    num_trips: int = Field(default=800, ge=100, le=2500)


def _load_segments(db: Session) -> list[dict]:
    """Load road segments from DB, or fallback to road graph edges."""
    try:
        rows = db.query(RoadSegment).all()
        if rows:
            return [
                {
                    "segment_id": r.segment_id,
                    "name": r.name,
                    "road_type": r.road_type,
                    "lanes": r.lanes,
                }
                for r in rows
            ]
    except Exception as exc:
        logger.warning("DB query failed in traffic route (%s); using graph fallback.", exc)

    G = load_road_graph()
    seen: set[str] = set()
    segs = []
    for _, _, data in G.edges(data=True):
        sid = data.get("segment_id")
        if sid and sid not in seen:
            seen.add(sid)
            segs.append({
                "segment_id": sid,
                "name": data.get("name"),
                "road_type": data.get("road_type", "secondary"),
                "lanes": data.get("lanes", 2),
            })
    return segs


@router.get("/predict")
def predict_traffic(
    horizon: int = Query(default=30, description="Forecast horizon in minutes (30 or 60)"),
    hour: int = Query(default=9, ge=0, le=23),
    rain_mm_per_hr: float = Query(default=0.0, ge=0.0, le=200.0),
    db: Session = Depends(get_db),
) -> dict:
    """Predict segment congestion index (0-1) using XGBoost vs naive baseline."""
    segments = _load_segments(db)
    predictor = _get_predictor()
    result = predictor.predict_segments(
        segments=segments,
        horizon=horizon,
        hour=hour,
        rain_mm_per_hr=rain_mm_per_hr,
    )
    return {
        **result,
        "data_source_type": predictor.trained_on,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/reroute")
def simulate_reroute(req: RerouteRequest) -> dict:
    """Simulate OD trip rerouting and BPR congestion around blocked/slowed segments."""
    rerouter = _get_rerouter()
    result = rerouter.simulate_rerouting(
        blocked_segment_ids=req.blocked_segment_ids,
        slow_segment_ids=req.slow_segment_ids,
        num_trips=req.num_trips,
    )
    return {
        **result,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
