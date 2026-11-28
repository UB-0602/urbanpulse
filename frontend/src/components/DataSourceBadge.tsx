/**
 * Badge showing whether data is LIVE, HISTORICAL, or SIMULATED.
 * Uses both color AND text labels for color-blind accessibility.
 */
import React from 'react';

interface DataSourceBadgeProps {
  type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  lastUpdate?: string | null;
}

const badgeConfig = {
  LIVE: {
    pill: 'bg-emerald-500/15 border-emerald-500/30 text-emerald-700 dark:text-emerald-300',
    label: '● LIVE',
    description: 'Real-time data from connected sensors and APIs',
    pulse: true,
  },
  HISTORICAL: {
    pill: 'bg-blue-500/15 border-blue-500/30 text-blue-700 dark:text-blue-300',
    label: '● HISTORICAL',
    description: 'Past recorded data from archives',
    pulse: false,
  },
  SIMULATED: {
    pill: 'bg-amber-500/15 border-amber-500/30 text-amber-700 dark:text-amber-300',
    label: '⚠ SIMULATED',
    description: 'Synthetic data generated for demonstration — not real measurements',
    pulse: false,
  },
};

export const DataSourceBadge: React.FC<DataSourceBadgeProps> = ({
  type,
  lastUpdate,
}) => {
  const config = badgeConfig[type] || badgeConfig.SIMULATED;

  return (
    <div className="flex items-center gap-2.5 text-xs">
      <div
        className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full border font-semibold ${config.pill}`}
        title={config.description}
      >
        {config.pulse && (
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
          </span>
        )}
        <span>{config.label}</span>
        {type === 'SIMULATED' && (
          <span className="opacity-75 cursor-help" aria-label={config.description}>
            ⓘ
          </span>
        )}
      </div>

      {lastUpdate && (
        <span className="hidden sm:inline text-slate-500 dark:text-slate-400">
          Updated {new Date(lastUpdate).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      )}
    </div>
  );
};
