/**
 * API client for UrbanPulse backend with automatic offline demo fallback.
 */
import {
  getOfflineAssets,
  getOfflineCitizenAlert,
  getOfflineCityData,
  getOfflineCompare,
  getOfflineFlood,
  getOfflineReroute,
  getOfflineScenario,
  getOfflineTrafficPredict,
  getOfflineVerify,
} from './offlineDemo';

const API_BASE = import.meta.env.VITE_API_URL || '';

async function withOfflineFallback<T>(fn: () => Promise<T>, fallback: () => T): Promise<T> {
  try {
    return await fn();
  } catch {
    return fallback();
  }
}

export interface CityData {
  roads: GeoJSON.FeatureCollection;
  buildings: GeoJSON.FeatureCollection;
  waterways: GeoJSON.FeatureCollection;
  data_source_type: string;
  generated_at: string;
  model_version: string;
}

export interface StatsData {
  total_roads: number;
  total_buildings: number;
  total_waterways: number;
  total_drains: number;
  bbox: {
    min_lat: number;
    min_lon: number;
    max_lat: number;
    max_lon: number;
  };
  data_mode: string;
  data_source_type: string;
  generated_at: string;
  model_version: string;
}

export interface RoadImpact {
  segment_id: string;
  name: string | null;
  road_type: string;
  is_underpass: boolean;
  depth_cm: number;
  status: 'passable' | 'slow' | 'blocked';
  risk_level: 'Low' | 'Medium' | 'High' | 'Critical';
  confidence: number;
}

export interface FloodPredictionResponse {
  hours: number;
  rain_mm_per_hr: number[];
  drain_capacity_mm_hr: number;
  peak_hour: number;
  summary: {
    blocked_roads: number;
    slow_roads: number;
    passable_roads: number;
    max_depth_cm: number;
  };
  hourly_road_impacts: RoadImpact[][];
  hourly_overlays: GeoJSON.FeatureCollection[];
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export interface TrafficPredictionResponse {
  horizon_min: number;
  trained_on: string;
  mae_model: number;
  mae_naive: number;
  predictions: {
    segment_id: string;
    name: string | null;
    current_flow_vph: number;
    capacity_vph: number;
    congestion_index: number;
    status: 'free' | 'moderate' | 'congested';
  }[];
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export interface RerouteSegmentReport {
  segment_id: string;
  name: string | null;
  road_type: string;
  is_blocked: boolean;
  is_slow: boolean;
  vc_before: number;
  vc_after: number;
  travel_time_before_min: number;
  travel_time_after_min: number;
  newly_congested: boolean;
  is_congested: boolean;
}

export interface RerouteResponse {
  num_trips_simulated: number;
  rerouted_trips_count: number;
  avg_added_delay_min: number;
  congested_segments_count: number;
  newly_congested_count: number;
  top_10_congested: RerouteSegmentReport[];
  segments: RerouteSegmentReport[];
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export async function fetchCityData(layers?: string): Promise<CityData> {
  const params = layers ? `?layers=${layers}` : '';
  return withOfflineFallback(async () => {
    const res = await fetch(`${API_BASE}/api/twin/city${params}`);
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json();
  }, getOfflineCityData);
}

export async function fetchStats(): Promise<StatsData> {
  const res = await fetch(`${API_BASE}/api/twin/stats`);
  if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  return res.json();
}

export async function triggerIngest(force: boolean = false): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_BASE}/api/twin/ingest?force=${force}`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  return res.json();
}

export async function fetchHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function predictFlood(params: {
  rain_mm_per_hr?: number[];
  use_forecast?: boolean;
  drain_capacity_mm_hr?: number;
  offline?: boolean;
}): Promise<FloodPredictionResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/flood/predict`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () => getOfflineFlood(params.rain_mm_per_hr || [25, 45, 60, 35, 15, 5]),
  );
}

export async function fetchTrafficPredict(
  horizon = 30,
  rainMmPerHr = 0,
): Promise<TrafficPredictionResponse> {
  return withOfflineFallback(async () => {
    const res = await fetch(
      `${API_BASE}/api/traffic/predict?horizon=${horizon}&rain_mm_per_hr=${rainMmPerHr}`,
    );
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json();
  }, getOfflineTrafficPredict);
}

export async function runTrafficReroute(params: {
  blocked_segment_ids: string[];
  slow_segment_ids: string[];
  num_trips?: number;
}): Promise<RerouteResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/traffic/reroute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () => getOfflineReroute(params.blocked_segment_ids, params.slow_segment_ids),
  );
}

export interface AssetRiskItem {
  asset_id: string;
  name: string;
  asset_type: string;
  lat: number;
  lon: number;
  age_years: number;
  capacity: number;
  last_maintenance_date: string;
  load_pct: number;
  risk_score: number;
  risk_level: 'Low' | 'Medium' | 'High' | 'Critical';
  confidence: number;
  has_fault: boolean;
  sensor?: {
    water_level_cm: number;
    pump_current_a: number;
    vibration_mms: number;
    is_anomaly: boolean;
    max_z_score: number;
    timestamp: string;
  };
}

