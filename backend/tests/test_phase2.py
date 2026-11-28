"""Phase 2 tests: SCS-CN runoff, D8 flow accumulation, flood risk, weather, and API."""

import math
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient


class TestSCSRunoff:
    """Test SCS Curve Number runoff calculation against hand-computed values."""

    def test_hand_computed_scs_runoff(self):
        """
        Hand-computed check for CN = 85, P = 60 mm:
            S = 25400 / 85 - 254 = 44.8235 mm
            Ia = 0.2 * S = 8.9647 mm
            Q = (60 - 8.9647)^2 / (60 - 8.9647 + 44.8235)
              = (51.0353)^2 / 95.8588 = 2604.601 / 95.8588 = 27.171 mm
        """
        from app.services.flood.runoff import scs_runoff_depth_mm

        q = scs_runoff_depth_mm(precip_mm=60.0, cn=85.0)
        assert math.isclose(q, 27.171, rel_tol=1e-3)

    def test_zero_runoff_below_initial_abstraction(self):
        """Rainfall below Ia (8.96 mm for CN=85) produces zero runoff."""
        from app.services.flood.runoff import scs_runoff_depth_mm

        assert scs_runoff_depth_mm(precip_mm=5.0, cn=85.0) == 0.0
        assert scs_runoff_depth_mm(precip_mm=0.0, cn=85.0) == 0.0

    def test_hourly_runoff_grid_monotone(self):
        """Hourly runoff increments should be non-negative and sum to cumulative Q."""
        from app.services.flood.runoff import compute_hourly_runoff_grid, scs_runoff_depth_mm

        cn_grid = np.full((4, 4), 90.0)
        rain = [20.0, 40.0, 60.0, 0.0, 0.0, 0.0]
        hourly = compute_hourly_runoff_grid(rain, cn_grid)
        assert len(hourly) == 6
        total = sum(float(h[0, 0]) for h in hourly)
        expected = scs_runoff_depth_mm(120.0, 90.0)
        assert math.isclose(total, expected, rel_tol=1e-4)


class TestFlowAccumulation:
    """Test D8 flow direction and accumulation."""

    def test_bowl_sink_accumulates_all_cells(self):
        """A 3x3 bowl with center lowest should route all 9 cells into center."""
        from app.services.flood.flow_accumulation import compute_d8_flow

        dem = np.array([
            [10.0, 10.0, 10.0],
            [10.0, 5.0, 10.0],
            [10.0, 10.0, 10.0],
        ])
        flow_dir, flow_acc, is_sink = compute_d8_flow(dem)
        assert is_sink[1, 1]
        assert flow_acc[1, 1] == 9.0


class TestFloodRisk:
    """Test road impact classification and FloodPredictor."""

    def test_classify_road_status_thresholds(self):
        """<10 passable, 10-30 slow, >30 blocked."""
        from app.services.flood.risk import classify_road_status

        assert classify_road_status(5.0) == ("passable", "Low")
        assert classify_road_status(15.0) == ("slow", "Medium")
        assert classify_road_status(25.0) == ("slow", "High")
        assert classify_road_status(35.0) == ("blocked", "Critical")

    def test_flood_predictor_output_bounds(self):
        """Predictor returns 6 hours, valid confidence [0, 1], and GeoJSON overlays."""
        from app.services.flood.risk import FloodPredictor
        from app.services.ingest.dem import DEMIngester

        bbox = (22.755, 22.710, 75.895, 75.845)
        dem = DEMIngester(bbox=bbox, cache_dir="/tmp/test_flood_dem")
        predictor = FloodPredictor(bbox=bbox, dem_ingester=dem)

        roads = [
            {
                "segment_id": "r1",
                "name": "Vijay Nagar Underpass",
                "road_type": "primary",
                "is_underpass": True,
                "coordinates": [[75.878, 22.738], [75.882, 22.738]],
            },
            {
                "segment_id": "r2",
                "name": "Highland Avenue",
                "road_type": "secondary",
                "is_underpass": False,
                "coordinates": [[75.847, 22.753], [75.852, 22.753]],
            },
        ]

        res = predictor.predict(
            rain_mm_per_hr=[60.0, 60.0, 40.0, 20.0, 10.0, 0.0],
            roads=roads,
            drain_capacity_mm_hr=20.0,
        )
        assert res["hours"] == 6
        assert len(res["hourly_road_impacts"]) == 6
        assert len(res["hourly_overlays"]) == 6
        for hour_impacts in res["hourly_road_impacts"]:
            for imp in hour_impacts:
                assert 0.0 <= imp["confidence"] <= 1.0
                assert imp["status"] in ("passable", "slow", "blocked")
                assert imp["risk_level"] in ("Low", "Medium", "High", "Critical")


class TestWeatherAndFloodAPI:
    """Test offline weather fallback and POST /api/flood/predict."""

    def test_weather_offline_fallback(self):
        """Offline forecast returns 6 values labeled SIMULATED."""
        from app.services.ingest.weather import WeatherIngester

        w = WeatherIngester()
        fc = w.get_forecast_6h(offline=True)
        assert len(fc["rain_mm_per_hr"]) == 6
        assert fc["data_source_type"] in ("SIMULATED", "HISTORICAL")

    def test_predict_flood_endpoint(self):
        """POST /api/flood/predict returns predictions and metadata."""
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        app.dependency_overrides[get_db] = lambda: mock_session

        with patch("app.main.init_db"):
            with TestClient(app) as client:
                resp = client.post(
                    "/api/flood/predict",
                    json={"rain_mm_per_hr": [60, 60, 40, 20, 10, 0], "offline": True},
                )
        app.dependency_overrides.clear()

        assert resp.status_code == 200
        body = resp.json()
        assert body["hours"] == 6
        assert "data_source_type" in body
        assert "generated_at" in body
        assert "model_version" in body
        assert len(body["hourly_overlays"]) == 6
