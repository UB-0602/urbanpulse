"""XGBoost traffic congestion predictor (t+30 and t+60 min) vs naive baseline."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from xgboost import XGBRegressor

from app.services.ingest.traffic_sim import (
    BASE_CAPACITY_PER_LANE,
    ROAD_TYPE_CODE,
    generate_synthetic_training_data,
    get_traffic_adapter,
)

logger = logging.getLogger(__name__)

FEATURE_COLS = [
    "hour",
    "day_of_week",
    "road_type_code",
    "lanes",
    "current_flow",
    "rain_mm_per_hr",
    "neighboring_segment_flow",
    "is_flooded_neighbor",
]


class TrafficPredictor:
    """Predicts segment congestion index (0-1) at t+30 and t+60 min using XGBoost."""

    def __init__(self):
        self.trained_on = "SIMULATED"
        self.models: dict[int, XGBRegressor] = {}
        self.mae_model: dict[int, float] = {}
        self.mae_naive: dict[int, float] = {}
        self._train()

    def _train(self) -> None:
        """Train XGBoost regressors for 30-min and 60-min horizons."""
        real_csv = Path("/app/data/traffic_real.csv")
        local_csv = Path(__file__).resolve().parents[4] / "data" / "traffic_real.csv"

        if real_csv.exists() or local_csv.exists():
            p = real_csv if real_csv.exists() else local_csv
            df = pd.read_csv(p)
            self.trained_on = "HISTORICAL"
        else:
            df = generate_synthetic_training_data(n_samples=1500, seed=42)
            self.trained_on = "SIMULATED"

        X = df[FEATURE_COLS]
        for horizon, target_col in ((30, "target_t30"), (60, "target_t60")):
            y = df[target_col]
            naive = df["naive_baseline"]

            X_train, X_val, y_train, y_val, _, naive_val = train_test_split(
                X, y, naive, test_size=0.2, random_state=42
            )
            model = XGBRegressor(
                n_estimators=80,
                max_depth=4,
                learning_rate=0.08,
                subsample=0.9,
                random_state=42,
                n_jobs=1,
            )
            model.fit(X_train, y_train)
            preds = np.clip(model.predict(X_val), 0.0, 1.0)

            self.models[horizon] = model
            self.mae_model[horizon] = round(float(mean_absolute_error(y_val, preds)), 4)
            self.mae_naive[horizon] = round(float(mean_absolute_error(y_val, naive_val)), 4)

        logger.info(
            "TrafficPredictor trained (%s) | t+30 MAE=%.4f (naive=%.4f) | t+60 MAE=%.4f (naive=%.4f)",
            self.trained_on,
            self.mae_model[30],
            self.mae_naive[30],
            self.mae_model[60],
            self.mae_naive[60],
        )

    def predict_segments(
        self,
        segments: list[dict],
        horizon: int = 30,
        hour: int = 9,
        day_of_week: int = 2,
        rain_mm_per_hr: float = 0.0,
        flooded_segment_ids: set[str] | None = None,
    ) -> dict:
        """
        Predict congestion index (0-1) for each road segment at t+horizon.
        """
        h_key = 60 if horizon >= 60 else 30
        flooded_ids = flooded_segment_ids or set()
        adapter = get_traffic_adapter()
        current_flows = adapter.get_current_flows(segments, hour)

        rows = []
        for seg in segments:
            sid = seg["segment_id"]
            rt = str(seg.get("road_type", "residential"))
            rt_code = ROAD_TYPE_CODE.get(rt, 0)
            lanes = max(1, int(seg.get("lanes", 2) or 2))
            flow = current_flows[sid]
            rows.append({
                "hour": hour,
                "day_of_week": day_of_week,
                "road_type_code": rt_code,
                "lanes": lanes,
                "current_flow": flow,
                "rain_mm_per_hr": rain_mm_per_hr,
                "neighboring_segment_flow": flow * 1.05,
                "is_flooded_neighbor": 1 if sid in flooded_ids or rain_mm_per_hr >= 50.0 else 0,
            })

        if not rows:
            return {
                "horizon_min": h_key,
                "trained_on": self.trained_on,
                "mae_model": self.mae_model[h_key],
                "mae_naive": self.mae_naive[h_key],
                "predictions": [],
            }

        X_pred = pd.DataFrame(rows)[FEATURE_COLS]
        preds = np.clip(self.models[h_key].predict(X_pred), 0.0, 1.0)

        predictions = []
        for seg, row, cong in zip(segments, rows, preds):
            rt = str(seg.get("road_type", "residential"))
            cap = BASE_CAPACITY_PER_LANE.get(rt, 500.0) * row["lanes"]
            c_val = round(float(cong), 3)
            predictions.append({
                "segment_id": seg["segment_id"],
                "name": seg.get("name"),
                "current_flow_vph": row["current_flow"],
                "capacity_vph": cap,
                "congestion_index": c_val,
                "status": "congested" if c_val > 0.9 else ("moderate" if c_val >= 0.5 else "free"),
            })

        return {
            "horizon_min": h_key,
            "trained_on": self.trained_on,
            "mae_model": self.mae_model[h_key],
            "mae_naive": self.mae_naive[h_key],
            "predictions": predictions,
        }
