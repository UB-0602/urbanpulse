"""Infrastructure asset risk scoring (0-100) and rolling z-score anomaly detection."""

import logging
from collections import deque
from datetime import date, datetime, timezone
from typing import Optional

import numpy as np

from app.services.ingest.assets import get_asset_registry

logger = logging.getLogger(__name__)


def compute_asset_risk_score(
    age_years: float,
    load_ratio: float,
    rain_mm_per_hr: float,
    last_maintenance_date: str,
    reference_date: Optional[date] = None,
    has_fault: bool = False,
) -> tuple[float, str, float]:
    """
    Compute per-asset risk score in [0, 100]:
        risk = 0.30 * age_factor
             + 0.30 * load_factor
             + 0.20 * rainfall_exposure
             + 0.20 * maintenance_overdue_factor

    If `has_fault` is True (sensor anomaly or manual fault injection), load/risk is elevated.

    Returns:
        (score_0_100, risk_level, confidence)
    """
    ref = reference_date or datetime.now(timezone.utc).date()

    # Age factor (0-100): 40+ years -> 100
    age_factor = float(np.clip((age_years / 40.0) * 100.0, 0.0, 100.0))

    # Load factor (0-100): from flood/traffic load ratio around asset
    eff_load = max(float(load_ratio), 0.95 if has_fault else 0.0)
    load_factor = float(np.clip(eff_load * 100.0, 0.0, 100.0))

    # Rainfall exposure (0-100): 100 mm/hr -> 100
    rain_factor = float(np.clip((rain_mm_per_hr / 100.0) * 100.0, 0.0, 100.0))

    # Maintenance overdue factor (0-100): > 365 days -> scales up to 100 at 3 years
    try:
        maint_date = date.fromisoformat(last_maintenance_date)
        days_since = max(0, (ref - maint_date).days)
    except ValueError:
        days_since = 365
    maint_factor = float(np.clip(((days_since - 180) / 900.0) * 100.0, 0.0, 100.0))

    score = 0.30 * age_factor + 0.30 * load_factor + 0.20 * rain_factor + 0.20 * maint_factor
    if has_fault:
        score = max(score, 82.0)
    score = round(float(np.clip(score, 0.0, 100.0)), 1)

    if score >= 75.0:
        level = "Critical"
    elif score >= 50.0:
        level = "High"
    elif score >= 25.0:
        level = "Medium"
    else:
        level = "Low"

    confidence = round(0.88 if has_fault or rain_mm_per_hr > 0 else 0.76, 2)
    return score, level, confidence


def rolling_zscore_anomaly(
    readings: list[float] | deque[float],
    new_value: float,
    window: int = 60,
    threshold: float = 3.0,
) -> tuple[bool, float]:
    """
    Detect anomaly using rolling z-score over the last `window` readings.

    Returns:
        (is_anomaly, z_score)
    """
    hist = list(readings)[-window:]
    if len(hist) < 5:
        return False, 0.0
    arr = np.asarray(hist, dtype=np.float64)
    mean = float(np.mean(arr))
    std = float(np.std(arr))
    if std < 1e-6:
        z = abs(new_value - mean) / 1e-3 if abs(new_value - mean) > 1e-3 else 0.0
    else:
        z = abs(new_value - mean) / std
    return bool(z > threshold), round(float(z), 2)


