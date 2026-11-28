/**
 * Headless controllers: live re-run on change, forecast playback, hotkeys.
 * Renders nothing; all are opt-in (live mode off, playback stopped by default).
 */
import { useEffect } from 'react';
import { useAppStore } from '@/store';
import { useUi } from '@/store/ui';
import { useScenarioRunner } from '@/hooks/useScenarioRunner';

export const Controllers: React.FC = () => {
  const run = useScenarioRunner();
  const liveMode = useUi((s) => s.liveMode);
  const playing = useUi((s) => s.playing);
  const rain = useAppStore((s) => s.rainMmPerHr);
  const closed = useAppStore((s) => s.closedSegmentIds);
  const faults = useAppStore((s) => s.faultAssetIds);

  // Live mode: re-run (debounced) whenever an input changes.
  useEffect(() => {
    if (!liveMode) return;
    const t = setTimeout(() => run({ quiet: true }), 450);
    return () => clearTimeout(t);
  }, [liveMode, rain, closed, faults, run]);

  // Playback: step through the 6-hour forecast.
  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => {
      const st = useAppStore.getState();
      st.setSelectedHour((st.selectedHour + 1) % 6);
    }, 1300);
    return () => clearInterval(t);
  }, [playing]);

  // Keyboard shortcuts (ignored while typing).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable)) {
        if (!(el instanceof HTMLInputElement && el.type === 'range')) return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const st = useAppStore.getState();
      const ui = useUi.getState();
      switch (e.key.toLowerCase()) {
        case 'r': run(); break;
        case 'c': st.toggleCloseRoadMode(); break;
        case 'p': ui.setPlaying(!ui.playing); break;
        case 'l': ui.toggleLive(); break;
        case 'd': st.toggleDarkMode(); break;
        case ']': st.setSelectedHour(Math.min(5, st.selectedHour + 1)); break;
        case '[': st.setSelectedHour(Math.max(0, st.selectedHour - 1)); break;
        default: return;
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [run]);

  return null;
};
