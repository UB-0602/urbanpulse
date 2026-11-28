"""Ponding depth, road impact classification, and flood risk scoring."""

import logging
from typing import Optional

import numpy as np
from shapely.geometry import LineString, Polygon, mapping

from app.services.flood.flow_accumulation import compute_d8_flow
from app.services.flood.runoff import build_default_cn_grid, compute_hourly_runoff_grid
from app.services.ingest.dem import DEMIngester

logger = logging.getLogger(__name__)


def classify_road_status(depth_cm: float) -> tuple[str, str]:
    """
    Classify road passability and risk level from water depth in cm.

    Thresholds:
        < 10 cm  -> passable (Low)
        10-30 cm -> slow (Medium if <20 else High)
        > 30 cm  -> blocked (Critical)
    """
    if depth_cm < 10.0:
        return "passable", "Low"
    if depth_cm <= 30.0:
        return "slow", ("High" if depth_cm >= 20.0 else "Medium")
    return "blocked", "Critical"


class FloodPredictor:
    """Predicts hourly ponding depth, flood overlay polygons, and road impacts."""

    def __init__(
        self,
        bbox: tuple[float, float, float, float],
        dem_ingester: Optional[DEMIngester] = None,
    ):
        self.north, self.south, self.east, self.west = bbox
        self.dem_ingester = dem_ingester or DEMIngester(bbox=bbox)
        self.dem = self.dem_ingester.download_or_load()
        self.flow_dir, self.flow_acc, self.is_sink = compute_d8_flow(self.dem)
        self.cn_grid = build_default_cn_grid(self.dem.shape)

        # Precompute local elevation prominence (how much lower a cell is vs 5x5 neighborhood)
        self.elev_drop = self._compute_elevation_drop(self.dem)

    @staticmethod
    def _compute_elevation_drop(dem: np.ndarray) -> np.ndarray:
        """Compute local neighborhood mean minus cell elevation (positive = depression)."""
        rows, cols = dem.shape
        padded = np.pad(dem, 2, mode="edge")
        local_sum = np.zeros_like(dem, dtype=np.float64)
        for dr in range(5):
            for dc in range(5):
                local_sum += padded[dr : dr + rows, dc : dc + cols]
        local_mean = local_sum / 25.0
        return np.maximum(0.0, local_mean - dem)

    def predict(
        self,
        rain_mm_per_hr: list[float],
        roads: list[dict],
        drain_capacity_mm_hr: float = 20.0,
        rainfall_certainty: float = 0.80,
    ) -> dict:
        """
        Run 6-hour flood prediction on the DEM and road network.

        Args:
            rain_mm_per_hr: 6 hourly rainfall intensities (mm/hr).
            roads: List of dicts with keys: segment_id, name, road_type, is_underpass, coordinates.
            drain_capacity_mm_hr: Drainage capacity in mm/hr (default 20.0).
            rainfall_certainty: Confidence in rainfall input (0.0 - 1.0).

        Returns:
            Dict with hourly_depths_cm (list of 2D grids), road_impacts (per hour),
            flood_overlays (GeoJSON FeatureCollection per hour), and summary.
        """
        hourly_runoff = compute_hourly_runoff_grid(rain_mm_per_hr, self.cn_grid)

        rows, cols = self.dem.shape
        # Ponding concentrates in drainage channels, depressions, and sinks; high ridges shed water
        in_channel = (self.flow_acc >= 4.0) | self.is_sink | (self.elev_drop >= 0.30)
        retention = np.where(in_channel, 1.0, 0.25)
        acc_factor = (0.75 + np.log1p(np.minimum(self.flow_acc, 40.0)) * 1.15) * retention
        sink_boost = np.where(self.is_sink, 1.8, 1.0)
        low_boost = 1.0 + np.clip(self.elev_drop / 1.5, 0.0, 1.6)

        ponding_mm = np.zeros((rows, cols), dtype=np.float64)
        hourly_road_impacts: list[list[dict]] = []
        hourly_overlays: list[dict] = []

        for hour_idx, runoff_mm in enumerate(hourly_runoff):
            # Accumulate excess runoff in low-lying cells above drainage capacity
            net_inflow_mm = runoff_mm * acc_factor * sink_boost * low_boost - drain_capacity_mm_hr
            ponding_mm = np.maximum(0.0, ponding_mm + net_inflow_mm)
            # Slow natural recession when rain stops
            if rain_mm_per_hr[hour_idx] < drain_capacity_mm_hr * 0.5:
                ponding_mm *= 0.85

            depth_cm_grid = ponding_mm / 10.0  # 10 mm = 1 cm

            # Evaluate each road segment
            road_results = []
            for road in roads:
                coords = road["coordinates"]
                max_depth_cm, max_drop = self._sample_road_depth(
                    coords, depth_cm_grid, bool(road.get("is_underpass", False))
                )
                status, risk_level = classify_road_status(max_depth_cm)
                # Confidence higher when elevation is clearly lower than neighbors & rainfall is certain
                elev_clarity = float(np.clip(0.5 + max_drop / 4.0, 0.45, 0.98))
                confidence = round(float(np.clip(0.55 * rainfall_certainty + 0.45 * elev_clarity, 0.3, 0.99)), 2)

                road_results.append({
                    "segment_id": road["segment_id"],
                    "name": road.get("name"),
                    "road_type": road.get("road_type", "residential"),
                    "is_underpass": bool(road.get("is_underpass", False)),
                    "depth_cm": round(max_depth_cm, 1),
                    "status": status,
                    "risk_level": risk_level,
                    "confidence": confidence,
                })

            hourly_road_impacts.append(road_results)
            hourly_overlays.append(self._build_overlay_geojson(depth_cm_grid, hour_idx))

        # Summary across peak hour (max blocked/slow)
        peak_hour = max(
            range(len(hourly_road_impacts)),
            key=lambda h: sum(1 for r in hourly_road_impacts[h] if r["status"] != "passable"),
        ) if hourly_road_impacts else 0

        peak_impacts = hourly_road_impacts[peak_hour] if hourly_road_impacts else []
        return {
            "hours": len(rain_mm_per_hr),
            "rain_mm_per_hr": rain_mm_per_hr,
            "drain_capacity_mm_hr": drain_capacity_mm_hr,
            "peak_hour": peak_hour,
            "summary": {
                "blocked_roads": sum(1 for r in peak_impacts if r["status"] == "blocked"),
                "slow_roads": sum(1 for r in peak_impacts if r["status"] == "slow"),
                "passable_roads": sum(1 for r in peak_impacts if r["status"] == "passable"),
                "max_depth_cm": round(max((r["depth_cm"] for r in peak_impacts), default=0.0), 1),
            },
            "hourly_road_impacts": hourly_road_impacts,
            "hourly_overlays": hourly_overlays,
        }

    def _sample_road_depth(
        self,
        coordinates: list[list[float]],
        depth_cm_grid: np.ndarray,
        is_underpass: bool,
    ) -> tuple[float, float]:
        """Sample max water depth (cm) and elevation drop along a road geometry."""
        rows, cols = depth_cm_grid.shape
        if not coordinates:
            return 0.0, 0.0

        line = LineString(coordinates)
        # Sample 5 points along the segment
        depths = []
        drops = []
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            pt = line.interpolate(frac, normalized=True)
            lon, lat = pt.x, pt.y
            r = int((self.north - lat) / (self.north - self.south) * rows)
            c = int((lon - self.west) / (self.east - self.west) * cols)
            r = max(0, min(r, rows - 1))
            c = max(0, min(c, cols - 1))
            depths.append(float(depth_cm_grid[r, c]))
            drops.append(float(self.elev_drop[r, c]))

        max_depth = max(depths)
        max_drop = max(drops)
        # Underpasses sit below grade and collect runoff faster
        if is_underpass:
            max_depth *= 1.8
            max_drop = max(max_drop, 2.0)

        return max_depth, max_drop

    def _build_overlay_geojson(self, depth_cm_grid: np.ndarray, hour_idx: int) -> dict:
        """Downsample ponded cells (>= 10 cm) into finer GeoJSON polygons for MapLibre."""
        rows, cols = depth_cm_grid.shape
        step = max(1, min(rows, cols) // 36)  # ~36x36 grid for distinct ponding pockets
        features = []

        lat_step = (self.north - self.south) / rows
        lon_step = (self.east - self.west) / cols

        for r in range(0, rows, step):
            for c in range(0, cols, step):
                patch = depth_cm_grid[r : r + step, c : c + step]
                mean_d = float(patch.mean())
                max_d = float(patch.max())
                if max_d < 10.0 or mean_d < 6.0:
                    continue

                lat_top = self.north - r * lat_step
                lat_bot = self.north - min(rows, r + step) * lat_step
                lon_left = self.west + c * lon_step
                lon_right = self.west + min(cols, c + step) * lon_step

                poly = Polygon([
                    (lon_left, lat_bot),
                    (lon_right, lat_bot),
                    (lon_right, lat_top),
                    (lon_left, lat_top),
                    (lon_left, lat_bot),
                ])
                features.append({
                    "type": "Feature",
                    "geometry": mapping(poly),
                    "properties": {
                        "hour": hour_idx,
                        "depth_cm": round(max_d, 1),
                    },
                })

        return {"type": "FeatureCollection", "features": features}
