"""API routes for flood prediction and weather forecast."""

import logging
from datetime import datetime, timezone
from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models.city import RoadSegment
from app.services.flood.risk import FloodPredictor
from app.services.ingest.weather import WeatherIngester

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/flood", tags=["Flood Prediction"])
MODEL_VERSION = "0.2.0"


class FloodPredictRequest(BaseModel):
    """Request body for POST /api/flood/predict."""

    rain_mm_per_hr: Optional[list[float]] = Field(
        default=None,
        description="Hourly rainfall intensities (mm/hr) for up to 6 hours.",
    )
    use_forecast: bool = Field(
        default=False,
        description="If true, fetch 6-hour forecast from Open-Meteo (or offline fallback).",
    )
    drain_capacity_mm_hr: float = Field(
        default=20.0,
        ge=0.0,
        le=200.0,
        description="Assumed storm drain capacity in mm/hr.",
    )
    offline: bool = Field(default=False, description="Force offline mode.")


@lru_cache(maxsize=1)
def _get_predictor() -> FloodPredictor:
    """Cache FloodPredictor instance so DEM/D8 derivatives are computed once."""
    return FloodPredictor(bbox=settings.bbox_tuple)


def _fallback_roads() -> list[dict]:
    """Generate lightweight fallback road segments if DB is empty."""
    north, south, east, west = settings.bbox_tuple
    lat_step = (north - south) / 10
    lon_step = (east - west) / 10
    roads = []
    idx = 0
    for i in range(1, 10):
        lat = south + i * lat_step
        roads.append({
            "segment_id": f"sim_h_{i}",
            "name": f"Simulated Corridor H{i}",
            "road_type": "primary" if i % 3 == 0 else "secondary",
            "is_underpass": i in (3, 6),
            "coordinates": [[west, lat], [east, lat]],
        })
        idx += 1
    for j in range(1, 10):
        lon = west + j * lon_step
        roads.append({
            "segment_id": f"sim_v_{j}",
            "name": f"Simulated Corridor V{j}",
            "road_type": "primary" if j % 3 == 0 else "residential",
            "is_underpass": j == 4,
            "coordinates": [[lon, south], [lon, north]],
        })
        idx += 1
    return roads


def _load_roads_for_flood(db: Session) -> tuple[list[dict], bool]:
    """Load road segments from DB or return simulated fallback roads."""
    try:
        rows = db.query(RoadSegment).all()
        if rows:
            roads = []
            for r in rows:
                geom = to_shape(r.geometry)
                roads.append({
                    "segment_id": r.segment_id,
                    "name": r.name,
                    "road_type": r.road_type,
                    "is_underpass": bool(r.is_underpass),
                    "coordinates": [list(pt) for pt in geom.coords],
                })
            return roads, False
    except Exception as exc:
        logger.warning("DB road query failed (%s); using fallback roads.", exc)
    return _fallback_roads(), True


@router.get("/weather")
def get_weather_forecast(offline: bool = False) -> dict:
    """Get 6-hour rainfall and wind forecast (LIVE or SIMULATED fallback)."""
    ingester = WeatherIngester()
    forecast = ingester.get_forecast_6h(offline=offline)
    return {
        **forecast,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/predict")
def predict_flood(
    req: FloodPredictRequest,
    db: Session = Depends(get_db),
) -> dict:
    """
    Predict 6-hour flood ponding depth, road impact, and overlay GeoJSON.

    Accepts either `rain_mm_per_hr` (list of 1-6 values) or `use_forecast=true`.
    """
    data_source_type = "SIMULATED"
    certainty = 0.85

    if req.use_forecast or req.rain_mm_per_hr is None:
        ingester = WeatherIngester()
        forecast = ingester.get_forecast_6h(offline=req.offline)
        rain = forecast["rain_mm_per_hr"]
        certainty = float(forecast.get("rainfall_certainty", 0.75))
        data_source_type = forecast.get("data_source_type", "SIMULATED")
    else:
        if not req.rain_mm_per_hr:
            raise HTTPException(
                status_code=400,
                detail={
                    "error_code": "INVALID_RAINFALL",
                    "message": "rain_mm_per_hr must contain at least 1 value.",
                    "details": {},
                },
            )
        rain = [max(0.0, float(v)) for v in req.rain_mm_per_hr[:6]]
        while len(rain) < 6:
            rain.append(rain[-1])
        data_source_type = "SIMULATED"

    roads, used_fallback = _load_roads_for_flood(db)
    if used_fallback and data_source_type == "LIVE":
        data_source_type = "SIMULATED"

    predictor = _get_predictor()
    prediction = predictor.predict(
        rain_mm_per_hr=rain,
        roads=roads,
        drain_capacity_mm_hr=req.drain_capacity_mm_hr,
        rainfall_certainty=certainty,
    )

    return {
        **prediction,
        "data_source_type": data_source_type,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
