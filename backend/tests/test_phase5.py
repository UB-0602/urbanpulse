"""Phase 5 integration tests: cascade engine, <3s latency, and scenario compare."""

import time
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class TestCascadeScenarioAPI:
    """Integration tests for POST /api/scenario/run and /api/scenario/compare."""

    def test_scenario_run_60mm_under_3_seconds(self):
        """POST /api/scenario/run with 60 mm/hr returns non-empty cascade chain in < 3s."""
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: mock_session

        with patch("app.main.init_db"):
            with TestClient(app) as client:
                # Warm up lru_cache singleton (simulates preloaded server)
                client.post("/api/scenario/run", json={"rain_mm_per_hr": [60] * 6})

                t0 = time.perf_counter()
                res = client.post(
                    "/api/scenario/run",
                    json={"rain_mm_per_hr": [60, 60, 60, 40, 20, 10]},
                )
                elapsed = time.perf_counter() - t0

        app.dependency_overrides.clear()

        assert res.status_code == 200
        assert elapsed < 3.0
        body = res.json()
        assert len(body["cascade_chain"]) >= 3
        assert len(body["top_5_risks"]) == 5
        assert len(body["hourly_timeline"]) == 6
        assert body["data_source_type"] == "SIMULATED"
        assert "generated_at" in body
        assert "model_version" in body

    def test_scenario_compare_returns_delta(self):
        """POST /api/scenario/compare compares baseline vs intervention."""
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: mock_session

        with patch("app.main.init_db"):
            with TestClient(app) as client:
                res = client.post(
                    "/api/scenario/compare",
                    json={
                        "baseline": {"rain_mm_per_hr": [60] * 6, "drain_capacity_mm_hr": 20.0},
                        "intervention": {
                            "rain_mm_per_hr": [60] * 6,
                            "closed_segment_ids": ["sim_e_0"],
                            "drain_capacity_mm_hr": 35.0,
                        },
                    },
                )

        app.dependency_overrides.clear()

        assert res.status_code == 200
        body = res.json()
        assert "baseline" in body
        assert "intervention" in body
        assert "delta" in body
        assert "extra_delay_min" in body["delta"]
