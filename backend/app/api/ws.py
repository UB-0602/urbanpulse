"""WebSocket endpoints for live simulated sensor streams (every 5s) and alerts."""

import asyncio
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings
from app.services.infra.asset_risk import sensor_simulator

logger = logging.getLogger(__name__)

router = APIRouter(tags=["WebSocket Streams"])


def _publish_to_redis_if_available(channel: str, payload: dict) -> None:
    """Best-effort publish to Redis pub/sub without blocking offline mode."""
    try:
        import redis

        if settings.redis_url:
            client = redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        else:
            client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                socket_connect_timeout=0.5,
            )
        client.publish(channel, json.dumps(payload))
    except Exception:
        # Redis is optional during unit tests / offline mode
        pass


@router.websocket("/ws/sensors")
async def websocket_sensors(websocket: WebSocket) -> None:
    """Stream simulated sensor readings and anomaly flags every 5 seconds."""
    await websocket.accept()
    try:
        while True:
            readings = sensor_simulator.step_sensors(rain_mm_per_hr=0.0)
            payload = {
                "type": "sensor_tick",
                "readings": readings,
                "data_source_type": "SIMULATED",
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            _publish_to_redis_if_available("urbanpulse:sensors", payload)
            await websocket.send_json(payload)
            await asyncio.sleep(5.0)
    except WebSocketDisconnect:
        logger.info("Sensor WebSocket client disconnected")
