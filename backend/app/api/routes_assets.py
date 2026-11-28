"""API routes for infrastructure asset risk scores and fault injection."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.services.infra.asset_risk import sensor_simulator

router = APIRouter(prefix="/api/assets", tags=["Infrastructure Risk"])
MODEL_VERSION = "0.4.0"


class FaultToggleRequest(BaseModel):
    """Request body for toggling an asset fault."""

    active: bool = True


@router.get("/risk")
def get_assets_risk(
    rain_mm_per_hr: float = Query(default=0.0, ge=0.0, le=200.0),
    fault_asset_ids: Optional[str] = Query(
        default=None,
        description="Comma-separated asset IDs to simulate as faulted",
    ),
) -> dict:
    """Return risk scores (0-100), GeoJSON FeatureCollection, and sensor snapshots for all assets."""
    extra_faults = (
        {aid.strip() for aid in fault_asset_ids.split(",") if aid.strip()}
        if fault_asset_ids
        else set()
    )
    assets = sensor_simulator.evaluate_all_assets(
        rain_mm_per_hr=rain_mm_per_hr,
        fault_asset_ids=extra_faults,
    )

    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [a["lon"], a["lat"]]},
            "properties": {
                "asset_id": a["asset_id"],
                "name": a["name"],
                "asset_type": a["asset_type"],
                "age_years": a["age_years"],
                "capacity": a["capacity"],
                "last_maintenance_date": a["last_maintenance_date"],
                "load_pct": a["load_pct"],
                "risk_score": a["risk_score"],
                "risk_level": a["risk_level"],
                "confidence": a["confidence"],
                "has_fault": a["has_fault"],
                "is_anomaly": a["sensor"]["is_anomaly"] if a.get("sensor") else False,
                "water_level_cm": a["sensor"]["water_level_cm"] if a.get("sensor") else 0.0,
                "pump_current_a": a["sensor"]["pump_current_a"] if a.get("sensor") else 0.0,
                "vibration_mms": a["sensor"]["vibration_mms"] if a.get("sensor") else 0.0,
                "data_source": a["data_source"],
            },
        }
        for a in assets
    ]

    return {
        "assets": assets,
        "geojson": {"type": "FeatureCollection", "features": features},
        "summary": {
            "total": len(assets),
            "critical": sum(1 for a in assets if a["risk_level"] == "Critical"),
            "high": sum(1 for a in assets if a["risk_level"] == "High"),
            "anomalies": sum(1 for a in assets if a.get("sensor", {}).get("is_anomaly")),
        },
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/{asset_id}/fault")
def toggle_asset_fault(asset_id: str, req: FaultToggleRequest) -> dict:
    """Inject or clear a simulated fault on an infrastructure asset."""
    sensor_simulator.set_fault(asset_id, active=req.active)
    return {
        "asset_id": asset_id,
        "fault_active": req.active,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
