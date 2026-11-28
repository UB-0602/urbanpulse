"""Graph-based traffic rerouting and BPR congestion simulation."""

import logging
from typing import Optional

import networkx as nx
import numpy as np

from app.services.traffic.graph import load_road_graph

logger = logging.getLogger(__name__)


def bpr_travel_time(t0_min: float, volume: float, capacity: float) -> float:
    """
    Bureau of Public Roads (BPR) volume-delay function:
        t = t0 * (1 + 0.15 * (v / c)^4)

    Args:
        t0_min: Free-flow travel time in minutes.
        volume: Assigned traffic volume (vehicles/hr).
        capacity: Segment capacity (vehicles/hr).

    Returns:
        Congested travel time in minutes.
    """
    cap = max(1.0, float(capacity))
    vc = max(0.0, float(volume)) / cap
    return float(t0_min) * (1.0 + 0.15 * (vc ** 4))


class TrafficRerouter:
    """Simulates shortest-path rerouting of OD trips when segments are blocked or slowed."""

    def __init__(self, graph: Optional[nx.DiGraph] = None):
        self.base_graph = graph or load_road_graph()

    def _sample_od_pairs(self, nodes: list, num_trips: int, seed: int = 42) -> list[tuple]:
        """Sample synthetic origin-destination node pairs."""
        if len(nodes) < 2:
            return []
        rng = np.random.default_rng(seed)
        idx_o = rng.integers(0, len(nodes), size=num_trips)
        idx_d = rng.integers(0, len(nodes), size=num_trips)
        pairs = []
        for o, d in zip(idx_o, idx_d):
            if o != d:
                pairs.append((nodes[int(o)], nodes[int(d)]))
        return pairs

    def simulate_rerouting(
        self,
        blocked_segment_ids: set[str] | list[str] | None = None,
        slow_segment_ids: set[str] | list[str] | None = None,
        num_trips: int = 800,
    ) -> dict:
        """
        Compare baseline vs disrupted shortest-path trip assignment using BPR travel times.

        Args:
            blocked_segment_ids: Segment IDs impassable (removed from routing).
            slow_segment_ids: Segment IDs slowed by waterlogging (2.5x base travel time).
            num_trips: Number of synthetic OD trips (500-2000 recommended).

        Returns:
            Dict with before/after per-segment metrics, top_10_congested, and avg_added_delay_min.
        """
        blocked = set(blocked_segment_ids or [])
        slow = set(slow_segment_ids or [])
        n_trips = max(100, min(2500, int(num_trips)))

        nodes = list(self.base_graph.nodes())
        od_pairs = self._sample_od_pairs(nodes, n_trips)

        # Build baseline & disrupted graphs
        g_before = self.base_graph.copy()
        g_after = self.base_graph.copy()

        edges_to_remove = []
        for u, v, data in g_after.edges(data=True):
            sid = data.get("segment_id")
            if sid in blocked:
                edges_to_remove.append((u, v))
            elif sid in slow:
                data["travel_time_min"] = float(data.get("travel_time_min", 1.0)) * 2.5

        for u, v in edges_to_remove:
            g_after.remove_edge(u, v)

        # Assign trips (each synthetic trip represents ~4 veh/hr equivalent demand)
        veh_per_trip = 4.0
        vol_before: dict[str, float] = {}
        vol_after: dict[str, float] = {}
        trip_times_before: list[float] = []
        trip_times_after: list[float] = []
        rerouted_trips = 0

        for o, d in od_pairs:
            try:
                path_b = nx.shortest_path(g_before, o, d, weight="travel_time_min")
                t_b = nx.path_weight(g_before, path_b, weight="travel_time_min")
            except (nx.NetworkXNoPath, nx.NodeNotFound):
                continue

            segs_b = [g_before[u][v].get("segment_id") for u, v in zip(path_b[:-1], path_b[1:])]
            for sid in segs_b:
                if sid:
                    vol_before[sid] = vol_before.get(sid, 0.0) + veh_per_trip
            trip_times_before.append(t_b)

            try:
                path_a = nx.shortest_path(g_after, o, d, weight="travel_time_min")
                t_a = nx.path_weight(g_after, path_a, weight="travel_time_min")
                segs_a = [g_after[u][v].get("segment_id") for u, v in zip(path_a[:-1], path_a[1:])]
                if segs_a != segs_b:
                    rerouted_trips += 1
                for sid in segs_a:
                    if sid:
                        vol_after[sid] = vol_after.get(sid, 0.0) + veh_per_trip
                trip_times_after.append(t_a)
            except (nx.NetworkXNoPath, nx.NodeNotFound):
                # Unreachable destination adds heavy detour penalty
                trip_times_after.append(t_b + 15.0)
                rerouted_trips += 1

        # Evaluate BPR per segment
        segments_report = []
        seen_sids: set[str] = set()

        for _, _, data in self.base_graph.edges(data=True):
            sid = data.get("segment_id")
            if not sid or sid in seen_sids:
                continue
            seen_sids.add(sid)

            t0 = float(data.get("travel_time_min", 1.0))
            cap = float(data.get("capacity", 1000.0))
            vb = vol_before.get(sid, 0.0)
            va = vol_after.get(sid, 0.0)

            vc_before = vb / cap
            vc_after = va / cap
            tb = bpr_travel_time(t0, vb, cap)
            ta = bpr_travel_time(t0, va, cap)

            segments_report.append({
                "segment_id": sid,
                "name": data.get("name"),
                "road_type": data.get("road_type", "secondary"),
                "is_blocked": sid in blocked,
                "is_slow": sid in slow,
                "vc_before": round(vc_before, 3),
                "vc_after": round(vc_after, 3),
                "travel_time_before_min": round(tb, 2),
                "travel_time_after_min": round(ta, 2),
                "newly_congested": vc_after > 0.9 and vc_before <= 0.9,
                "is_congested": vc_after > 0.9,
            })

        # Top 10 newly congested (or highest v/c increase) segments
        top_10 = sorted(
            [s for s in segments_report if not s["is_blocked"]],
            key=lambda s: (s["newly_congested"], s["vc_after"] - s["vc_before"], s["vc_after"]),
            reverse=True,
        )[:10]

        avg_before = float(np.mean(trip_times_before)) if trip_times_before else 0.0
        avg_after = float(np.mean(trip_times_after)) if trip_times_after else 0.0
        # Include BPR congestion penalty in average added delay
        bpr_extra = float(
            np.mean([max(0.0, s["travel_time_after_min"] - s["travel_time_before_min"]) for s in segments_report])
        ) if segments_report else 0.0
        avg_added_delay = round(max(0.0, (avg_after - avg_before) + bpr_extra * 2.5), 2)

        return {
            "num_trips_simulated": len(trip_times_before),
            "rerouted_trips_count": rerouted_trips,
            "avg_added_delay_min": avg_added_delay,
            "congested_segments_count": sum(1 for s in segments_report if s["is_congested"]),
            "newly_congested_count": sum(1 for s in segments_report if s["newly_congested"]),
            "top_10_congested": top_10,
            "segments": segments_report,
        }
