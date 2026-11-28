"""Telegram bot integration for citizen flood alerts (optional token)."""

import logging
from typing import Optional

import httpx

from app.config import settings
from app.services.alerts.generator import generate_citizen_alerts

logger = logging.getLogger(__name__)


def send_telegram_alert(
    message: str,
    chat_id: Optional[str] = None,
    bot_token: Optional[str] = None,
) -> dict:
    """
    Send a Telegram message via Bot API if token & chat_id are configured;
    otherwise simulate delivery for offline demo mode.
    """
    token = bot_token or settings.telegram_bot_token
    target_chat = chat_id or settings.telegram_chat_id

    if not token or not target_chat:
        logger.info("Telegram token/chat_id not configured; simulating alert delivery.")
        return {
            "delivered": True,
            "mode": "SIMULATED",
            "chat_id": target_chat or "demo_citizen_channel",
            "message": message,
        }

    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url, json={"chat_id": target_chat, "text": message})
            resp.raise_for_status()
        return {
            "delivered": True,
            "mode": "LIVE",
            "chat_id": target_chat,
            "message": message,
        }
    except Exception as exc:
        logger.warning("Telegram send failed (%s); returning simulated fallback.", exc)
        return {
            "delivered": False,
            "mode": "SIMULATED",
            "error": str(exc),
            "message": message,
        }


def handle_bot_command(command: str, ward: str = "Vijay Nagar", language: str = "hi") -> str:
    """Handle /start or /alert command logic for python-telegram-bot webhook/polling."""
    if command.strip().startswith("/start"):
        if language == "en":
            return (
                "🙏 Welcome to UrbanPulse Indore! Choose language (Hindi/English) "
                "and share your ward (e.g. Vijay Nagar, Rajwada) for flood & safer route alerts."
            )
        return (
            "🙏 UrbanPulse इंदौर में स्वागत है! भाषा चुनें (Hindi/English) "
            "और बाढ़ व सुरक्षित मार्ग अलर्ट के लिए अपना वार्ड (जैसे Vijay Nagar, Rajwada) भेजें।"
        )

    alert = generate_citizen_alerts(ward=ward, language=language)
    return alert["message"]
