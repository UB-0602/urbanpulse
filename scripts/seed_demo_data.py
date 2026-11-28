"""Seed demo data (DEM, road graph, weather cache) for offline UrbanPulse demos."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config import settings  # noqa: E402
from app.services.ingest.dem import DEMIngester  # noqa: E402
from app.services.ingest.weather import WeatherIngester  # noqa: E402
from app.services.traffic.graph import build_fallback_graph  # noqa: E402


def seed_all() -> dict:
    """Generate and cache DEM, slope, road graph, and weather forecast under data/cache/."""
    cache_dir = REPO_ROOT / "data" / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    # 1. Seed DEM & slope
    dem_ingester = DEMIngester(bbox=settings.bbox_tuple, cache_dir=str(cache_dir))
    dem_summary = dem_ingester.run()

    # 2. Seed NetworkX road graph
    import pickle

    graph = build_fallback_graph()
    with open(cache_dir / "road_graph.pkl", "wb") as f:
        pickle.dump(graph, f)

    # 3. Seed weather forecast cache
    weather = WeatherIngester()
    fc = weather.get_forecast_6h(offline=True)
    (cache_dir / "weather_forecast_6h.json").write_text(json.dumps(fc, indent=2), encoding="utf-8")

    return {
        "cache_dir": str(cache_dir),
        "dem": dem_summary,
        "graph_nodes": graph.number_of_nodes(),
        "graph_edges": graph.number_of_edges(),
        "weather_cached": True,
    }


if __name__ == "__main__":
    summary = seed_all()
    print("Seeded UrbanPulse demo data:", json.dumps(summary, indent=2, default=str))
