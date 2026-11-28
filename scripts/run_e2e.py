"""End-to-end verification script for UrbanPulse demo path (prints PASS/FAIL per step)."""

import argparse
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))


def _run_checks(client) -> list[tuple[str, bool, str]]:
    """Execute all demo-path API checks using a TestClient or httpx.Client."""
    results: list[tuple[str, bool, str]] = []

    def check(name: str, fn):
        try:
            detail = fn()
            results.append((name, True, detail))
        except Exception as exc:
            results.append((name, False, str(exc)))

    def step_health():
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["status"] == "healthy"
        c = client.get("/api/twin/city")
        assert c.status_code == 200 and "roads" in c.json()
        return "200 OK"

    def step_flood():
        r = client.post("/api/flood/predict", json={"rain_mm_per_hr": [60] * 6, "offline": True})
        assert r.status_code == 200
        body = r.json()
        assert body["hours"] == 6 and len(body["hourly_overlays"]) == 6
        return f"peak_hour={body['peak_hour']}, max_depth={body['summary']['max_depth_cm']}cm"

    def step_traffic():
        p = client.get("/api/traffic/predict?horizon=30")
        assert p.status_code == 200
        pb = p.json()
        assert pb["mae_model"] < pb["mae_naive"]
        rr = client.post("/api/traffic/reroute", json={"blocked_segment_ids": ["sim_e_0"], "num_trips": 500})
        assert rr.status_code == 200
        return f"MAE={pb['mae_model']} < naive {pb['mae_naive']}, delay=+{rr.json()['avg_added_delay_min']}m"

    def step_assets():
        r = client.get("/api/assets/risk?rain_mm_per_hr=60")
        assert r.status_code == 200
        assert r.json()["summary"]["total"] >= 5
        return f"assets={r.json()['summary']['total']}"

    def step_cascade():
        # Warm-up
        client.post("/api/scenario/run", json={"rain_mm_per_hr": [60] * 6})
        t0 = time.perf_counter()
        r = client.post("/api/scenario/run", json={"rain_mm_per_hr": [60] * 6})
        elapsed = time.perf_counter() - t0
        assert r.status_code == 200 and elapsed < 3.0
        cmp_r = client.post(
            "/api/scenario/compare",
            json={
                "baseline": {"rain_mm_per_hr": [60] * 6, "drain_capacity_mm_hr": 20.0},
                "intervention": {"rain_mm_per_hr": [60] * 6, "closed_segment_ids": ["sim_e_0"], "drain_capacity_mm_hr": 35.0},
            },
        )
        assert cmp_r.status_code == 200
        return f"elapsed={elapsed:.2f}s (<3s), chain={len(r.json()['cascade_chain'])} steps"

    def step_citizen():
        a = client.post("/api/alerts/generate", json={"ward": "Vijay Nagar", "language": "hi", "rain_mm_per_hr": 60})
        assert a.status_code == 200 and len(a.json()["message_hi"]) <= 280
        v = client.post("/api/verify", json={"text": "Bridge collapsed! Send ₹500 to relief@ybl"})
        assert v.status_code == 200 and v.json()["verdict"] == "LIKELY_FALSE"
        return f"alert={len(a.json()['message_hi'])} chars, verify={v.json()['verdict']}"

    check("1. Health & City Twin", step_health)
    check("2. Flood Prediction (60 mm/hr)", step_flood)
    check("3. Traffic XGBoost & Reroute", step_traffic)
    check("4. Infrastructure Asset Risk", step_assets)
    check("5. Cascade Run (<3s) & Compare", step_cascade)
    check("6. Citizen Hindi Alert & Rumor Verify", step_citizen)
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run UrbanPulse E2E demo checks.")
    parser.add_argument("--base-url", default=None, help="Live backend URL (e.g. http://localhost:8000)")
    args = parser.parse_args()

    if args.base_url:
        import httpx

        with httpx.Client(base_url=args.base_url, timeout=15.0) as client:
            results = _run_checks(client)
    else:
        from fastapi.testclient import TestClient
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: mock_session
        with patch("app.main.init_db"):
            with TestClient(app) as client:
                results = _run_checks(client)
        app.dependency_overrides.clear()

    passed = 0
    for name, ok, detail in results:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name} — {detail}")
        if ok:
            passed += 1

    print(f"\nSummary: {passed}/{len(results)} steps passed.")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
