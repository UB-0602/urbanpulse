# UrbanPulse — Architecture

## System Overview

UrbanPulse is a monorepo with four main services orchestrated by Docker Compose:

```
┌────────────────────────────────────────────────────────────────┐
│                        Docker Compose                          │
│                                                                │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────┐  ┌─────────┐ │
│  │  Frontend    │  │   Backend    │  │  Post-  │  │  Redis  │ │
│  │  React 18    │  │   FastAPI    │  │  GIS DB │  │  7.x    │ │
│  │  MapLibre    │  │  Python 3.11 │  │  PG 16  │  │  pub/   │ │
│  │  port 5173   │  │  port 8000   │  │  :5432  │  │  sub    │ │
│  └──────┬───────┘  └──────┬───────┘  └────┬────┘  └────┬────┘ │
│         │   HTTP/WS       │   SQL+PostGIS │       │    │      │
│         └────────►────────┘───────►───────┘       │    │      │
│                           └───────────────────────►────┘      │
└────────────────────────────────────────────────────────────────┘
```

## Data Flow

```
Data Sources (OSM, SRTM, Open-Meteo)
         │
         ▼
   Ingestion Services
   (osm.py, dem.py, weather.py)
         │
         ▼
   PostgreSQL + PostGIS
   (roads, buildings, waterways, assets, predictions)
         │
         ▼
   Processing Services
   (flood/, traffic/, infra/, cascade/)
         │
         ▼
   REST API + WebSocket
   (/api/twin, /api/flood, /api/scenario, /ws)
         │
         ▼
   React Frontend
   (3D Map, Scenario Controls, Risk Panel)
```

## Service Descriptions

### Backend (FastAPI)
- **Framework:** FastAPI with Pydantic v2 for validation
- **Routes:** Organized by domain (twin, flood, traffic, scenario, alerts, verify)
- **Services:** Modular services for ingestion, prediction, and simulation
- **Dependencies:** SQLAlchemy + GeoAlchemy2 for spatial queries

### Frontend (React + MapLibre)
- **Map:** MapLibre GL JS with 3D building extrusions and road overlays
- **State:** Zustand for global state, React Query for server state
- **Styling:** Tailwind CSS with dark/light mode
- **Charts:** Recharts for time-series and KPIs

### PostgreSQL + PostGIS
- **Spatial queries:** ST_Contains, ST_DWithin, ST_Intersects for geo lookups
- **Tables:** road_segments, buildings, waterways, drainage_features, assets, predictions

### Redis
- **Pub/Sub:** Real-time sensor streams and alert distribution
- **Caching:** Expensive computation results (DEM derivatives, graph routing)

## Module Architecture

```
Module 1: City Model          Module 2: Flood
├── OSM ingestion              ├── Runoff (SCS-CN)
├── DEM ingestion              ├── Flow accumulation
├── Road graph (NetworkX)      ├── Ponding depth
└── API: /api/twin             └── Road impact classification

Module 3: Traffic             Module 4: Rerouting
├── Demand generation          ├── Graph shortest paths
├── XGBoost predictor          ├── BPR congestion function
└── API: /api/traffic          └── Before/after comparison

Module 5: Infrastructure     Module 6: Cascade Engine
├── Asset risk scoring         ├── Full pipeline orchestration
├── Sensor simulation          ├── Timeline generation
├── Anomaly detection          └── Scenario comparison
└── API: /api/assets

Module 7: Alerts              Module 8: Rumor Check
├── Hindi templates            ├── OTP/scam detection
├── Telegram bot               ├── Claim matching
└── Safer route suggestions    └── Verdict with reasons
```

## Database Schema

### Core Tables (Phase 1)
- `road_segments` — Road network with geometry, type, lanes, speed, underpass flag
- `buildings` — Building footprints with height and levels
- `waterways` — Rivers, streams, canals, drains
- `drainage_features` — Storm drains and their capacity

### Extended Tables (Phases 2-7)
- `flood_predictions` — Per-segment flood depth and risk
- `traffic_predictions` — Congestion index forecasts
- `assets` — Infrastructure registry (pumps, transformers, bridges)
- `sensor_readings` — Time-series sensor data
- `cascade_scenarios` — Saved scenario runs
- `alerts` — Generated alert history

## API Design Principles

1. **REST + JSON** with OpenAPI documentation at `/docs`
2. **Every response includes:** `data_source_type`, `generated_at`, `model_version`
3. **GeoJSON** for all spatial data
4. **Standard error format:** `{error_code, message, details}`
5. **WebSocket** for real-time streams (`/ws/sensors`, `/ws/alerts`)

## Offline Demo Mode

When `DATA_MODE=simulated` or the network is unavailable:
1. Ingestion services generate synthetic data matching the bounding box
2. All data is tagged with `data_source: "simulated"`
3. The UI shows an amber "SIMULATED" badge
4. No external API calls are made
5. The full demo script works without internet
