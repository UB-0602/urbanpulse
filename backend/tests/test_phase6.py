"""Phase 6 tests: Hindi alert templates, safer route, rumor/scam rules, and 30-message verify_set."""

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


class TestHindiAlerts:
    """Test Hindi template length (<280 chars) and emoji severity prefix."""

    def test_hindi_alert_under_280_chars_with_emoji(self):
        from app.services.alerts.generator import generate_citizen_alerts

        alert = generate_citizen_alerts(ward="Vijay Nagar", language="hi", rain_mm_per_hr=60.0)
        msg = alert["message_hi"]
        assert len(msg) <= 280
        assert msg[0] in ("🟢", "🟡", "🟠", "🔴")
        assert len(alert["safer_route"]) > 0


class TestRumorAndScamVerify:
    """Test rumor rules and 30-message verify_set accuracy (>=85%, 0 scams labeled LOOKS_GENUINE)."""

    def test_verify_set_30_messages_accuracy_and_zero_scam_false_negatives(self):
        from app.services.verify.rumor_check import verify_message

        data_path = Path(__file__).parent / "data" / "verify_set.json"
        items = json.loads(data_path.read_text(encoding="utf-8"))
        assert len(items) == 30

        correct = 0
        scams_labeled_genuine = 0

        for item in items:
            res = verify_message(
                item["text"],
                twin_state={"blocked_roads": 2, "bridge_collapsed": False, "dam_gates_opened": False},
            )
            verdict = res["verdict"]
            if item["is_scam"] and verdict == "LOOKS_GENUINE":
                scams_labeled_genuine += 1
            if verdict == item["expected"]:
                correct += 1

        accuracy = correct / len(items)
        assert scams_labeled_genuine == 0
        assert accuracy >= 0.85


class TestAlertsAndVerifyAPI:
    """Test /api/alerts/generate, /api/alerts/send, and /api/verify."""

    def test_alerts_and_verify_endpoints(self):
        with patch("app.main.init_db"):
            from app.main import app

            with TestClient(app) as client:
                gen = client.post(
                    "/api/alerts/generate",
                    json={"ward": "Vijay Nagar", "language": "hi", "rain_mm_per_hr": 60.0},
                )
                assert gen.status_code == 200
                g_body = gen.json()
                assert len(g_body["message_hi"]) <= 280

                ver = client.post(
                    "/api/verify",
                    json={"text": "Bridge collapsed near Vijay Nagar! Send ₹500 to relief@ybl"},
                )
                assert ver.status_code == 200
                v_body = ver.json()
                assert v_body["verdict"] == "LIKELY_FALSE"
                assert len(v_body["reasons"]) >= 1
