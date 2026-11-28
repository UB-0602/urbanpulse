"""Simulated traffic demand generator with pluggable adapter for real feeds."""

import logging
import math
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Road type encoding and base capacity (vehicles/hr/lane)
ROAD_TYPE_CODE: dict[str, int] = {
    "motorway": 5,
    "trunk": 4,
    "primary": 3,
    "secondary": 2,
    "tertiary": 1,
    "residential": 0,
}

BASE_CAPACITY_PER_LANE: dict[str, float] = {
    "motorway": 1800.0,
    "trunk": 1400.0,
    "primary": 1100.0,
    "secondary": 850.0,
    "tertiary": 650.0,
    "residential": 450.0,
}


def time_of_day_factor(hour: int) -> float:
    """
    Diurnal traffic demand multiplier (0.15 - 1.0) with morning (8-10) and evening (17-20) peaks.
    """
    h = hour % 24
    morning = math.exp(-((h - 9.0) ** 2) / (2 * 1.4 ** 2))
    evening = math.exp(-((h - 18.5) ** 2) / (2 * 1.7 ** 2))
    midday = 0.45 * math.exp(-((h - 13.5) ** 2) / (2 * 3.0 ** 2))
    base = 0.15
    return float(min(1.0, base + 0.72 * morning + 0.82 * evening + midday))


class TrafficDataAdapter(ABC):
    """Pluggable adapter interface for traffic flow counts."""

    data_source_type: str = "SIMULATED"

    @abstractmethod
    def get_current_flows(self, segments: list[dict], hour: int) -> dict[str, float]:
        """Return current vehicle flow (veh/hr) keyed by segment_id."""


class SimulatedTrafficAdapter(TrafficDataAdapter):
    """Generates time-of-day traffic counts with Gaussian noise."""

    data_source_type = "SIMULATED"

    def __init__(self, seed: int = 42):
        self.rng = np.random.default_rng(seed)

    def get_current_flows(self, segments: list[dict], hour: int) -> dict[str, float]:
        tod = time_of_day_factor(hour)
        flows: dict[str, float] = {}
        for seg in segments:
            rt = str(seg.get("road_type", "residential"))
            lanes = max(1, int(seg.get("lanes", 2) or 2))
            cap = BASE_CAPACITY_PER_LANE.get(rt, 500.0) * lanes
            noise = float(self.rng.normal(1.0, 0.08))
            flows[seg["segment_id"]] = round(max(10.0, cap * tod * noise), 1)
        return flows


class CSVTrafficAdapter(TrafficDataAdapter):
    """Reads real traffic counts from data/traffic_real.csv if present."""

    data_source_type = "HISTORICAL"

    def __init__(self, csv_path: Path):
        self.df = pd.read_csv(csv_path)

    def get_current_flows(self, segments: list[dict], hour: int) -> dict[str, float]:
        sub = self.df[self.df["hour"] == hour] if "hour" in self.df.columns else self.df
        lookup = dict(zip(sub["segment_id"], sub["flow"])) if not sub.empty else {}
        fallback = SimulatedTrafficAdapter()
        sim_flows = fallback.get_current_flows(segments, hour)
        return {seg["segment_id"]: float(lookup.get(seg["segment_id"], sim_flows[seg["segment_id"]])) for seg in segments}


def get_traffic_adapter() -> TrafficDataAdapter:
    """Return CSVTrafficAdapter if /data/traffic_real.csv exists, else SimulatedTrafficAdapter."""
    for p in (Path("/app/data/traffic_real.csv"), Path(__file__).resolve().parents[4] / "data" / "traffic_real.csv"):
        if p.exists():
            logger.info("Using real traffic CSV at %s", p)
            return CSVTrafficAdapter(p)
    return SimulatedTrafficAdapter()


def generate_synthetic_training_data(n_samples: int = 1500, seed: int = 42) -> pd.DataFrame:
    """
    Generate synthetic training samples for XGBoost traffic congestion prediction.

    Features:
        hour, day_of_week, road_type_code, lanes, current_flow,
        rain_mm_per_hr, neighboring_segment_flow, is_flooded_neighbor
    Targets:
        target_t30 (congestion_index 0-1 at t+30 min)
        target_t60 (congestion_index 0-1 at t+60 min)
        naive_baseline (current congestion_index)
    """
    rng = np.random.default_rng(seed)
    road_types = list(ROAD_TYPE_CODE.keys())

    rows = []
    for _ in range(n_samples):
        hour = int(rng.integers(0, 24))
        dow = int(rng.integers(0, 7))
        rt = str(rng.choice(road_types))
        rt_code = ROAD_TYPE_CODE[rt]
        lanes = int(rng.choice([1, 2, 3, 4]))
        cap = BASE_CAPACITY_PER_LANE[rt] * lanes

        tod_now = time_of_day_factor(hour)
        tod_next = time_of_day_factor((hour + 1) % 24)
        weekend_scale = 0.82 if dow >= 5 else 1.0

        current_flow = float(np.clip(cap * tod_now * weekend_scale * rng.normal(1.0, 0.12), 20.0, cap * 1.4))
        rain = float(rng.choice([0.0, 0.0, 10.0, 30.0, 60.0, 90.0]))
        nbr_flow = float(np.clip(current_flow * rng.normal(1.0, 0.15), 20.0, cap * 1.4))
        is_flooded_nbr = int(rain >= 40.0 and rng.random() < 0.45)

        current_cong = float(np.clip(current_flow / cap, 0.0, 1.0))

        # True future congestion rises with upcoming time-of-day, rain, and flooded neighbors
        rain_penalty = 0.0025 * rain
        spillover = 0.18 * is_flooded_nbr + 0.08 * (nbr_flow / cap)
        future_30 = float(np.clip(0.55 * current_cong + 0.35 * (tod_next * weekend_scale) + rain_penalty + spillover * 0.7 + rng.normal(0, 0.025), 0.0, 1.0))
        future_60 = float(np.clip(0.35 * current_cong + 0.50 * (tod_next * weekend_scale) + rain_penalty * 1.2 + spillover + rng.normal(0, 0.03), 0.0, 1.0))

        rows.append({
            "hour": hour,
            "day_of_week": dow,
            "road_type_code": rt_code,
            "lanes": lanes,
            "current_flow": round(current_flow, 1),
            "rain_mm_per_hr": rain,
            "neighboring_segment_flow": round(nbr_flow, 1),
            "is_flooded_neighbor": is_flooded_nbr,
            "naive_baseline": round(current_cong, 4),
            "target_t30": round(future_30, 4),
            "target_t60": round(future_60, 4),
        })

    return pd.DataFrame(rows)
