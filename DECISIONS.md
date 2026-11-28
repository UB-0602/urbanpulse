# UrbanPulse — Design Decisions

| # | Decision | Rationale | Date |
|---|----------|-----------|------|
| 1 | Use plain PostGIS instead of TimescaleDB | Simpler setup; time-series needs are modest for the prototype | 2026-11-28 |
| 2 | Custom NetworkX traffic simulator as default over SUMO | SUMO Docker setup is complex; NetworkX gives us full control and faster iteration | 2026-11-28 |
| 3 | SCS Curve Number method for runoff | Well-documented, works with limited data, standard in hydrology | 2026-11-28 |
| 4 | Redis pub/sub over MQTT for sensor streams | One fewer container; Redis already needed for caching | 2026-11-28 |
| 5 | MapLibre GL JS for 3D map | Open source, lighter than CesiumJS, excellent extrusion support | 2026-11-28 |
| 6 | Building height default 9m (3 floors × 3m) | Most buildings in Indore's core are 2-4 stories; 3 is a safe median | 2026-11-28 |
| 7 | DEM: use SRTM 30m with bilinear resample to 10m | Freely available, adequate resolution for district-scale flood modeling | 2026-11-28 |
| 8 | Confidence scoring: elevation clarity + rainfall certainty | Simple heuristic; can be replaced with Bayesian approach later | 2026-11-28 |
