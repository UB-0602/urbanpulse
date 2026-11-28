# UrbanPulse Backend

FastAPI + PostGIS + Geo/ML backend for the UrbanPulse urban digital twin.

## Setup (Local)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Key Services

- `app/services/ingest/`: OSM (`osm.py`), DEM (`dem.py`), Open-Meteo (`weather.py`), Traffic simulator (`traffic_sim.py`), Asset registry (`assets.py`)
- `app/services/flood/`: SCS-CN runoff (`runoff.py`), D8 flow accumulation (`flow_accumulation.py`), ponding & road impact (`risk.py`)
- `app/services/traffic/`: NetworkX graph (`graph.py`), XGBoost predictor (`predictor.py`), BPR rerouter (`rerouting.py`)
- `app/services/infra/`: Asset risk scoring & rolling z-score anomaly detection (`asset_risk.py`)
- `app/services/cascade/`: End-to-end cascade engine (`engine.py`)
- `app/services/alerts/` & `app/services/verify/`: Hindi templates, Telegram bot, rumor/scam checker

## Tests

```bash
pytest -v
```
