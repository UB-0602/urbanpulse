/** Floating, animated KPIs and playback controls on top of the map. */
import React from 'react';
import { useAppStore } from '@/store';
import { useUi } from '@/store/ui';
import { useCountUp } from '@/hooks/useCountUp';

const Kpi: React.FC<{ label: string; value: number; unit?: string; tone: string; decimals?: number }> = ({
  label, value, unit = '', tone, decimals = 0,
}) => {
  const v = useCountUp(value);
  return (
    <div className="px-3 py-1.5 min-w-[84px]">
      <div className="text-[10px] text-slate-500 dark:text-slate-400">{label}</div>
      <div className={`text-lg font-bold tabular-nums leading-tight ${tone}`}>
        {v.toFixed(decimals)}{unit}
      </div>
    </div>
  );
};

export const MapHud: React.FC = () => {
  const flood = useAppStore((s) => s.floodPrediction);
  const reroute = useAppStore((s) => s.rerouteResult);
  const assets = useAppStore((s) => s.assetRiskData);
  const hour = useAppStore((s) => s.selectedHour);
  const setHour = useAppStore((s) => s.setSelectedHour);
  const { playing, setPlaying, liveMode, toggleLive, busy } = useUi();

  const hasData = !!(flood || reroute || assets);

  return (
    <>
      {/* progress bar while a run is in flight */}
      <div
        aria-hidden="true"
        className={`pointer-events-none absolute top-0 inset-x-0 h-0.5 z-30 overflow-hidden transition-opacity ${busy ? 'opacity-100' : 'opacity-0'}`}
      >
        <div className="h-full w-1/3 bg-blue-500 animate-[hudslide_1s_ease-in-out_infinite]" />
      </div>

      {hasData && (
        <div className="absolute top-3 right-14 z-10 hidden md:flex divide-x divide-slate-200 dark:divide-slate-700 rounded-xl bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200 dark:border-slate-700 shadow-lg">
          {flood && <Kpi label="Roads blocked" value={flood.summary.blocked_roads} tone="text-red-600 dark:text-red-400" />}
          {reroute && <Kpi label="Added delay" value={reroute.avg_added_delay_min} unit=" min" decimals={1} tone="text-amber-600 dark:text-amber-400" />}
          {assets && <Kpi label="Assets at risk" value={assets.summary.critical + assets.summary.high} tone="text-orange-600 dark:text-orange-400" />}
        </div>
      )}

      <div
        role="group"
        aria-label="Forecast playback"
        className="absolute bottom-2 left-1/2 -translate-x-1/2 z-10 max-w-[calc(100%-1rem)] flex items-center gap-1.5 sm:gap-2 px-2 sm:px-2.5 py-1 rounded-full bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200 dark:border-slate-700 shadow-lg text-xs"
      >
        <button
          type="button"
          onClick={() => setPlaying(!playing)}
          aria-pressed={playing}
          aria-label={playing ? 'Pause forecast' : 'Play forecast'}
          title="Play or pause (P)"
          className="w-7 h-7 rounded-full bg-blue-600 hover:bg-blue-500 text-white font-bold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-400"
        >
          {playing ? '❚❚' : '▶'}
        </button>
        <div className="flex gap-1" role="radiogroup" aria-label="Hour on map">
          {[0, 1, 2, 3, 4, 5].map((h) => (
            <button
              key={h}
              type="button"
              role="radio"
              aria-checked={hour === h}
              aria-label={`Show hour plus ${h + 1}`}
              onClick={() => { setPlaying(false); setHour(h); }}
              className={`h-2.5 rounded-full transition-all duration-300 ${hour === h ? 'w-7 bg-amber-500' : 'w-2.5 bg-slate-300 dark:bg-slate-600 hover:bg-slate-400'}`}
            />
          ))}
        </div>
        <span className="tabular-nums font-semibold text-amber-600 dark:text-amber-400 w-8">+{hour + 1}h</span>
        <button
          type="button"
          onClick={toggleLive}
          aria-pressed={liveMode}
          title="Re-run automatically when inputs change (L)"
          className={`px-2.5 py-1 rounded-full font-semibold border transition-colors ${liveMode ? 'bg-emerald-600 border-emerald-600 text-white' : 'border-slate-300 dark:border-slate-600 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'}`}
        >
          {liveMode ? (
            <>
              <span className="sm:hidden">● Live</span>
              <span className="hidden sm:inline">● Live update on</span>
            </>
          ) : (
            <>
              <span className="sm:hidden">Live</span>
              <span className="hidden sm:inline">Live update</span>
            </>
          )}
        </button>
      </div>
    </>
  );
};
