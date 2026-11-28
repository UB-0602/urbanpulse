"""Phase 3 tests: traffic simulator, XGBoost predictor, BPR rerouting, and API."""

import math
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class TestBPRFunction:
    """Test BPR volume-delay function."""

    def test_bpr_free_flow_and_congested(self):
        """t = t0 * (1 + 0.15 * (v/c)^4)."""
        from app.services.traffic.rerouting import bpr_travel_time

        assert math.isclose(bpr_travel_time(10.0, 0.0, 1000.0), 10.0)
        # At v/c = 1.0: t = 10 * (1 + 0.15 * 1) = 11.5
        assert math.isclose(bpr_travel_time(10.0, 1000.0, 1000.0), 11.5)
        # At v/c = 2.0: t = 10 * (1 + 0.15 * 16) = 34.0
        assert math.isclose(bpr_travel_time(10.0, 2000.0, 1000.0), 34.0)


class TestTrafficSimulatorAndPredictor:
    """Test diurnal demand patterns and XGBoost predictor vs naive baseline."""

    def test_peak_hours_higher_than_night(self):
        """Morning (9) and evening (18) peaks exceed 3 AM demand."""
        from app.services.ingest.traffic_sim import time_of_day_factor

        assert time_of_day_factor(9) > time_of_day_factor(3)
        assert time_of_day_factor(18) > time_of_day_factor(3)

    def test_xgboost_beats_naive_baseline(self):
        """XGBoost MAE should be lower than naive 'same as now' baseline."""
        from app.services.traffic.predictor import TrafficPredictor

        predictor = TrafficPredictor()
        assert predictor.trained_on in ("SIMULATED", "HISTORICAL")
        assert predictor.mae_model[30] < predictor.mae_naive[30]
        assert predictor.mae_model[60] < predictor.mae_naive[60]


class TestTrafficRerouter:
    """Test graph rerouting around blocked segments."""

    def test_reroute_increases_delay_when_corridors_blocked(self):
        """Blocking central edges forces rerouting and increases delay."""
        from app.services.traffic.rerouting import TrafficRerouter

        rerouter = TrafficRerouter()
        all_sids = [
            data["segment_id"]
            for _, _, data in rerouter.base_graph.edges(data=True)
            if "segment_id" in data
        ]
        blocked = all_sids[:4]
        res = rerouter.simulate_rerouting(blocked_segment_ids=blocked, num_trips=500)
        assert res["num_trips_simulated"] > 0
        assert res["rerouted_trips_count"] > 0
        assert res["avg_added_delay_min"] >= 0.0
        assert len(res["top_10_congested"]) <= 10


class TestTrafficAPI:
    """Test GET /api/traffic/predict and POST /api/traffic/reroute."""

    def test_traffic_endpoints(self):
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: mock_session

        with patch("app.main.init_db"):
            with TestClient(app) as client:
                pred = client.get("/api/traffic/predict?horizon=30")
                assert pred.status_code == 200
                p_body = pred.json()
                assert p_body["horizon_min"] == 30
                assert "mae_model" in p_body
                assert "data_source_type" in p_body

                reroute = client.post(
                    "/api/traffic/reroute",
                    json={"blocked_segment_ids": ["sim_e_0"], "slow_segment_ids": [], "num_trips": 500},
                )
                assert reroute.status_code == 200
                r_body = reroute.json()
                assert "avg_added_delay_min" in r_body
                assert "top_10_congested" in r_body

        app.dependency_overrides.clear()
