/**
 * Global application state using Zustand.
 */
import { create } from 'zustand';
import type {
  FloodPredictionResponse,
  TrafficPredictionResponse,
  RerouteResponse,
  AssetRiskResponse,
  ScenarioRunResponse,
  ScenarioCompareResponse,
} from '@/api/client';

interface AppState {
  /** Dark mode toggle */
  darkMode: boolean;
  toggleDarkMode: () => void;

  /** Current data source type displayed in the UI */
  dataSourceType: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  setDataSourceType: (type: 'LIVE' | 'HISTORICAL' | 'SIMULATED') => void;

  /** Offline demo mode */
  isOfflineDemo: boolean;
  toggleOfflineDemo: () => void;

  /** Whether city data has been loaded */
  cityDataLoaded: boolean;
  setCityDataLoaded: (loaded: boolean) => void;

  /** Last data update timestamp */
  lastUpdate: string | null;
  setLastUpdate: (time: string) => void;

  /** Phase 2: Rainfall & Flood state */
  rainMmPerHr: number;
  setRainMmPerHr: (val: number) => void;
  selectedHour: number;
  setSelectedHour: (hour: number) => void;
  floodPrediction: FloodPredictionResponse | null;
  setFloodPrediction: (pred: FloodPredictionResponse | null) => void;

  /** Phase 3: Traffic & Rerouting state */
  trafficPrediction: TrafficPredictionResponse | null;
  setTrafficPrediction: (pred: TrafficPredictionResponse | null) => void;
  rerouteResult: RerouteResponse | null;
  setRerouteResult: (res: RerouteResponse | null) => void;
  trafficViewMode: 'after' | 'before';
  setTrafficViewMode: (mode: 'after' | 'before') => void;

  /** Phase 4: Infrastructure Asset Risk & Fault state */
  assetRiskData: AssetRiskResponse | null;
  setAssetRiskData: (data: AssetRiskResponse | null) => void;
  faultAssetIds: string[];
  toggleFaultAsset: (assetId: string) => void;

  /** Phase 5: Cascade Scenario & Road Closure state */
  closeRoadMode: boolean;
  toggleCloseRoadMode: () => void;
  closedSegmentIds: string[];
  toggleClosedSegment: (segmentId: string) => void;
  scenarioResult: ScenarioRunResponse | null;
  setScenarioResult: (res: ScenarioRunResponse | null) => void;
  compareResult: ScenarioCompareResponse | null;
  setCompareResult: (res: ScenarioCompareResponse | null) => void;
  resetScenario: () => void;
}

export const useAppStore = create<AppState>((set) => ({
  darkMode: true,
  toggleDarkMode: () =>
    set((state) => {
      const next = !state.darkMode;
      document.documentElement.classList.toggle('dark', next);
      return { darkMode: next };
    }),

  dataSourceType: 'SIMULATED',
  setDataSourceType: (type) => set({ dataSourceType: type }),

  isOfflineDemo: false,
  toggleOfflineDemo: () =>
    set((state) => ({ isOfflineDemo: !state.isOfflineDemo })),

  cityDataLoaded: false,
  setCityDataLoaded: (loaded) => set({ cityDataLoaded: loaded }),

  lastUpdate: null,
  setLastUpdate: (time) => set({ lastUpdate: time }),

  rainMmPerHr: 60,
  setRainMmPerHr: (val) => set({ rainMmPerHr: val }),
  selectedHour: 1,
  setSelectedHour: (hour) => set({ selectedHour: hour }),
  floodPrediction: null,
  setFloodPrediction: (pred) => set({ floodPrediction: pred }),

  trafficPrediction: null,
  setTrafficPrediction: (pred) => set({ trafficPrediction: pred }),
  rerouteResult: null,
  setRerouteResult: (res) => set({ rerouteResult: res }),
  trafficViewMode: 'after',
  setTrafficViewMode: (mode) => set({ trafficViewMode: mode }),

  assetRiskData: null,
  setAssetRiskData: (data) => set({ assetRiskData: data }),
  faultAssetIds: [],
  toggleFaultAsset: (assetId) =>
    set((state) => ({
      faultAssetIds: state.faultAssetIds.includes(assetId)
        ? state.faultAssetIds.filter((id) => id !== assetId)
        : [...state.faultAssetIds, assetId],
    })),

  closeRoadMode: false,
  toggleCloseRoadMode: () => set((state) => ({ closeRoadMode: !state.closeRoadMode })),
  closedSegmentIds: [],
  toggleClosedSegment: (segmentId) =>
    set((state) => ({
      closedSegmentIds: state.closedSegmentIds.includes(segmentId)
        ? state.closedSegmentIds.filter((id) => id !== segmentId)
        : [...state.closedSegmentIds, segmentId],
    })),
  scenarioResult: null,
  setScenarioResult: (res) => set({ scenarioResult: res }),
  compareResult: null,
  setCompareResult: (res) => set({ compareResult: res }),
  resetScenario: () =>
    set({
      rainMmPerHr: 60,
      selectedHour: 1,
      floodPrediction: null,
      trafficPrediction: null,
      rerouteResult: null,
      assetRiskData: null,
      faultAssetIds: [],
      closedSegmentIds: [],
      closeRoadMode: false,
      scenarioResult: null,
      compareResult: null,
    }),
}));
