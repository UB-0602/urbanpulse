"""Phase 4 tests: infrastructure risk bounds, rolling z-score anomaly detection, and API."""

from unittest.mock import patch

from fastapi.testclient import TestClient


class TestAssetRiskScore:
    """Test asset risk score formula and [0, 100] bounds."""

    def test_risk_score_bounds_0_to_100(self):
        from app.services.infra.asset_risk import compute_asset_risk_score

        low_score, low_lvl, conf = compute_asset_risk_score(
            age_years=1.0,
            load_ratio=0.0,
            rain_mm_per_hr=0.0,
            last_maintenance_date="2026-11-01",
        )
        assert 0.0 <= low_score <= 100.0
        assert low_lvl in ("Low", "Medium", "High", "Critical")
        assert 0.0 <= conf <= 1.0

        high_score, high_lvl, _ = compute_asset_risk_score(
            age_years=60.0,
            load_ratio=1.5,
            rain_mm_per_hr=150.0,
            last_maintenance_date="2018-01-01",
            has_fault=True,
        )
        assert 0.0 <= high_score <= 100.0
        assert high_lvl == "Critical"


class TestRollingZScoreAnomaly:
    """Test rolling z-score anomaly detector (window=60, threshold=3)."""

    def test_normal_vs_spike_reading(self):
        from app.services.infra.asset_risk import rolling_zscore_anomaly

        baseline = [20.0 + (i % 3) * 0.5 for i in range(60)]
        is_anom_norm, z_norm = rolling_zscore_anomaly(baseline, 20.5, window=60, threshold=3.0)
        assert not is_anom_norm
        assert z_norm < 3.0

        is_anom_spike, z_spike = rolling_zscore_anomaly(baseline, 55.0, window=60, threshold=3.0)
        assert is_anom_spike
        assert z_spike > 3.0


class TestAssetRiskAPI:
    """Test GET /api/assets/risk and POST /api/assets/{id}/fault."""

    def test_asset_risk_and_fault_injection(self):
        with patch("app.main.init_db"):
            from app.main import app

            with TestClient(app) as client:
                res = client.get("/api/assets/risk?rain_mm_per_hr=60")
                assert res.status_code == 200
                body = res.json()
                assert body["summary"]["total"] >= 5
                assert body["data_source_type"] == "SIMULATED"
                for asset in body["assets"]:
                    assert 0.0 <= asset["risk_score"] <= 100.0

                fault_res = client.post("/api/assets/P3/fault", json={"active": True})
                assert fault_res.status_code == 200
                assert fault_res.json()["fault_active"] is True

                res_after = client.get("/api/assets/risk?rain_mm_per_hr=60")
                p3 = next(a for a in res_after.json()["assets"] if a["asset_id"] == "P3")
                assert p3["risk_level"] == "Critical"
                assert p3["sensor"]["is_anomaly"] is True

                # Clean up
                client.post("/api/assets/P3/fault", json={"active": False})
