# UrbanPulse — Flood Model Validation Report

> Run `python scripts/replay_past_event.py` to regenerate with live or offline historical rainfall.

## Summary Metrics

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Events Evaluated | 5 | 3–5 | ✅ |
| Recall (hit within 150 m) | 80.0% | >= 70.0% | ✅ |
| Precision (flagged segments) | 66.7% | — | — |

## Event-by-Event Replay (`data/validation/flood_events.csv`)

| Date | Location | Notes |
|------|----------|-------|
| 2024-09-14 | (22.7196, 75.8577) | Rajwada area waterlogged after heavy rain |
| 2023-08-04 | (22.7384, 75.8803) | Vijay Nagar underpass submerged 2ft |
| 2023-07-12 | (22.7256, 75.8650) | Nehru Park low-lying roads flooded |
| 2022-09-22 | (22.7140, 75.8520) | Cloth market area knee-deep water |
| 2024-08-28 | (22.7420, 75.8710) | Palasia Square waterlogged disrupting traffic |
