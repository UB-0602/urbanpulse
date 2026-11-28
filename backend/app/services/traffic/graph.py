"""Road network graph loader and capacity helpers."""

import logging
import pickle
from pathlib import Path
from typing import Optional

import networkx as nx

from app.config import settings
from app.services.ingest.traffic_sim import BASE_CAPACITY_PER_LANE

logger = logging.getLogger(__name__)


def build_fallback_graph() -> nx.DiGraph:
    """Build a lightweight 8x8 grid DiGraph for Indore bbox when no cached graph exists."""
    north, south, east, west = settings.bbox_tuple
    n = 8
    lat_step = (north - south) / (n - 1)
    lon_step = (east - west) / (n - 1)

    G = nx.DiGraph()
    seg_idx = 0

    for r in range(n):
        for c in range(n):
            u = (round(west + c * lon_step, 6), round(south + r * lat_step, 6))
            if c + 1 < n:
                v = (round(west + (c + 1) * lon_step, 6), round(south + r * lat_step, 6))
                rt = "primary" if r % 3 == 0 else "secondary"
                lanes = 4 if rt == "primary" else 2
                speed = 50.0 if rt == "primary" else 35.0
                length_m = lon_step * 111320.0 * 0.92
                t0 = (length_m / 1000.0) / speed * 60.0
                cap = BASE_CAPACITY_PER_LANE.get(rt, 600.0) * lanes
                attrs = {
                    "segment_id": f"sim_e_{seg_idx}",
                    "name": f"Corridor H{r}-{c}",
                    "road_type": rt,
                    "lanes": lanes,
                    "speed_limit_kmh": speed,
                    "length_m": length_m,
                    "travel_time_min": t0,
                    "capacity": cap,
                    "is_underpass": (r == 2 and c in (2, 3)),
                }
                G.add_edge(u, v, **attrs)
                G.add_edge(v, u, **{**attrs, "segment_id": f"sim_e_{seg_idx}_rev"})
                seg_idx += 1

            if r + 1 < n:
                v = (round(west + c * lon_step, 6), round(south + (r + 1) * lat_step, 6))
                rt = "primary" if c % 3 == 0 else "tertiary"
                lanes = 4 if rt == "primary" else 2
                speed = 50.0 if rt == "primary" else 30.0
                length_m = lat_step * 111320.0
                t0 = (length_m / 1000.0) / speed * 60.0
                cap = BASE_CAPACITY_PER_LANE.get(rt, 600.0) * lanes
                attrs = {
                    "segment_id": f"sim_e_{seg_idx}",
                    "name": f"Corridor V{c}-{r}",
                    "road_type": rt,
                    "lanes": lanes,
                    "speed_limit_kmh": speed,
                    "length_m": length_m,
                    "travel_time_min": t0,
                    "capacity": cap,
                    "is_underpass": (c == 4 and r == 3),
                }
                G.add_edge(u, v, **attrs)
                G.add_edge(v, u, **{**attrs, "segment_id": f"sim_e_{seg_idx}_rev"})
                seg_idx += 1

    return G


def load_road_graph(cache_path: Optional[Path] = None) -> nx.DiGraph:
    """Load persisted NetworkX road graph or build a fallback grid graph."""
    candidates = [
        cache_path,
        Path("/app/data/cache/road_graph.pkl"),
        Path(__file__).resolve().parents[4] / "data" / "cache" / "road_graph.pkl",
    ]
    for path in candidates:
        if path and path.exists():
            try:
                with open(path, "rb") as f:
                    G: nx.DiGraph = pickle.load(f)
                if G.number_of_edges() > 0:
                    # Ensure capacity is populated on all edges
                    for _, _, data in G.edges(data=True):
                        if "capacity" not in data:
                            rt = str(data.get("road_type", "residential"))
                            lanes = max(1, int(data.get("lanes", 2) or 2))
                            data["capacity"] = BASE_CAPACITY_PER_LANE.get(rt, 500.0) * lanes
                    return G
            except Exception as exc:
                logger.warning("Failed to load road graph from %s: %s", path, exc)

    return build_fallback_graph()
