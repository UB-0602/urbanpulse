/**
 * Left-panel Scenario Controls: Guided step-by-step rainfall, timeline, interventions, and individual models.
 */
import React, { useState } from 'react';
import {
  predictFlood,
  fetchTrafficPredict,
  runTrafficReroute,
  fetchAssetRisk,
  toggleAssetFaultApi,
  runScenarioApi,
  compareScenariosApi,
} from '@/api/client';
import { useAppStore } from '@/store';

const RAIN_PRESETS = [
  { label: 'Light (20)', value: 20 },
  { label: 'Heavy (60)', value: 60 },
  { label: 'Extreme (110)', value: 110 },
];

function getRainBadge(mm: number): { label: string; cls: string } {
  if (mm >= 90) return { label: 'Extreme', cls: 'bg-red-500/15 text-red-600 dark:text-red-400' };
  if (mm >= 50) return { label: 'Heavy', cls: 'bg-amber-500/15 text-amber-700 dark:text-amber-300' };
  if (mm >= 20) return { label: 'Moderate', cls: 'bg-blue-500/15 text-blue-600 dark:text-blue-300' };
  return { label: 'Light', cls: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300' };
}

export const ScenarioControls: React.FC = () => {
  const {
    rainMmPerHr,
    setRainMmPerHr,
    selectedHour,
    setSelectedHour,
    floodPrediction,
    setFloodPrediction,
    trafficPrediction,
    setTrafficPrediction,
    rerouteResult,
    setRerouteResult,
    trafficViewMode,
    setTrafficViewMode,
    assetRiskData,
    setAssetRiskData,
    faultAssetIds,
    toggleFaultAsset,
    closeRoadMode,
    toggleCloseRoadMode,
    closedSegmentIds,
    toggleClosedSegment,
    scenarioResult,
    setScenarioResult,
    setCompareResult,
    resetScenario,
    isOfflineDemo,
    setDataSourceType,
    setLastUpdate,
  } = useAppStore();

  const [isRunning, setIsRunning] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rainBadge = getRainBadge(rainMmPerHr);

  const handleRunCascade = async () => {
    setIsRunning(true);
    setError(null);
    try {
      const rainSeries = Array(6).fill(rainMmPerHr);
      const res = await runScenarioApi({
        rain_mm_per_hr: rainSeries,
        closed_segment_ids: closedSegmentIds,
        fault_asset_ids: faultAssetIds,
        num_trips: 800,
      });
      setScenarioResult(res);
      setFloodPrediction(res.flood);
      setRerouteResult(res.traffic);
      setAssetRiskData(res.assets);
      setDataSourceType(res.data_source_type);
      setLastUpdate(res.generated_at);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleCompare = async () => {
    setIsRunning(true);
    setError(null);
    try {
      const rainSeries = Array(6).fill(rainMmPerHr);
      const res = await compareScenariosApi({
        baseline: {
          rain_mm_per_hr: rainSeries,
          closed_segment_ids: [],
          fault_asset_ids: faultAssetIds,
          drain_capacity_mm_hr: 20.0,
        },
        intervention: {
          rain_mm_per_hr: rainSeries,
          closed_segment_ids: closedSegmentIds.length ? closedSegmentIds : ['sim_e_0'],
          fault_asset_ids: [],
          drain_capacity_mm_hr: 35.0,
        },
      });
      setCompareResult(res);
      setScenarioResult(res.intervention);
      setFloodPrediction(res.intervention.flood);
      setRerouteResult(res.intervention.traffic);
      setAssetRiskData(res.intervention.assets);
      setDataSourceType(res.data_source_type);
      setLastUpdate(res.generated_at);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleCheckAssets = async (overrideFaults?: string[]) => {
    setIsRunning(true);
    setError(null);
    try {
      const faults = overrideFaults ?? faultAssetIds;
      const res = await fetchAssetRisk(rainMmPerHr, faults);
      setAssetRiskData(res);
      setDataSourceType(res.data_source_type);
      setLastUpdate(res.generated_at);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleTogglePumpFault = async () => {
    const active = !faultAssetIds.includes('P3');
    toggleFaultAsset('P3');
    try {
      await toggleAssetFaultApi('P3', active);
    } catch {
      // Proceed with local state in offline/mocked mode
    }
    const nextFaults = active
      ? [...faultAssetIds, 'P3']
      : faultAssetIds.filter((id) => id !== 'P3');
    await handleCheckAssets(nextFaults);
  };

  const handleRunTraffic = async () => {
    setIsRunning(true);
    setError(null);
    try {
      const hourIdx = Math.min(selectedHour, (floodPrediction?.hourly_road_impacts.length || 1) - 1);
      const impacts = floodPrediction?.hourly_road_impacts[hourIdx] || [];
      const blockedIds = impacts.filter((r) => r.status === 'blocked').map((r) => r.segment_id);
      const slowIds = impacts.filter((r) => r.status === 'slow').map((r) => r.segment_id);

      const [predRes, rerouteRes] = await Promise.all([
        fetchTrafficPredict(30, rainMmPerHr),
        runTrafficReroute({ blocked_segment_ids: blockedIds, slow_segment_ids: slowIds, num_trips: 800 }),
      ]);
      setTrafficPrediction(predRes);
      setRerouteResult(rerouteRes);
      setDataSourceType(rerouteRes.data_source_type);
      setLastUpdate(rerouteRes.generated_at);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunFlood = async (useForecast = false) => {
    setIsRunning(true);
    setError(null);
    try {
      const rainSeries = Array(6).fill(rainMmPerHr);
      const res = await predictFlood(
        useForecast
          ? { use_forecast: true, offline: isOfflineDemo }
          : { rain_mm_per_hr: rainSeries, offline: isOfflineDemo },
      );
      setFloodPrediction(res);
      setDataSourceType(res.data_source_type);
      setLastUpdate(res.generated_at);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 text-sm">
      {/* Step 1: Weather & Time Card */}
      <section className="p-3.5 rounded-xl bg-slate-100/80 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 space-y-3.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            1. Storm &amp; Horizon
          </span>
          <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${rainBadge.cls}`}>
            {rainBadge.label}
          </span>
        </div>

        {/* Rainfall slider */}
        <div>
          <div className="flex items-center justify-between mb-1">
            <label htmlFor="rainfall-slider" className="text-slate-800 dark:text-slate-200 font-medium text-xs">
              🌧️ Rainfall Intensity
            </label>
            <span className="text-blue-600 dark:text-blue-400 font-bold tabular-nums">
              {rainMmPerHr} mm/hr
            </span>
          </div>
          <input
            id="rainfall-slider"
            type="range"
            min={0}
            max={150}
            step={5}
            value={rainMmPerHr}
            onChange={(e) => setRainMmPerHr(Number(e.target.value))}
            className="w-full accent-blue-600 cursor-pointer"
          />
          <div className="grid grid-cols-3 gap-1.5 mt-2">
            {RAIN_PRESETS.map((p) => (
              <button
                key={p.value}
                type="button"
                onClick={() => setRainMmPerHr(p.value)}
                className={`py-1 px-1.5 rounded-md text-[11px] font-medium border transition-colors ${
                  rainMmPerHr === p.value
                    ? 'bg-blue-600 border-blue-600 text-white'
                    : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        {/* Time scrubber + quick hour pills */}
        <div>
          <div className="flex items-center justify-between mb-1">
            <label htmlFor="time-scrubber" className="text-slate-800 dark:text-slate-200 font-medium text-xs">
              ⏱️ Forecast Horizon
            </label>
            <span className="text-amber-600 dark:text-amber-400 font-bold">
              Hour +{selectedHour + 1}h
            </span>
          </div>
          <input
            id="time-scrubber"
            type="range"
            min={0}
            max={5}
            step={1}
            value={selectedHour}
            onChange={(e) => setSelectedHour(Number(e.target.value))}
            className="w-full accent-amber-500 cursor-pointer"
          />
          <div className="grid grid-cols-6 gap-1 mt-1.5">
            {[0, 1, 2, 3, 4, 5].map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setSelectedHour(h)}
                className={`py-0.5 rounded text-[11px] font-semibold transition-colors ${
                  selectedHour === h
                    ? 'bg-amber-500 text-white'
                    : 'bg-white dark:bg-slate-900 text-slate-500 dark:text-slate-400 border border-slate-200 dark:border-slate-700 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                +{h + 1}h
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Step 2: Primary CTA */}
      <section className="space-y-2">
        <div className="flex gap-2">
          <button
            onClick={handleRunCascade}
            disabled={isRunning}
            className="flex-1 py-2.5 px-4 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 text-white font-semibold shadow-lg shadow-blue-600/20 transition-all"
          >
            {isRunning ? '⏳ Running...' : '🚀 Run Cascade Scenario'}
          </button>
          {(scenarioResult || floodPrediction || rerouteResult || assetRiskData) && (
            <button
              type="button"
              onClick={resetScenario}
              title="Reset scenario state"
              className="px-3 py-2.5 rounded-xl bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 text-xs font-semibold transition-colors"
            >
              ↺
            </button>
          )}
        </div>
      </section>

      {/* Step 3: What-If Interventions */}
      <section className="p-3.5 rounded-xl bg-slate-100/80 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 space-y-2.5">
        <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          2. What-If Interventions
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button
            onClick={toggleCloseRoadMode}
            className={`py-2 px-2.5 rounded-lg text-xs font-semibold border transition-colors ${
              closeRoadMode
                ? 'bg-amber-500 border-amber-500 text-white shadow-sm'
                : 'bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200'
            }`}
            title="Click roads on map to toggle closure"
          >
            {closeRoadMode ? '🚧 Click Map...' : `🚧 Close Road (${closedSegmentIds.length})`}
          </button>

          <button
            onClick={handleTogglePumpFault}
            disabled={isRunning}
            className={`py-2 px-2.5 rounded-lg text-xs font-semibold border transition-colors ${
              faultAssetIds.includes('P3')
                ? 'bg-red-600 border-red-600 text-white'
                : 'bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200'
            }`}
          >
            {faultAssetIds.includes('P3') ? '🔴 P3 Fault ON' : '⚡ Fail Asset P3'}
          </button>
        </div>

        {closedSegmentIds.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-1">
            {closedSegmentIds.map((sid) => (
              <button
                key={sid}
                type="button"
                onClick={() => toggleClosedSegment(sid)}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 text-[11px] font-medium hover:bg-amber-500/25"
                title="Click to reopen road"
              >
                🚧 {sid} ×
              </button>
            ))}
          </div>
        )}

        <button
          onClick={handleCompare}
          disabled={isRunning}
          className="w-full py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
        >
          ⚖️ Compare (No Action vs. Diversion)
        </button>
      </section>

      {/* Collapsible Individual Models */}
      <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/40 overflow-hidden">
        <button
          type="button"
          onClick={() => setShowAdvanced((v) => !v)}
          className="w-full flex items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/60 transition-colors"
        >
          <span>🔧 Individual Model Runs</span>
          <span>{showAdvanced ? '▲' : '▼'}</span>
        </button>

        {showAdvanced && (
          <div className="p-3 pt-1 flex flex-col gap-2 border-t border-slate-200 dark:border-slate-800">
            <button
              onClick={() => handleRunFlood(false)}
              disabled={isRunning}
              className="w-full py-1.5 px-3 rounded-lg bg-blue-600/90 hover:bg-blue-600 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              💧 Flood Only
            </button>
            <button
              onClick={() => handleRunFlood(true)}
              disabled={isRunning}
              className="w-full py-1.5 px-3 rounded-lg bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 text-xs font-medium transition-colors"
            >
              ☁️ Use Open-Meteo Forecast
            </button>
            <button
              onClick={handleRunTraffic}
              disabled={isRunning}
              className="w-full py-1.5 px-3 rounded-lg bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              🚗 Simulate Traffic &amp; Reroute
            </button>
            <button
              onClick={() => handleCheckAssets()}
              disabled={isRunning}
              className="w-full py-1.5 px-3 rounded-lg bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              🏭 Asset Risk
            </button>
          </div>
        )}
      </section>

      {error && (
        <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/40 text-red-600 dark:text-red-300 text-xs">
          {error}
        </div>
      )}

      {/* Flood summary KPIs */}
      {floodPrediction && (
        <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-2">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            💧 Flood Impact (Peak +{floodPrediction.peak_hour + 1}h)
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">⛔ Blocked</div>
              <div className="text-base font-bold text-red-600 dark:text-red-400">
                {floodPrediction.summary.blocked_roads}
              </div>
            </div>
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">⚠️ Slow</div>
              <div className="text-base font-bold text-amber-600 dark:text-amber-400">
                {floodPrediction.summary.slow_roads}
              </div>
            </div>
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">✅ Passable</div>
              <div className="text-base font-bold text-emerald-600 dark:text-emerald-400">
                {floodPrediction.summary.passable_roads}
              </div>
            </div>
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">🌊 Max Depth</div>
              <div className="text-base font-bold text-blue-600 dark:text-blue-400">
                {floodPrediction.summary.max_depth_cm} cm
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Traffic & Reroute Before/After KPIs */}
      {rerouteResult && (
        <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              🚗 Traffic Impact
            </span>
            <div className="flex rounded-md overflow-hidden border border-slate-300 dark:border-slate-700 text-[11px]">
              <button
                onClick={() => setTrafficViewMode('before')}
                className={`px-2 py-0.5 font-medium ${
                  trafficViewMode === 'before'
                    ? 'bg-blue-600 text-white'
                    : 'bg-white dark:bg-slate-900 text-slate-500 dark:text-slate-400'
                }`}
              >
                Before
              </button>
              <button
                onClick={() => setTrafficViewMode('after')}
                className={`px-2 py-0.5 font-medium ${
                  trafficViewMode === 'after'
                    ? 'bg-amber-600 text-white'
                    : 'bg-white dark:bg-slate-900 text-slate-500 dark:text-slate-400'
                }`}
              >
                After
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">⏱️ Added Delay</div>
              <div className="text-base font-bold text-amber-600 dark:text-amber-400">
                +{rerouteResult.avg_added_delay_min} min
              </div>
            </div>
            <div className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800">
              <div className="text-slate-500 dark:text-slate-400">🔥 Congested</div>
              <div className="text-base font-bold text-red-600 dark:text-red-400">
                {rerouteResult.congested_segments_count}
              </div>
            </div>
          </div>

          {trafficPrediction && (
            <div className="text-[11px] text-slate-500 dark:text-slate-400 flex justify-between pt-1 border-t border-slate-200 dark:border-slate-700/70">
              <span>XGBoost MAE: <strong className="text-emerald-600 dark:text-emerald-400">{trafficPrediction.mae_model}</strong></span>
              <span>Naive MAE: <strong>{trafficPrediction.mae_naive}</strong></span>
            </div>
          )}
        </div>
      )}

      {/* Asset Risk summary */}
      {assetRiskData && (
        <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-1.5 text-xs">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            🏭 Infrastructure Assets
          </div>
          <div className="flex justify-between text-slate-700 dark:text-slate-300">
            <span>Critical: <strong className="text-red-600 dark:text-red-400">{assetRiskData.summary.critical}</strong></span>
            <span>High: <strong className="text-orange-600 dark:text-orange-400">{assetRiskData.summary.high}</strong></span>
            <span>Anomalies: <strong className="text-amber-600 dark:text-amber-400">{assetRiskData.summary.anomalies}</strong></span>
          </div>
        </div>
      )}
    </div>
  );
};