class SensorStreamSimulator:
    """Maintains rolling sensor buffers, fault injections, and anomaly detection."""

    def __init__(self, window: int = 60, z_threshold: float = 3.0):
        self.window = window
        self.z_threshold = z_threshold
        self.faulted_assets: set[str] = set()
        self.buffers: dict[str, dict[str, deque[float]]] = {}
        self.rng = np.random.default_rng(42)
        self._seed_initial_buffers()

    def _seed_initial_buffers(self) -> None:
        """Pre-fill 60 baseline readings per asset so z-score works immediately."""
        for asset in get_asset_registry():
            aid = asset["asset_id"]
            self.buffers[aid] = {
                "water_level_cm": deque(self.rng.normal(12.0, 1.5, self.window).tolist(), maxlen=self.window),
                "pump_current_a": deque(self.rng.normal(22.0, 1.2, self.window).tolist(), maxlen=self.window),
                "vibration_mms": deque(self.rng.normal(2.1, 0.25, self.window).tolist(), maxlen=self.window),
            }

    def set_fault(self, asset_id: str, active: bool = True) -> None:
        """Inject or clear a simulated fault on an asset."""
        if active:
            self.faulted_assets.add(asset_id)
        else:
            self.faulted_assets.discard(asset_id)

    def step_sensors(self, rain_mm_per_hr: float = 0.0) -> list[dict]:
        """Generate one tick of sensor readings (water level, pump current, vibration) + anomaly check."""
        now_iso = datetime.now(timezone.utc).isoformat()
        events = []

        for asset in get_asset_registry():
            aid = asset["asset_id"]
            buf = self.buffers.setdefault(
                aid,
                {
                    "water_level_cm": deque([12.0] * 20, maxlen=self.window),
                    "pump_current_a": deque([22.0] * 20, maxlen=self.window),
                    "vibration_mms": deque([2.1] * 20, maxlen=self.window),
                },
            )
            is_fault = aid in self.faulted_assets

            water = float(12.0 + 0.25 * rain_mm_per_hr + self.rng.normal(0, 1.2))
            current = float(22.0 + 0.12 * rain_mm_per_hr + self.rng.normal(0, 0.9))
            vibration = float(2.1 + 0.015 * rain_mm_per_hr + self.rng.normal(0, 0.2))

            if is_fault:
                water += 38.0
                current += 19.0
                vibration += 6.5

            anom_w, zw = rolling_zscore_anomaly(buf["water_level_cm"], water, self.window, self.z_threshold)
            anom_c, zc = rolling_zscore_anomaly(buf["pump_current_a"], current, self.window, self.z_threshold)
            anom_v, zv = rolling_zscore_anomaly(buf["vibration_mms"], vibration, self.window, self.z_threshold)

            if not is_fault:
                buf["water_level_cm"].append(water)
                buf["pump_current_a"].append(current)
                buf["vibration_mms"].append(vibration)

            events.append({
                "asset_id": aid,
                "name": asset["name"],
                "asset_type": asset["asset_type"],
                "water_level_cm": round(water, 1),
                "pump_current_a": round(current, 1),
                "vibration_mms": round(vibration, 2),
                "is_anomaly": bool(anom_w or anom_c or anom_v or is_fault),
                "max_z_score": max(zw, zc, zv),
                "fault_injected": is_fault,
                "timestamp": now_iso,
            })

        return events

    def evaluate_all_assets(
        self,
        rain_mm_per_hr: float = 0.0,
        asset_loads: Optional[dict[str, float]] = None,
        fault_asset_ids: Optional[set[str]] = None,
    ) -> list[dict]:
        """Compute risk score (0-100), risk level, confidence, and latest sensor state for all assets."""
        loads = asset_loads or {}
        extra_faults = fault_asset_ids or set()
        sensor_snapshot = {s["asset_id"]: s for s in self.step_sensors(rain_mm_per_hr)}

        results = []
        for asset in get_asset_registry():
            aid = asset["asset_id"]
            has_fault = (aid in self.faulted_assets) or (aid in extra_faults)
            # Default load scales with rainfall when no explicit cascade load is passed
            default_load = min(1.0, 0.25 + (rain_mm_per_hr / 90.0) * 0.65)
            load_ratio = float(loads.get(aid, default_load))

            score, level, conf = compute_asset_risk_score(
                age_years=asset["age_years"],
                load_ratio=load_ratio,
                rain_mm_per_hr=rain_mm_per_hr,
                last_maintenance_date=asset["last_maintenance_date"],
                has_fault=has_fault,
            )
            results.append({
                **asset,
                "load_pct": round(min(100.0, max(load_ratio, 0.95 if has_fault else 0.0) * 100.0), 1),
                "risk_score": score,
                "risk_level": level,
                "confidence": conf,
                "has_fault": has_fault,
                "sensor": sensor_snapshot.get(aid),
            })

        results.sort(key=lambda r: r["risk_score"], reverse=True)
        return results


# Shared singleton for API + WebSocket
sensor_simulator = SensorStreamSimulator()
