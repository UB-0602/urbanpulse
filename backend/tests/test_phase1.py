"""Phase 1 tests: configuration, models, and API endpoints."""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


class TestConfig:
    """Test configuration loading."""
    
    def test_config_loads(self):
        """Settings should instantiate with defaults."""
        from app.config import Settings
        s = Settings()
        assert s.postgres_db == "urbanpulse"
        assert s.data_mode == "simulated"
    
    def test_bbox_tuple(self):
        """bbox_tuple should return (north, south, east, west)."""
        from app.config import Settings
        s = Settings()
        n, s_val, e, w = s.bbox_tuple
        assert n > s_val  # north > south
        assert e > w      # east > west
        assert abs(n - 22.755) < 0.001
    
    def test_database_url_format(self):
        """Database URL should start with postgresql://."""
        from app.config import Settings
        s = Settings()
        assert s.database_url.startswith("postgresql://")
        assert "urbanpulse" in s.database_url


class TestModels:
    """Test SQLAlchemy and Pydantic models."""
    
    def test_road_segment_defaults(self):
        """RoadSegment should have correct defaults."""
        from app.models.city import RoadSegment
        assert RoadSegment.__tablename__ == "road_segments"
    
    def test_building_height_default(self):
        """Building default height should be 9.0m."""
        from app.models.city import Building
        # Check column default
        height_col = Building.__table__.columns["height_m"]
        assert height_col.default.arg == 9.0


class TestDEM:
    """Test DEM generation."""
    
    def test_simulated_dem_shape(self):
        """Simulated DEM should have reasonable dimensions."""
        from app.services.ingest.dem import DEMIngester
        dem_ingester = DEMIngester(
            bbox=(22.755, 22.710, 75.895, 75.845),
            cache_dir="/tmp/test_dem_cache",
        )
        dem = dem_ingester._generate_simulated_dem()
        assert dem.ndim == 2
        assert dem.shape[0] >= 50
        assert dem.shape[1] >= 50
        # Indore elevation range
        assert dem.min() >= 530
        assert dem.max() <= 570
    
    def test_elevation_at_points(self):
        """Should return elevation values for given points."""
        from app.services.ingest.dem import DEMIngester
        dem_ingester = DEMIngester(
            bbox=(22.755, 22.710, 75.895, 75.845),
            cache_dir="/tmp/test_dem_cache2",
        )
        dem_ingester._dem = dem_ingester._generate_simulated_dem()
        elevations = dem_ingester.get_elevation_at_points([
            (22.730, 75.870),
            (22.720, 75.860),
        ])
        assert len(elevations) == 2
        for e in elevations:
            assert 530 <= e <= 570


class TestAPI:
    """Test API endpoints."""
    
    @pytest.fixture
    def client(self):
        """Create a test client with mocked DB."""
        from app.db import get_db
        from app.main import app

        mock_session = MagicMock()
        mock_session.query.return_value.all.return_value = []
        mock_session.query.return_value.count.return_value = 0
        app.dependency_overrides[get_db] = lambda: mock_session

        with patch("app.main.init_db"):
            with TestClient(app) as client:
                yield client

        app.dependency_overrides.clear()
    
    def test_root(self, client):
        """Root should return service info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "urbanpulse"
        assert data["version"] == "0.1.0"
        assert data["status"] == "running"
    
    def test_health(self, client):
        """Health check should return healthy."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_city_endpoint_empty(self, client):
        """City endpoint should return empty collections when DB is empty."""
        response = client.get("/api/twin/city")
        assert response.status_code == 200
        data = response.json()
        assert "roads" in data
        assert "buildings" in data
        assert data["roads"]["type"] == "FeatureCollection"
        assert len(data["roads"]["features"]) == 0
    
    def test_stats_endpoint(self, client):
        """Stats endpoint should return counts."""
        response = client.get("/api/twin/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_roads" in data
        assert "bbox" in data
        assert data["total_roads"] == 0
    
    def test_openapi_docs(self, client):
        """OpenAPI docs should be accessible."""
        response = client.get("/docs")
        assert response.status_code == 200
