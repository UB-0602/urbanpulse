"""Cascading-failure engine: rainfall -> flood -> rerouting -> congestion -> asset overload."""

import logging
import time
from typing import Optional

from app.config import settings
from app.services.flood.risk import FloodPredictor
from app.services.infra.asset_risk import SensorStreamSimulator, sensor_simulator
from app.services.ingest.assets import get_asset_registry
from app.services.traffic.rerouting import TrafficRerouter

logger = logging.getLogger(__name__)


class CascadeEngine:
    """Orchestrates end-to-end cascading failure simulation in < 3 seconds."""

    def __init__(
        self,
        flood_predictor: Optional[FloodPredictor] = None,
        rerouter: Optional[TrafficRerouter] = None,
        simulator: Optional[SensorStreamSimulator] = None,
    ):
        self.flood_predictor = flood_predictor or FloodPredictor(bbox=settings.bbox_tuple)
        self.rerouter = rerouter or TrafficRerouter()
        self.simulator = simulator or sensor_simulator

    def _build_default_roads_from_graph(self) -> list[dict]:
        """Extract unique road segments with coordinates from the preloaded road graph."""
        roads = []
        seen: set[str] = set()
        for u, v, data in self.rerouter.base_graph.edges(data=True):
            sid = data.get("segment_id")
            if not sid or sid in seen:
                continue
            seen.add(sid)
            roads.append({
                "segment_id": sid,
                "name": data.get("name") or sid,
                "road_type": data.get("road_type", "secondary"),
                "is_underpass": bool(data.get("is_underpass", False)),
                "coordinates": [[u[0], u[1]], [v[0], v[1]]],
            })
        return roads

    def run_scenario(
        self,
        rain_mm_per_hr: list[float],
        closed_segment_ids: Optional[list[str]] = None,
        fault_asset_ids: Optional[list[str]] = None,
        roads: Optional[list[dict]] = None,
        drain_capacity_mm_hr: float = 20.0,
        num_trips: int = 800,
    ) -> dict:
        """
        Execute full cascading failure pipeline:
            1. Flood prediction (6h)
            2. Blocked/slow + manual closed segments -> OD rerouting & BPR congestion
            3. Asset load & risk score update
            4. Ranked Top 5 risks + cascade chain + 6-hour timeline
        """
        t_start = time.perf_counter()

        rain = [max(0.0, float(v)) for v in (rain_mm_per_hr or [60.0] * 6)[:6]]
        while len(rain) < 6:
            rain.append(rain[-1])

        road_list = roads if roads else self._build_default_roads_from_graph()
        closed_set = set(closed_segment_ids or [])
        fault_set = set(fault_asset_ids or [])

        # 1. Flood module
        flood_res = self.flood_predictor.predict(
            rain_mm_per_hr=rain,
            roads=road_list,
            drain_capacity_mm_hr=drain_capacity_mm_hr,
        )
        peak_h = flood_res["peak_hour"]
        peak_impacts = flood_res["hourly_road_impacts"][peak_h] if flood_res["hourly_road_impacts"] else []

        flood_blocked = [r["segment_id"] for r in peak_impacts if r["status"] == "blocked"]
        flood_slow = [r["segment_id"] for r in peak_impacts if r["status"] == "slow"]
        all_blocked = list(set(flood_blocked) | closed_set)

        # 2. Rerouting & BPR congestion module
        reroute_res = self.rerouter.simulate_rerouting(
            blocked_segment_ids=all_blocked,
            slow_segment_ids=flood_slow,
            num_trips=num_trips,
        )

        # 3. Asset load update & risk scoring
        peak_rain = max(rain)
        flood_severity = min(1.0, len(all_blocked) / max(1, len(road_list) * 0.15))
        traffic_severity = min(1.0, reroute_res["congested_segments_count"] / max(1, len(road_list) * 0.25))

        asset_loads: dict[str, float] = {}
        for asset in get_asset_registry():
            aid = asset["asset_id"]
            atype = asset["asset_type"]
            if atype in ("pump", "drain", "underpass"):
                load = min(1.0, 0.30 + 0.45 * (peak_rain / 100.0) + 0.30 * flood_severity)
            else:
                load = min(1.0, 0.20 + 0.30 * (peak_rain / 100.0) + 0.45 * traffic_severity)
            asset_loads[aid] = load

        assets_eval = self.simulator.evaluate_all_assets(
            rain_mm_per_hr=peak_rain,
            asset_loads=asset_loads,
            fault_asset_ids=fault_set,
        )

        # 4. Build 6-hour timeline
        hourly_timeline = []
        for h in range(len(rain)):
            h_impacts = flood_res["hourly_road_impacts"][h]
            h_blocked = sum(1 for r in h_impacts if r["status"] == "blocked") + len(closed_set)
            h_slow = sum(1 for r in h_impacts if r["status"] == "slow")
            h_max_d = round(max((r["depth_cm"] for r in h_impacts), default=0.0), 1)
            scale = (h_blocked + 0.5 * h_slow) / max(1, len(all_blocked) + 0.5 * len(flood_slow))
            hourly_timeline.append({
                "hour": h + 1,
                "rain_mm_per_hr": rain[h],
                "blocked_roads": h_blocked,
                "slow_roads": h_slow,
                "max_depth_cm": h_max_d,
                "congested_segments": int(round(reroute_res["congested_segments_count"] * min(1.2, scale))),
                "added_delay_min": round(reroute_res["avg_added_delay_min"] * min(1.2, scale), 2),
            })

        # 5. Build cascade chain
        cascade_chain = self._build_cascade_chain(
            peak_rain, peak_impacts, closed_set, reroute_res, assets_eval
        )

        # 6. Build Top 5 ranked risks with suggested actions
        top_5_risks = self._build_top_5_risks(peak_impacts, reroute_res, assets_eval)

        elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
        assets_at_risk = sum(1 for a in assets_eval if a["risk_level"] in ("High", "Critical"))

        return {
            "kpis": {
                "roads_blocked": len(all_blocked),
                "roads_slow": len(flood_slow),
                "extra_delay_min": reroute_res["avg_added_delay_min"],
                "rerouted_trips": reroute_res["rerouted_trips_count"],
                "congested_segments": reroute_res["congested_segments_count"],
                "assets_at_risk": assets_at_risk,
                "elapsed_ms": elapsed_ms,
            },
            "cascade_chain": cascade_chain,
            "top_5_risks": top_5_risks,
            "hourly_timeline": hourly_timeline,
            "flood": flood_res,
            "traffic": reroute_res,
            "assets": {
                "assets": assets_eval,
                "geojson": {
                    "type": "FeatureCollection",
                    "features": [
                        {
                            "type": "Feature",
                            "geometry": {"type": "Point", "coordinates": [a["lon"], a["lat"]]},
                            "properties": {
                                "asset_id": a["asset_id"],
                                "name": a["name"],
                                "asset_type": a["asset_type"],
                                "age_years": a["age_years"],
                                "load_pct": a["load_pct"],
                                "risk_score": a["risk_score"],
                                "risk_level": a["risk_level"],
                                "confidence": a["confidence"],
                                "has_fault": a["has_fault"],
                                "is_anomaly": a["sensor"]["is_anomaly"] if a.get("sensor") else False,
                                "water_level_cm": a["sensor"]["water_level_cm"] if a.get("sensor") else 0.0,
                                "pump_current_a": a["sensor"]["pump_current_a"] if a.get("sensor") else 0.0,
                            },
                        }
                        for a in assets_eval
                    ],
                },
                "summary": {
                    "total": len(assets_eval),
                    "critical": sum(1 for a in assets_eval if a["risk_level"] == "Critical"),
                    "high": sum(1 for a in assets_eval if a["risk_level"] == "High"),
                    "anomalies": sum(1 for a in assets_eval if a.get("sensor", {}).get("is_anomaly")),
                },
            },
        }

    @staticmethod
    def _build_cascade_chain(
        peak_rain: float,
        peak_impacts: list[dict],
        closed_set: set[str],
        reroute_res: dict,
        assets_eval: list[dict],
    ) -> list[dict]:
        """Construct human-readable causal cascade chain."""
        chain = []
        step = 1

        chain.append({
            "step": step,
            "category": "weather",
            "event": f"Heavy rainfall reaches {peak_rain:.0f} mm/hr across Vijay Nagar / Rajwada",
        })
        step += 1

        blocked_roads = sorted(
            [r for r in peak_impacts if r["status"] == "blocked"],
            key=lambda r: r["depth_cm"],
            reverse=True,
        )
        if blocked_roads:
            top_b = blocked_roads[0]
            chain.append({
                "step": step,
                "category": "flood",
                "event": f"{top_b.get('name') or top_b['segment_id']} floods ({top_b['depth_cm']} cm) — {len(blocked_roads)} segments blocked",
            })
            step += 1
        elif closed_set:
            chain.append({
                "step": step,
                "category": "traffic",
                "event": f"{len(closed_set)} road corridor(s) manually closed for diversion",
            })
            step += 1

        chain.append({
            "step": step,
            "category": "reroute",
            "event": f"{reroute_res['rerouted_trips_count']:,} trips reroute onto alternate corridors (+{reroute_res['avg_added_delay_min']} min avg delay)",
        })
        step += 1

        if reroute_res["top_10_congested"]:
            top_c = reroute_res["top_10_congested"][0]
            chain.append({
                "step": step,
                "category": "congestion",
                "event": f"{top_c.get('name') or top_c['segment_id']} spikes to v/c {top_c['vc_after']:.2f}",
            })
            step += 1

        if assets_eval:
            top_a = assets_eval[0]
            chain.append({
                "step": step,
                "category": "infrastructure",
                "event": f"{top_a['name']} load {top_a['load_pct']:.0f}% (risk {top_a['risk_score']}/100, {top_a['risk_level']})",
            })

        return chain

    @staticmethod
    def _build_top_5_risks(
        peak_impacts: list[dict],
        reroute_res: dict,
        assets_eval: list[dict],
    ) -> list[dict]:
        """Rank Top 5 risk spots across flood, traffic, and assets with suggested actions."""
        candidates = []

        for a in assets_eval[:4]:
            action = (
                "Dispatch emergency pump crew & backup generator"
                if a["asset_type"] in ("pump", "drain")
                else "Send structural/electrical inspection crew"
            )
            candidates.append({
                "id": a["asset_id"],
                "title": a["name"],
                "category": a["asset_type"],
                "risk_score": a["risk_score"],
                "risk_level": a["risk_level"],
                "confidence": a["confidence"],
                "detail": f"Load {a['load_pct']:.0f}% | Age {a['age_years']:.0f}y",
                "suggested_action": action,
            })

        for r in sorted(peak_impacts, key=lambda x: x["depth_cm"], reverse=True)[:3]:
            if r["status"] == "passable":
                continue
            score = min(99.0, 45.0 + r["depth_cm"] * 1.1)
            candidates.append({
                "id": r["segment_id"],
                "title": r.get("name") or r["segment_id"],
                "category": "flooded_road",
                "risk_score": round(score, 1),
                "risk_level": r["risk_level"],
                "confidence": r["confidence"],
                "detail": f"Water depth {r['depth_cm']} cm ({r['status']})",
                "suggested_action": "Barricade underpass/road & deploy mobile dewatering pump",
            })

        for t in reroute_res.get("top_10_congested", [])[:3]:
            score = min(95.0, t["vc_after"] * 65.0)
            lvl = "Critical" if t["vc_after"] > 1.2 else ("High" if t["vc_after"] > 0.9 else "Medium")
            candidates.append({
                "id": t["segment_id"],
                "title": t.get("name") or t["segment_id"],
                "category": "congestion",
                "risk_score": round(score, 1),
                "risk_level": lvl,
                "confidence": 0.78,
                "detail": f"v/c {t['vc_before']:.2f} → {t['vc_after']:.2f}",
                "suggested_action": "Divert traffic at upstream junction & adjust signal timing",
            })

        candidates.sort(key=lambda c: c["risk_score"], reverse=True)
        return candidates[:5]

    def compare_scenarios(self, baseline_kwargs: dict, intervention_kwargs: dict) -> dict:
        """Compare two scenarios (e.g. no-action vs junction diversion)."""
        base = self.run_scenario(**baseline_kwargs)
        interv = self.run_scenario(**intervention_kwargs)

        delay_delta = round(interv["kpis"]["extra_delay_min"] - base["kpis"]["extra_delay_min"], 2)
        blocked_delta = interv["kpis"]["roads_blocked"] - base["kpis"]["roads_blocked"]
        assets_delta = interv["kpis"]["assets_at_risk"] - base["kpis"]["assets_at_risk"]

        return {
            "baseline": base,
            "intervention": interv,
            "delta": {
                "extra_delay_min": delay_delta,
                "roads_blocked": blocked_delta,
                "assets_at_risk": assets_delta,
                "improved": delay_delta <= 0 and assets_delta <= 0,
            },
        }
