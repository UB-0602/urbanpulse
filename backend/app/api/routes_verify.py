"""API route for rumor and scam verification (POST /api/verify)."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.verify.rumor_check import verify_message

router = APIRouter(prefix="/api/verify", tags=["Rumor & Scam Check"])
MODEL_VERSION = "0.6.0"


class VerifyRequest(BaseModel):
    """Request body for POST /api/verify."""

    text: str = Field(min_length=1, max_length=2000)
    blocked_roads: int = Field(default=0, ge=0)


@router.post("")
def verify_rumor(req: VerifyRequest) -> dict:
    """Check a message for OTP/UPI scams, look-alike domains, and twin-state rumors."""
    result = verify_message(
        text=req.text,
        twin_state={
            "blocked_roads": req.blocked_roads,
            "bridge_collapsed": False,
            "dam_gates_opened": False,
        },
    )
    return {
        **result,
        "data_source_type": "SIMULATED",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
