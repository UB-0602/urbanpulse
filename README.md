# 🏙️ UrbanPulse — Open Source Urban Digital Twin

An open source digital twin of Indore's Vijay Nagar / Rajwada district that **predicts flooding, traffic congestion, and infrastructure failure**, and shows how one failure cascades into the next.

> **Core idea:** Heavy rain → low-lying roads flood → traffic reroutes → congestion spikes → drains/underpasses/pumps overload. UrbanPulse models this entire cascade.

![License](https://img.shields.io/badge/license-MIT-green) ![Python](https://img.shields.io/badge/python-3.11-blue) ![React](https://img.shields.io/badge/react-18-blue) ![Docker](https://img.shields.io/badge/docker-compose-blue)

---

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/your-org/urbanpulse.git
cd urbanpulse

# 2. Copy environment file
cp .env.example .env

# 3. Start all services
docker compose up --build

# 4. Open the digital twin
open http://localhost:5173

# 5. (Optional) Trigger data ingestion
curl -X POST http://localhost:8000/api/twin/ingest
```

The API docs are at http://localhost:8000/docs

---

## 🏗️ Architecture

See [docs/architecture.md](docs/architecture.md) for the full system design.

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   Frontend   │◄──►│   Backend    │◄──►│  PostgreSQL   │
│  React/ML3D  │    │   FastAPI    │    │   + PostGIS   │
└──────────────┘    └──────┬───────┘    └──────────────┘
                           │
                    ┌──────▼───────┐
                    │    Redis     │
                    │  pub/sub     │
                    └──────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Geo/Graph | OSMnx, NetworkX, GeoPandas, Shapely, rasterio |
| ML | scikit-learn, XGBoost, pandas, numpy |
| Messaging | Redis pub/sub |
| Frontend | React 18 + TypeScript, Vite, MapLibre GL JS, Tailwind CSS, Recharts |
| Alerts | Telegram Bot (python-telegram-bot) |
| Testing | pytest, Vitest |
| DevOps | Docker, docker compose, GitHub Actions |

---

## 📦 Modules

| # | Module | Description | Phase |
|---|--------|-------------|-------|
| 1 | **City Model Ingestion** | Roads, buildings, waterways, DEM from OSM + SRTM | Phase 1 |
| 2 | **Flood Prediction** | SCS Curve Number runoff, flow accumulation, ponding depth | Phase 2 |
| 3 | **Traffic Prediction** | XGBoost regressor on synthetic demand curves | Phase 3 |
| 4 | **Rerouting Simulation** | Graph-based rerouting with BPR congestion function | Phase 3 |
| 5 | **Infrastructure Risk** | Asset scoring, sensor simulation, anomaly detection | Phase 4 |
| 6 | **Cascade Engine** | End-to-end pipeline: rain → flood → reroute → asset overload | Phase 5 |
| 7 | **Alerts & Citizen Layer** | Telegram bot with Hindi templates, safer route suggestions | Phase 6 |
| 8 | **Rumor & Scam Check** | Verify/debunk claims against the twin's state | Phase 6 |

---

## 📊 Phase Status

| Phase | Scope | Status |
|-------|-------|--------|
| 1 | Repo scaffold, Docker, DB, OSM/DEM ingestion, 3D map | ✅ Complete |
| 2 | Weather ingestion, flood module, rainfall slider, flood overlay | ✅ Complete |
| 3 | Traffic simulator, XGBoost predictor, rerouting, congestion layer | ✅ Complete |
| 4 | Assets, sensor stream, anomaly detection, risk scores | ✅ Complete |
| 5 | Cascade engine, scenario run/compare, Top 5 panel, timeline | ✅ Complete |
| 6 | Telegram alerts, Hindi templates, rumor check, Citizen View | ✅ Complete |
| 7 | Offline demo, seed data, e2e script, docs, CI | ✅ Complete |

---

## 📡 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Service info |
| GET | `/health` | Health check |
| GET | `/docs` | OpenAPI documentation |
| GET | `/api/twin/city` | Full city model (GeoJSON) |
| GET | `/api/twin/roads` | Road segments (GeoJSON) |
| GET | `/api/twin/buildings` | Buildings (GeoJSON) |
| GET | `/api/twin/stats` | Data statistics |
| POST | `/api/twin/ingest` | Trigger data ingestion |
| POST | `/api/flood/predict` | *Phase 2* |
| GET | `/api/traffic/predict` | *Phase 3* |
| POST | `/api/scenario/run` | *Phase 5* |
| POST | `/api/scenario/compare` | *Phase 5* |
| POST | `/api/verify` | *Phase 6* |

---

## 📊 Data Sources

| Source | Type | Description |
|--------|------|-------------|
| OpenStreetMap | LIVE / CACHED | Roads, buildings, waterways, drains |
| SRTM 30m DEM | HISTORICAL / SIMULATED | Elevation model (simulated if download fails) |
| Open-Meteo | LIVE | Weather forecasts and historical archive |
| Traffic counts | SIMULATED | Time-of-day patterns with noise |
| Asset registry | SIMULATED | Pumps, drains, bridges, transformers |

> ⚠️ **Data labeling:** Every API response includes a `data_source_type` field (LIVE, HISTORICAL, or SIMULATED). Simulated data is never presented as real.

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit changes: `git commit -am 'Add my feature'`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

Please follow the existing code style: type hints, docstrings, and clear variable names.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
