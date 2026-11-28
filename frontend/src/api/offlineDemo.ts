/**
 * Built-in simulated Indore (Vijay Nagar / Rajwada) demo data when backend is offline.
 * All data returned here is explicitly labeled SIMULATED.
 */
import type {
  AssetRiskResponse,
  CitizenAlertResponse,
  CityData,
  FloodPredictionResponse,
  RerouteResponse,
  ScenarioCompareResponse,
  ScenarioRunResponse,
  TrafficPredictionResponse,
  VerifyRumorResponse,
} from './client';

const MIN_LAT = 22.712;
const MAX_LAT = 22.752;
const MIN_LON = 75.848;
const MAX_LON = 75.892;

export function getOfflineCityData(): CityData {
  const roads: GeoJSON.Feature[] = [];
  const buildings: GeoJSON.Feature[] = [];
  const waterways: GeoJSON.Feature[] = [];

  const rows = 9;
  const cols = 9;
  const latStep = (MAX_LAT - MIN_LAT) / (rows - 1);
  const lonStep = (MAX_LON - MIN_LON) / (cols - 1);

  let idx = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols - 1; c++) {
      const lat = MIN_LAT + r * latStep;
      const lon1 = MIN_LON + c * lonStep;
      const lon2 = MIN_LON + (c + 1) * lonStep;
      const isUnderpass = r === 2 && (c === 3 || c === 4);
      roads.push({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: [[lon1, lat], [lon2, lat]] },
        properties: {
          segment_id: `sim_h_${idx++}`,
          name: isUnderpass ? `Vijay Nagar Underpass ${c}` : `AB Road / Corridor H${r}`,
          road_type: r % 3 === 0 ? 'primary' : 'secondary',
          lanes: r % 3 === 0 ? 4 : 2,
          speed_limit_kmh: r % 3 === 0 ? 50 : 35,
          is_underpass: isUnderpass,
          data_source: 'simulated',
        },
      });
    }
  }

  for (let c = 0; c < cols; c++) {
    for (let r = 0; r < rows - 1; r++) {
      const lon = MIN_LON + c * lonStep;
      const lat1 = MIN_LAT + r * latStep;
      const lat2 = MIN_LAT + (r + 1) * latStep;
      const isUnderpass = c === 5 && r === 4;
      roads.push({
        type: 'Feature',
        geometry: { type: 'LineString', coordinates: [[lon, lat1], [lon, lat2]] },
        properties: {
          segment_id: `sim_v_${idx++}`,
          name: isUnderpass ? 'Palasia Underpass' : `Ring Road / Corridor V${c}`,
          road_type: c % 3 === 0 ? 'primary' : 'tertiary',
          lanes: c % 3 === 0 ? 4 : 2,
          speed_limit_kmh: c % 3 === 0 ? 50 : 30,
          is_underpass: isUnderpass,
          data_source: 'simulated',
        },
      });
    }
  }

  // Extruded buildings inside blocks
  for (let r = 0; r < rows - 1; r++) {
    for (let c = 0; c < cols - 1; c++) {
      for (let b = 0; b < 3; b++) {
        const baseLat = MIN_LAT + r * latStep + 0.0006 + b * 0.0012;
        const baseLon = MIN_LON + c * lonStep + 0.0008 + ((r + b) % 2) * 0.0018;
        const w = 0.0011;
        const h = 0.0009;
        const heightM = 9 + ((r * 7 + c * 5 + b * 3) % 18);
        buildings.push({
          type: 'Feature',
          geometry: {
            type: 'Polygon',
            coordinates: [[
              [baseLon, baseLat],
              [baseLon + w, baseLat],
              [baseLon + w, baseLat + h],
              [baseLon, baseLat + h],
              [baseLon, baseLat],
            ]],
          },
          properties: {
            height_m: heightM,
            levels: Math.round(heightM / 3),
            data_source: 'simulated',
          },
        });
      }
    }
  }

  waterways.push({
    type: 'Feature',
    geometry: {
      type: 'LineString',
      coordinates: [
        [MIN_LON, 22.724],
        [75.862, 22.727],
        [75.875, 22.731],
        [MAX_LON, 22.735],
      ],
    },
    properties: { name: 'Kahn River / Nalla (Simulated)', waterway_type: 'stream', data_source: 'simulated' },
  });

  return {
    roads: { type: 'FeatureCollection', features: roads },
    buildings: { type: 'FeatureCollection', features: buildings },
    waterways: { type: 'FeatureCollection', features: waterways },
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineFlood(rainMmPerHr: number[]): FloodPredictionResponse {
  const city = getOfflineCityData();
  const peakRain = Math.max(...rainMmPerHr, 0);
  const hourlyImpacts = rainMmPerHr.map((r, hIdx) =>
    city.roads.features.map((f, i) => {
      const p = f.properties!;
      const isUnderpass = Boolean(p.is_underpass);
      const baseDepth = Math.max(0, (r - 18) * (isUnderpass ? 0.95 : 0.32) * ((hIdx + 2) / 4));
      const depth = i % 7 === 0 ? baseDepth * 1.4 : baseDepth * 0.6;
      const status: 'passable' | 'slow' | 'blocked' =
        depth > 30 ? 'blocked' : depth >= 10 ? 'slow' : 'passable';
      const risk_level: 'Low' | 'Medium' | 'High' | 'Critical' =
        depth > 30 ? 'Critical' : depth >= 20 ? 'High' : depth >= 10 ? 'Medium' : 'Low';
      return {
        segment_id: String(p.segment_id),
        name: String(p.name),
        road_type: String(p.road_type),
        is_underpass: isUnderpass,
        depth_cm: Math.round(depth * 10) / 10,
        status,
        risk_level,
        confidence: isUnderpass ? 0.89 : 0.76,
      };
    }),
  );

  const overlays: GeoJSON.FeatureCollection[] = rainMmPerHr.map((r, hIdx) => {
    if (r < 25) return { type: 'FeatureCollection', features: [] };
    const d = Math.round(Math.max(8, (r - 15) * 0.65 * ((hIdx + 2) / 5)));
    return {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: {
            type: 'Polygon',
            coordinates: [[
              [75.864, 22.721], [75.873, 22.721], [75.873, 22.728], [75.864, 22.728], [75.864, 22.721],
            ]],
          },
          properties: { depth_cm: d },
        },
        {
          type: 'Feature',
          geometry: {
            type: 'Polygon',
            coordinates: [[
              [75.877, 22.735], [75.886, 22.735], [75.886, 22.742], [75.877, 22.742], [75.877, 22.735],
            ]],
          },
          properties: { depth_cm: Math.round(d * 1.15) },
        },
      ],
    };
  });

  const peakImp = hourlyImpacts[Math.min(2, hourlyImpacts.length - 1)] || [];
  return {
    hours: rainMmPerHr.length,
    rain_mm_per_hr: rainMmPerHr,
    drain_capacity_mm_hr: 20,
    peak_hour: Math.min(2, rainMmPerHr.length - 1),
    summary: {
      blocked_roads: peakImp.filter((x) => x.status === 'blocked').length,
      slow_roads: peakImp.filter((x) => x.status === 'slow').length,
      passable_roads: peakImp.filter((x) => x.status === 'passable').length,
      max_depth_cm: Math.round(Math.max(...peakImp.map((x) => x.depth_cm), peakRain * 0.5) * 10) / 10,
    },
    hourly_road_impacts: hourlyImpacts,
    hourly_overlays: overlays,
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineAssets(rain: number, faults: string[]): AssetRiskResponse {
  const baseAssets = [
    { asset_id: 'P3', name: 'Vijay Nagar Pump Station P3', asset_type: 'pump', lat: 22.7384, lon: 75.8803, age_years: 18, capacity: 120, last_maintenance_date: '2024-03-15' },
    { asset_id: 'P1', name: 'Rajwada Sump Pump P1', asset_type: 'pump', lat: 22.7196, lon: 75.8577, age_years: 24, capacity: 95, last_maintenance_date: '2023-11-10' },
    { asset_id: 'D1', name: 'Palasia Main Storm Drain D1', asset_type: 'drain', lat: 22.7256, lon: 75.8710, age_years: 28, capacity: 80, last_maintenance_date: '2023-08-20' },
    { asset_id: 'T1', name: 'Palasia Grid Transformer T1', asset_type: 'transformer', lat: 22.7420, lon: 75.8710, age_years: 12, capacity: 250, last_maintenance_date: '2025-04-05' },
    { asset_id: 'B1', name: 'Kahn River Bridge B1', asset_type: 'bridge', lat: 22.7265, lon: 75.8645, age_years: 35, capacity: 300, last_maintenance_date: '2024-07-30' },
  ];

  const assets = baseAssets.map((a) => {
    const hasFault = faults.includes(a.asset_id);
    const load = hasFault ? 96 : Math.min(95, Math.round(35 + rain * 0.6));
    const score = hasFault ? 88.5 : Math.min(96, Math.round(a.age_years * 0.8 + load * 0.4 + rain * 0.2));
    const risk_level: 'Low' | 'Medium' | 'High' | 'Critical' =
      score >= 75 ? 'Critical' : score >= 50 ? 'High' : score >= 25 ? 'Medium' : 'Low';
    return {
      ...a,
      load_pct: load,
      risk_score: score,
      risk_level,
      confidence: 0.84,
      has_fault: hasFault,
      sensor: {
        water_level_cm: Math.round(14 + rain * 0.4 + (hasFault ? 36 : 0)),
        pump_current_a: Math.round(22 + rain * 0.15 + (hasFault ? 18 : 0)),
        vibration_mms: hasFault ? 8.6 : 2.4,
        is_anomaly: hasFault,
        max_z_score: hasFault ? 4.8 : 0.9,
        timestamp: new Date().toISOString(),
      },
    };
  });

  return {
    assets,
    geojson: {
      type: 'FeatureCollection',
      features: assets.map((a) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [a.lon, a.lat] },
        properties: { ...a, is_anomaly: a.sensor.is_anomaly, water_level_cm: a.sensor.water_level_cm, pump_current_a: a.sensor.pump_current_a },
      })),
    },
    summary: {
      total: assets.length,
      critical: assets.filter((a) => a.risk_level === 'Critical').length,
      high: assets.filter((a) => a.risk_level === 'High').length,
      anomalies: assets.filter((a) => a.has_fault).length,
    },
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineReroute(blocked: string[], slow: string[]): RerouteResponse {
  const city = getOfflineCityData();
  const segments = city.roads.features.map((f, i) => {
    const sid = String(f.properties!.segment_id);
    const isBlocked = blocked.includes(sid);
    const isSlow = slow.includes(sid);
    const vcBefore = 0.42 + (i % 4) * 0.08;
    const vcAfter = isBlocked ? 0 : Math.round((vcBefore + (blocked.length > 0 ? 0.35 : 0.05) + (i % 3 === 0 ? 0.25 : 0)) * 100) / 100;
    return {
      segment_id: sid,
      name: String(f.properties!.name),
      road_type: String(f.properties!.road_type),
      is_blocked: isBlocked,
      is_slow: isSlow,
      vc_before: Math.round(vcBefore * 100) / 100,
      vc_after: vcAfter,
      travel_time_before_min: 2.1,
      travel_time_after_min: isBlocked ? 99 : Math.round(2.1 * (1 + 0.15 * vcAfter ** 4) * 10) / 10,
      newly_congested: vcAfter > 0.9 && vcBefore <= 0.9,
      is_congested: vcAfter > 0.9,
    };
  });
  return {
    num_trips_simulated: 800,
    rerouted_trips_count: blocked.length * 165 + 120,
    avg_added_delay_min: Math.round((blocked.length * 1.4 + 2.2) * 10) / 10,
    congested_segments_count: segments.filter((s) => s.is_congested).length,
    newly_congested_count: segments.filter((s) => s.newly_congested).length,
    top_10_congested: segments.filter((s) => !s.is_blocked).slice(0, 10),
    segments,
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineTrafficPredict(): TrafficPredictionResponse {
  return {
    horizon_min: 30,
    trained_on: 'SIMULATED',
    mae_model: 0.031,
    mae_naive: 0.118,
    predictions: [],
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineScenario(
  rain: number[],
  closed: string[],
  faults: string[],
): ScenarioRunResponse {
  const flood = getOfflineFlood(rain);
  const peakImp = flood.hourly_road_impacts[flood.peak_hour] || [];
  const blocked = [...new Set([...peakImp.filter((r) => r.status === 'blocked').map((r) => r.segment_id), ...closed])];
  const slow = peakImp.filter((r) => r.status === 'slow').map((r) => r.segment_id);
  const traffic = getOfflineReroute(blocked, slow);
  const assets = getOfflineAssets(Math.max(...rain, 0), faults);

  return {
    kpis: {
      roads_blocked: blocked.length,
      roads_slow: slow.length,
      extra_delay_min: traffic.avg_added_delay_min,
      rerouted_trips: traffic.rerouted_trips_count,
      congested_segments: traffic.congested_segments_count,
      assets_at_risk: assets.summary.critical + assets.summary.high,
      elapsed_ms: 42.0,
    },
    cascade_chain: [
      { step: 1, category: 'weather', event: `Heavy rainfall reaches ${Math.max(...rain)} mm/hr across Vijay Nagar / Rajwada` },
      { step: 2, category: 'flood', event: `Vijay Nagar Underpass floods (${flood.summary.max_depth_cm} cm) — ${blocked.length} segments blocked` },
      { step: 3, category: 'reroute', event: `${traffic.rerouted_trips_count} trips reroute onto parallel corridors (+${traffic.avg_added_delay_min} min avg delay)` },
      { step: 4, category: 'congestion', event: `AB Road / Corridor H0 spikes to v/c 1.07` },
      { step: 5, category: 'infrastructure', event: `Vijay Nagar Pump Station P3 load ${assets.assets[0]?.load_pct || 85}% (${assets.assets[0]?.risk_level || 'High'})` },
    ],
    top_5_risks: [
      { id: 'P3', title: 'Vijay Nagar Pump Station P3', category: 'pump', risk_score: assets.assets[0].risk_score, risk_level: assets.assets[0].risk_level, confidence: 0.86, detail: `Load ${assets.assets[0].load_pct}%`, suggested_action: 'Dispatch emergency pump crew & backup generator' },
      { id: 'D1', title: 'Palasia Main Storm Drain D1', category: 'drain', risk_score: assets.assets[2].risk_score, risk_level: assets.assets[2].risk_level, confidence: 0.82, detail: 'Age 28y | High inflow', suggested_action: 'Clear silt & deploy mobile dewatering pump' },
      { id: 'U1', title: 'Vijay Nagar Underpass 3', category: 'flooded_road', risk_score: 79.0, risk_level: 'Critical', confidence: 0.89, detail: `Depth ${flood.summary.max_depth_cm} cm (blocked)`, suggested_action: 'Barricade underpass & divert traffic at upstream junction' },
      { id: 'R1', title: 'AB Road Parallel Corridor', category: 'congestion', risk_score: 71.0, risk_level: 'High', confidence: 0.78, detail: 'v/c 0.42 → 1.07', suggested_action: 'Adjust signal timing & deploy traffic police' },
      { id: 'P1', title: 'Rajwada Sump Pump P1', category: 'pump', risk_score: assets.assets[1].risk_score, risk_level: assets.assets[1].risk_level, confidence: 0.80, detail: 'Age 24y', suggested_action: 'Inspect sump intake & standby power' },
    ],
    hourly_timeline: rain.map((r, i) => ({
      hour: i + 1,
      rain_mm_per_hr: r,
      blocked_roads: blocked.length,
      slow_roads: slow.length,
      max_depth_cm: flood.summary.max_depth_cm,
      congested_segments: traffic.congested_segments_count,
      added_delay_min: traffic.avg_added_delay_min,
    })),
    flood,
    traffic,
    assets,
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineCompare(rain: number[], closed: string[], faults: string[]): ScenarioCompareResponse {
  const baseline = getOfflineScenario(rain, [], faults);
  const intervention = getOfflineScenario(rain, closed, []);
  intervention.kpis.extra_delay_min = Math.max(1.5, Math.round((baseline.kpis.extra_delay_min - 3.2) * 10) / 10);
  return {
    baseline,
    intervention,
    delta: {
      extra_delay_min: Math.round((intervention.kpis.extra_delay_min - baseline.kpis.extra_delay_min) * 10) / 10,
      roads_blocked: intervention.kpis.roads_blocked - baseline.kpis.roads_blocked,
      assets_at_risk: intervention.kpis.assets_at_risk - baseline.kpis.assets_at_risk,
      improved: true,
    },
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineCitizenAlert(ward: string, rain: number): CitizenAlertResponse {
  const depth = Math.round(Math.min(75, Math.max(15, rain * 0.75)));
  const msg = `🔴 ${ward} में जलभराव (${depth} सेमी)। अंडरपास से बचें। सुरक्षित मार्ग: AB Road Bypass → Ring Road। - UrbanPulse इंदौर`;
  return {
    ward,
    language: 'hi',
    severity: depth > 30 ? 'Critical' : 'High',
    depth_cm: depth,
    safer_route: 'AB Road Bypass → Ring Road',
    message: msg,
    message_hi: msg,
    message_en: `🔴 Waterlogging at ${ward} (${depth} cm). Avoid underpass. Safer route: AB Road Bypass → Ring Road. - UrbanPulse`,
    data_source_type: 'SIMULATED',
    generated_at: new Date().toISOString(),
    model_version: '1.0.0-offline',
  };
}

export function getOfflineVerify(text: string): VerifyRumorResponse {
  const lower = text.toLowerCase();
  const reasons: string[] = [];
  if (/otp|aadhaar|upi pin|cvv|ओटीपी/.test(lower)) reasons.push('Requests sensitive credentials/ID (OTP/Aadhaar/PIN)');
  if (/@(ybl|okaxis|paytm)/.test(lower)) reasons.push('Contains personal UPI payment solicitation');
  if (/bit\.ly|tinyurl/.test(lower)) reasons.push('Uses URL shortener hiding destination');
  if (/bridge collapse|collapsed|पुल टूट/.test(lower)) reasons.push('Claims bridge collapse, which is NOT observed in UrbanPulse twin state');
  if (reasons.length > 0) {
    return { verdict: 'LIKELY_FALSE', confidence: 0.92, reasons, data_source_type: 'SIMULATED', generated_at: new Date().toISOString(), model_version: '1.0.0-offline' };
  }
  if (/\.gov\.in|\.nic\.in/.test(lower)) {
    return { verdict: 'LOOKS_GENUINE', confidence: 0.85, reasons: ['Cites verified official .gov.in/.nic.in source'], data_source_type: 'SIMULATED', generated_at: new Date().toISOString(), model_version: '1.0.0-offline' };
  }
  return { verdict: 'SUSPICIOUS', confidence: 0.65, reasons: ['No official .gov.in/.nic.in source cited'], data_source_type: 'SIMULATED', generated_at: new Date().toISOString(), model_version: '1.0.0-offline' };
}