export interface AssetRiskResponse {
  assets: AssetRiskItem[];
  geojson: GeoJSON.FeatureCollection;
  summary: {
    total: number;
    critical: number;
    high: number;
    anomalies: number;
  };
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export async function fetchAssetRisk(
  rainMmPerHr = 0,
  faultAssetIds: string[] = [],
): Promise<AssetRiskResponse> {
  return withOfflineFallback(
    async () => {
      const qs = new URLSearchParams({ rain_mm_per_hr: String(rainMmPerHr) });
      if (faultAssetIds.length > 0) {
        qs.set('fault_asset_ids', faultAssetIds.join(','));
      }
      const res = await fetch(`${API_BASE}/api/assets/risk?${qs.toString()}`);
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () => getOfflineAssets(rainMmPerHr, faultAssetIds),
  );
}

export async function toggleAssetFaultApi(assetId: string, active: boolean): Promise<void> {
  const res = await fetch(`${API_BASE}/api/assets/${assetId}/fault`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ active }),
  });
  if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
}

export interface CascadeChainStep {
  step: number;
  category: string;
  event: string;
}

export interface TopRiskSpot {
  id: string;
  title: string;
  category: string;
  risk_score: number;
  risk_level: 'Low' | 'Medium' | 'High' | 'Critical';
  confidence: number;
  detail: string;
  suggested_action: string;
}

export interface ScenarioRunResponse {
  kpis: {
    roads_blocked: number;
    roads_slow: number;
    extra_delay_min: number;
    rerouted_trips: number;
    congested_segments: number;
    assets_at_risk: number;
    elapsed_ms: number;
  };
  cascade_chain: CascadeChainStep[];
  top_5_risks: TopRiskSpot[];
  hourly_timeline: {
    hour: number;
    rain_mm_per_hr: number;
    blocked_roads: number;
    slow_roads: number;
    max_depth_cm: number;
    congested_segments: number;
    added_delay_min: number;
  }[];
  flood: FloodPredictionResponse;
  traffic: RerouteResponse;
  assets: AssetRiskResponse;
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export interface ScenarioCompareResponse {
  baseline: ScenarioRunResponse;
  intervention: ScenarioRunResponse;
  delta: {
    extra_delay_min: number;
    roads_blocked: number;
    assets_at_risk: number;
    improved: boolean;
  };
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export async function runScenarioApi(params: {
  rain_mm_per_hr: number[];
  closed_segment_ids?: string[];
  fault_asset_ids?: string[];
  drain_capacity_mm_hr?: number;
  num_trips?: number;
}): Promise<ScenarioRunResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/scenario/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () =>
      getOfflineScenario(
        params.rain_mm_per_hr,
        params.closed_segment_ids || [],
        params.fault_asset_ids || [],
      ),
  );
}

export async function compareScenariosApi(params: {
  baseline: {
    rain_mm_per_hr: number[];
    closed_segment_ids?: string[];
    fault_asset_ids?: string[];
    drain_capacity_mm_hr?: number;
  };
  intervention: {
    rain_mm_per_hr: number[];
    closed_segment_ids?: string[];
    fault_asset_ids?: string[];
    drain_capacity_mm_hr?: number;
  };
}): Promise<ScenarioCompareResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/scenario/compare`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () =>
      getOfflineCompare(
        params.intervention.rain_mm_per_hr,
        params.intervention.closed_segment_ids || ['sim_h_0'],
        params.baseline.fault_asset_ids || [],
      ),
  );
}

export interface CitizenAlertResponse {
  ward: string;
  language: string;
  severity: string;
  depth_cm: number;
  safer_route: string;
  message: string;
  message_hi: string;
  message_en: string;
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export interface VerifyRumorResponse {
  verdict: 'LOOKS_GENUINE' | 'SUSPICIOUS' | 'LIKELY_FALSE';
  confidence: number;
  reasons: string[];
  data_source_type: 'LIVE' | 'HISTORICAL' | 'SIMULATED';
  generated_at: string;
  model_version: string;
}

export async function generateCitizenAlertApi(params: {
  ward: string;
  language: 'hi' | 'en';
  rain_mm_per_hr: number;
  blocked_segment_ids?: string[];
}): Promise<CitizenAlertResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/alerts/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () => getOfflineCitizenAlert(params.ward, params.rain_mm_per_hr),
  );
}

export async function verifyRumorApi(
  text: string,
  blockedRoads = 0,
): Promise<VerifyRumorResponse> {
  return withOfflineFallback(
    async () => {
      const res = await fetch(`${API_BASE}/api/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, blocked_roads: blockedRoads }),
      });
      if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
      return res.json();
    },
    () => getOfflineVerify(text),
  );
}
