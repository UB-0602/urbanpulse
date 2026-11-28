"""Simulated infrastructure asset registry for Indore district."""

import logging
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)

# Curated + simulated Indore district assets (pumps, drains, bridges, transformers, underpasses)
DEFAULT_ASSETS: list[dict] = [
    {
        "asset_id": "P3",
        "name": "Vijay Nagar Pump Station P3",
        "asset_type": "pump",
        "lat": 22.7384,
        "lon": 75.8803,
        "age_years": 18.0,
        "capacity": 120.0,
        "last_maintenance_date": "2024-03-15",
        "data_source": "simulated",
    },
    {
        "asset_id": "P1",
        "name": "Rajwada Sump Pump P1",
        "asset_type": "pump",
        "lat": 22.7196,
        "lon": 75.8577,
        "age_years": 24.0,
        "capacity": 95.0,
        "last_maintenance_date": "2023-11-10",
        "data_source": "simulated",
    },
    {
        "asset_id": "D1",
        "name": "Palasia Main Storm Drain D1",
        "asset_type": "drain",
        "lat": 22.7256,
        "lon": 75.8710,
        "age_years": 28.0,
        "capacity": 80.0,
        "last_maintenance_date": "2023-08-20",
        "data_source": "simulated",
    },
    {
        "asset_id": "D2",
        "name": "Cloth Market Culvert Drain D2",
        "asset_type": "drain",
        "lat": 22.7140,
        "lon": 75.8520,
        "age_years": 32.0,
        "capacity": 70.0,
        "last_maintenance_date": "2023-05-01",
        "data_source": "simulated",
    },
    {
        "asset_id": "U1",
        "name": "Vijay Nagar Underpass U1",
        "asset_type": "underpass",
        "lat": 22.7405,
        "lon": 75.8825,
        "age_years": 14.0,
        "capacity": 100.0,
        "last_maintenance_date": "2025-01-18",
        "data_source": "simulated",
    },
    {
        "asset_id": "U2",
        "name": "AB Road Underpass U2",
        "asset_type": "underpass",
        "lat": 22.7310,
        "lon": 75.8750,
        "age_years": 16.0,
        "capacity": 100.0,
        "last_maintenance_date": "2024-09-12",
        "data_source": "simulated",
    },
    {
        "asset_id": "T1",
        "name": "Palasia Grid Transformer T1",
        "asset_type": "transformer",
        "lat": 22.7420,
        "lon": 75.8710,
        "age_years": 12.0,
        "capacity": 250.0,
        "last_maintenance_date": "2025-04-05",
        "data_source": "simulated",
    },
    {
        "asset_id": "T2",
        "name": "Rajwada Substation Transformer T2",
        "asset_type": "transformer",
        "lat": 22.7215,
        "lon": 75.8595,
        "age_years": 21.0,
        "capacity": 200.0,
        "last_maintenance_date": "2024-02-22",
        "data_source": "simulated",
    },
    {
        "asset_id": "B1",
        "name": "Kahn River Bridge B1",
        "asset_type": "bridge",
        "lat": 22.7265,
        "lon": 75.8645,
        "age_years": 35.0,
        "capacity": 300.0,
        "last_maintenance_date": "2024-07-30",
        "data_source": "simulated",
    },
    {
        "asset_id": "B2",
        "name": "Nehru Park Overbridge B2",
        "asset_type": "bridge",
        "lat": 22.7285,
        "lon": 75.8675,
        "age_years": 19.0,
        "capacity": 350.0,
        "last_maintenance_date": "2025-03-11",
        "data_source": "simulated",
    },
]


def get_asset_registry(bbox: Optional[tuple[float, float, float, float]] = None) -> list[dict]:
    """Return the simulated infrastructure asset registry clipped to bbox."""
    north, south, east, west = bbox or settings.bbox_tuple
    return [
        dict(a)
        for a in DEFAULT_ASSETS
        if south <= a["lat"] <= north and west <= a["lon"] <= east
    ]
