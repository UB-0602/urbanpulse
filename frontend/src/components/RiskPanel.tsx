/**
 * Right-panel Risk Panel: Guided Empty State, KPIs, Interactive 6h Chart, Top 5 Risks, and Cascade Timeline.
 */
import React, { useState } from 'react';
import { runScenarioApi } from '@/api/client';
import { useAppStore } from '@/store';

const LEVEL_BADGE: Record<string, string> = {
  Critical: 'bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/40',
  High: 'bg-orange-500/15 text-orange-700 dark:text-orange-300 border-orange-500/40',
  Medium: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/40',
  Low: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/40',
};

const CATEGORY_ICON: Record<string, string> = {
  weather: '🌧️',
  flood: '💧',
  traffic: '🚧',
  reroute: '🔀',
  congestion: '🚗',
  infrastructure: '🏭',
};

export const RiskPanel: React.FC = () => {
  const {
    scenarioResult,
    compareResult,
    selectedHour,
    setSelectedHour,
    setRainMmPerHr,
    setScenarioResult,
    setFloodPrediction,
    setRerouteResult,
    setAssetRiskData,
    setDataSourceType,
    setLastUpdate,
  } = useAppStore();

  const [demoLoading, setDemoLoading] = useState(false);

  const handleQuickDemo = async () => {
    setDemoLoading(true);
    try {
      setRainMmPerHr(60);
      const res = await runScenarioApi({ rain_mm_per_hr: Array(6).fill(60), num_trips: 800 });
      setScenarioResult(res);
      setFloodPrediction(res.flood);
      setRerouteResult(res.traffic);
      setAssetRiskData(res.assets);
      setDataSourceType(res.data_source_type);
      setLastUpdate(res.generated_at);
    } finally {
      setDemoLoading(false);
    }
  };

  if (!scenarioResult) {
    return (
      <div className="text-slate-600 dark:text-slate-300 text-sm space-y-4">
        <div className="p-4 rounded-xl bg-gradient-to-br from-blue-500/10 to-indigo-500/10 border border-blue-500/25 space-y-2.5">
          <div className="font-semibold text-slate-900 dark:text-white text-sm">
            👋 Quick Start Guide
          </div>
          <ol className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300 list-decimal list-inside">
            <li>Adjust <strong>Rainfall Intensity</strong> or pick a storm preset.</li>
            <li>Click <strong>Run Cascade Scenario</strong> to see the domino effect.</li>
            <li>Use <strong>Close Road</strong> + <strong>Compare</strong> to test diversions.</li>
          </ol>
          <button
            type="button"
            onClick={handleQuickDemo}
            disabled={demoLoading}
            className="w-full mt-2 py-2 px-3 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
          >
            {demoLoading ? '⏳ Running Demo...' : '▶ Try 60 mm/hr Heavy Rain Demo'}
          </button>
        </div>

        <div className="p-3 rounded-xl bg-slate-100 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400 space-y-1">
          <div className="font-semibold text-slate-700 dark:text-slate-300">What You&apos;ll See</div>
          <p>• Ranked Top 5 risk spots with mitigation actions</p>
          <p>• Step-by-step causal cascade timeline</p>
          <p>• 6-hour blocked roads &amp; added delay chart</p>
        </div>
      </div>
    );
  }

  const { kpis, top_5_risks, cascade_chain, hourly_timeline } = scenarioResult;
  const maxBlocked = Math.max(1, ...hourly_timeline.map((h) => h.blocked_roads));

  return (
    <div className="flex flex-col gap-4 text-sm">
      {/* KPIs */}
      <div className="grid grid-cols-3 gap-2">
        <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">⛔ Blocked</div>
          <div className="text-lg font-bold text-red-600 dark:text-red-400">{kpis.roads_blocked}</div>
        </div>
        <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">⏱️ Delay</div>
          <div className="text-lg font-bold text-amber-600 dark:text-amber-400">+{kpis.extra_delay_min}m</div>
        </div>
        <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <div className="text-[11px] text-slate-500 dark:text-slate-400">🏭 At Risk</div>
          <div className="text-lg font-bold text-orange-600 dark:text-orange-400">{kpis.assets_at_risk}</div>
        </div>
      </div>

      {/* Interactive 6-Hour Impact Chart */}
      {hourly_timeline.length > 0 && (
        <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80">
          <div className="flex items-center justify-between text-[11px] mb-2">
            <span className="font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              📊 6h Blocked Roads (Click Bar)
            </span>
            <span className="text-blue-600 dark:text-blue-400 font-semibold">
              +{selectedHour + 1}h active
            </span>
          </div>
          <div className="grid grid-cols-6 gap-1.5 items-end h-16">
            {hourly_timeline.map((pt, idx) => {
              const pct = Math.max(18, Math.round((pt.blocked_roads / maxBlocked) * 100));
              const isSelected = idx === selectedHour;
              return (
                <button
                  key={pt.hour}
                  type="button"
                  onClick={() => setSelectedHour(idx)}
                  title={`Hour +${pt.hour}h: ${pt.blocked_roads} blocked, +${pt.added_delay_min}m delay`}
                  className="flex flex-col items-center gap-1 h-full justify-end group"
                >
                  <div
                    style={{ height: `${pct}%` }}
                    className={`w-full rounded-t transition-all ${
                      isSelected
                        ? 'bg-blue-500 ring-2 ring-blue-400/50'
                        : 'bg-slate-300 dark:bg-slate-600 group-hover:bg-blue-400'
                    }`}
                  />
                  <span
                    className={`text-[10px] font-medium ${
                      isSelected ? 'text-blue-600 dark:text-blue-400 font-bold' : 'text-slate-500 dark:text-slate-400'
                    }`}
                  >
                    +{pt.hour}h
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Scenario Comparison Delta */}
      {compareResult && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/40 space-y-1.5">
          <div className="text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
            ⚖️ Intervention Impact
          </div>
          <div className="flex justify-between text-xs text-slate-800 dark:text-slate-200">
            <span>
              Delay Change:{' '}
              <strong
                className={
                  compareResult.delta.extra_delay_min <= 0
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-red-600 dark:text-red-400'
                }
              >
                {compareResult.delta.extra_delay_min > 0 ? '+' : ''}
                {compareResult.delta.extra_delay_min} min
              </strong>
            </span>
            <span>
              Assets Delta:{' '}
              <strong>
                {compareResult.delta.assets_at_risk > 0 ? '+' : ''}
                {compareResult.delta.assets_at_risk}
              </strong>
            </span>
          </div>
        </div>
      )}

      {/* Top 5 Risks */}
      <div>
        <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
          🔥 Top 5 Risk Spots
        </h3>
        <div className="space-y-2">
          {top_5_risks.map((risk, idx) => (
            <div
              key={`${risk.id}-${idx}`}
              className="p-2.5 rounded-xl bg-slate-100/90 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 space-y-1.5"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="font-semibold text-slate-900 dark:text-white text-xs leading-tight">
                  {idx + 1}. {risk.title}
                </span>
                <span
                  className={`px-1.5 py-0.5 rounded-full border text-[10px] font-semibold shrink-0 ${
                    LEVEL_BADGE[risk.risk_level] || LEVEL_BADGE.Medium
                  }`}
                >
                  {risk.risk_level}
                </span>
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 flex justify-between">
                <span>{risk.detail}</span>
                <span className="tabular-nums">Conf {Math.round(risk.confidence * 100)}%</span>
              </div>
              <div className="text-[11px] text-blue-700 dark:text-blue-300 bg-blue-500/10 px-2 py-1 rounded-md">
                💡 {risk.suggested_action}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Cascade Chain Vertical Timeline */}
      <div>
        <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
          🔗 Cascade Timeline ({kpis.elapsed_ms} ms)
        </h3>
        <ol className="relative border-l-2 border-blue-500/30 ml-2.5 space-y-3">
          {cascade_chain.map((item) => (
            <li key={item.step} className="ml-4">
              <span className="absolute -left-2.5 flex items-center justify-center w-5 h-5 rounded-full bg-blue-600 text-[10px] font-bold text-white shadow">
                {CATEGORY_ICON[item.category] || item.step}
              </span>
              <div className="text-xs text-slate-700 dark:text-slate-200 leading-snug pt-0.5">
                {item.event}
              </div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
};
