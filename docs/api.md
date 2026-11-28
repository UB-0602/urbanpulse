# UrbanPulse — API Documentation

Base URL: `http://localhost:8000`

OpenAPI interactive docs: `http://localhost:8000/docs`

## General Conventions

Every JSON response includes:
```json
{
  "data_source_type": "SIMULATED",
  "generated_at": "2026-11-28T12:00:00Z",
  "model_version": "0.1.0"
}
```

Standard error format:
```json
{
  "error_code": "NOT_FOUND",
  "message": "Resource not found",
  "details": {}
}
```

---

## Phase 1 Endpoints

### GET /
Service information.

**Response:**
```json
{
  "service": "urbanpulse",
  "version": "0.1.0",
  "status": "running",
  "data_mode": "simulated",
  "generated_at": "2026-11-28T12:00:00Z"
}
```

### GET /health
Health check.

**Response:**
```json
{
  "status": "healthy",
  "service": "urbanpulse",
  "timestamp": "2026-11-28T12:00:00Z"
}
```

### GET /api/twin/city
Full city model as GeoJSON feature collections.

**Query Parameters:**
- `layers` (string, default: "roads,buildings,waterways") — Comma-separated layers

**Response:**
```json
{
  "roads": {
    "type": "FeatureCollection",
    "features": [
      {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[75.87, 22.73]]},
        "properties": {
          "segment_id": "seg_0",
          "name": "AB Road",
          "road_type": "primary",
          "lanes": 4,
          "speed_limit_kmh": 60,
          "is_underpass": false,
          "data_source": "osm"
        }
      }
    ]
  },
  "buildings": {
    "type": "FeatureCollection",
    "features": []
  },
  "waterways": {
    "type": "FeatureCollection",
    "features": []
  },
  "data_source_type": "SIMULATED",
  "generated_at": "2026-11-28T12:00:00Z",
  "model_version": "0.1.0"
}
```

### GET /api/twin/roads
Road segments as a GeoJSON FeatureCollection.

### GET /api/twin/buildings
Buildings as a GeoJSON FeatureCollection.

### GET /api/twin/stats
Statistics about ingested data.

**Response:**
```json
{
  "total_roads": 342,
  "total_buildings": 1247,
  "total_waterways": 12,
  "total_drains": 89,
  "bbox": {
    "min_lat": 22.710,
    "min_lon": 75.845,
    "max_lat": 22.755,
    "max_lon": 75.895
  },
  "data_mode": "simulated"
}
```

### POST /api/twin/ingest
Trigger data ingestion. Idempotent — skips if data exists.

**Query Parameters:**
- `force` (boolean, default: false) — Force re-ingestion

**Response:**
```json
{
  "status": "completed",
  "osm": {
    "roads": 342,
    "buildings": 1247,
    "waterways": 12,
    "drains": 89,
    "graph_nodes": 284,
    "graph_edges": 568
  },
  "dem": {
    "dem_shape": [500, 555],
    "dem_range_m": [538.2, 561.7],
    "low_spots_count": 5
  }
}
```

---

## Future Endpoints

### Phase 2: Flood Prediction
- `POST /api/flood/predict` — Predict flood risk per road segment

### Phase 3: Traffic
- `GET /api/traffic/predict` — Predict congestion

### Phase 4: Infrastructure
- `GET /api/assets/risk` — Asset risk scores
- `WS /ws/sensors` — Real-time sensor stream

### Phase 5: Cascade
- `POST /api/scenario/run` — Run cascading failure scenario
- `POST /api/scenario/compare` — Compare two scenarios

### Phase 6: Alerts & Verification
- `POST /api/verify` — Check rumor/scam messages
