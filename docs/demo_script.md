# UrbanPulse — Demo Script (3 minutes)

## Prerequisites
- Docker Compose running (`docker compose up`)
- Browser open at http://localhost:5173

---

## Step 1: Show the District in 3D (30 sec)
✅ **Available in Phase 1**

1. Open the app — the 3D map of Indore's Vijay Nagar / Rajwada district loads automatically.
2. Point out:
   - **Extruded buildings** (blue 3D blocks with varying heights)
   - **Road network** (green lines colored by type, purple for underpasses)
   - **Waterways** (blue dashed lines)
3. Click on a road to show its properties (name, type, lanes, speed).
4. Note the **SIMULATED** badge in the bottom bar — data is synthetic for the demo.
5. Show the stats overlay: number of roads, buildings, waterways.

## Step 2: Set Rainfall and Run Scenario (45 sec)
✅ **Ready**

1. Use the rainfall slider to set **60 mm/hr** over 2 hours.
2. Click **🚀 Run Cascade Scenario** — the flood, rerouting, and asset risk pipeline finishes in under 3 seconds.
3. Watch underpasses turn **blue (flooded)** and **black (blocked)**, parallel roads turn **orange/red**, and pump station `P3` turn **red**.

## Step 3: Compare Scenarios (30 sec)
✅ **Ready**

1. Click **🚧 Close Road** and click a junction/road segment on the map.
2. Click **⚖️ Compare** — view the intervention delta card in the right panel showing delay dropping.
3. Review the Top 5 Risks and vertical cascade timeline.

## Step 4: Citizen View (45 sec)
✅ **Ready**

1. Switch to the **📱 Citizen View** tab in the top bar.
2. Click **📩 Send Hindi Alert** to see the `<280` char Hindi flood alert and safer route on the Telegram phone mockup.
3. Click **Fake Bridge Collapse Forward** and **🔍 Verify Message** — see it flagged **LIKELY_FALSE** with reasons.

## Step 5: Validation Numbers (30 sec)
✅ **Ready**

1. Show [docs/validation_report.md](validation_report.md):
   - Flood recall: >= 70% on known Indore events
   - Traffic XGBoost MAE: lower than naive baseline
   - Rumor check accuracy: >= 85% with 0 scams labeled `LOOKS_GENUINE`
2. Run `python scripts/run_e2e.py` to verify all 6 demo steps end-to-end.
