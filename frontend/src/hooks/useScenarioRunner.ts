/**
 * Shared "run cascade" action used by live mode and keyboard shortcuts.
 * Latest request wins, so fast slider drags never show stale results.
 */
import { useCallback } from 'react';
import { runScenarioApi } from '@/api/client';
import { useAppStore } from '@/store';
import { useUi } from '@/store/ui';

let latest = 0;

export function useScenarioRunner() {
  return useCallback(async (opts: { quiet?: boolean } = {}) => {
    const s = useAppStore.getState();
    const ui = useUi.getState();
    const id = ++latest;
    ui.setBusy(true);
    try {
      const res = await runScenarioApi({
        rain_mm_per_hr: Array(6).fill(s.rainMmPerHr),
        closed_segment_ids: s.closedSegmentIds,
        fault_asset_ids: s.faultAssetIds,
        num_trips: 800,
      });
      if (id !== latest) return;
      s.setScenarioResult(res);
      s.setFloodPrediction(res.flood);
      s.setRerouteResult(res.traffic);
      s.setAssetRiskData(res.assets);
      s.setDataSourceType(res.data_source_type);
      s.setLastUpdate(res.generated_at);
      if (!opts.quiet) {
        ui.pushToast('success', `Scenario updated: ${res.flood.summary.blocked_roads} roads blocked`);
      }
    } catch (err) {
      if (id === latest) ui.pushToast('error', `Run failed: ${(err as Error).message}`);
    } finally {
      if (id === latest) useUi.getState().setBusy(false);
    }
  }, []);
}
