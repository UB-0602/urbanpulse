"""API routes for citizen alerts (Hindi/English) and Telegram dispatch."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.alerts.generator import generate_citizen_alerts
from app.services.alerts.telegram_bot import send_telegram_alert

router = APIRouter(prefix="/api/alerts", tags=["Citizen Alerts"])
MODEL_VERSION = "0.6.0"


class AlertGenerateRequest(BaseModel):
    """Request body for generating citizen flood & safer-route alerts."""

    ward: str = Field(default="Vijay Nagar")
    language: str = Field(default="hi", pattern="^(hi|en)$")
    rain_mm_per_hr: float = Field(default=60.0, ge=0.0, le=200.0)
    blocked_segment_ids: list[str] = Field(default_factory=list)


class AlertSendRequest(BaseModel):
    """Request body for sending a Telegram alert."""

    message: str
    chat_id: Optional[str] = None


@router.post("/generate")
def generate_alert(req: AlertGenerateRequest) -> dict:
    """Generate a Hindi/English flood alert (<280 chars) and safer route."""
    alert = generate_citizen_alerts(
        ward=req.ward,
        language=req.language,
        rain_mm_per_hr=req.rain_mm_per_hr,
        blocked_segment_ids=req.blocked_segment_ids,
    )
    return {
        **alert,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/send")
def send_alert(req: AlertSendRequest) -> dict:
    """Dispatch an alert via Telegram Bot API (or simulated fallback)."""
    res = send_telegram_alert(message=req.message, chat_id=req.chat_id)
    return {
        **res,
        "data_source_type": res.get("mode", "SIMULATED"),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
