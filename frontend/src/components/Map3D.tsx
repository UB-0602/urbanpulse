/**
 * 3D Map view of the city district using MapLibre GL JS.
 * Shows extruded buildings, colored roads, and waterways.
 */
import React, { useEffect, useRef, useState, useCallback } from 'react';
import maplibregl from 'maplibre-gl';
import { useCityData, useIngest } from '@/hooks/useCityData';
import { useAppStore } from '@/store';

// Map style URLs
const DARK_STYLE =
  'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';
const LIGHT_STYLE =
  'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json';

// Road width by type
const ROAD_WIDTHS: Record<string, number> = {
  motorway: 6,
  trunk: 5,
  primary: 4,
  secondary: 3,
  tertiary: 2.5,
  residential: 2,
  unclassified: 1.5,
  service: 1,
};

// Road color by default status (green = clear)
const ROAD_COLOR_DEFAULT = '#22c55e';

interface Map3DProps {
  darkMode: boolean;
}

export const Map3D: React.FC<Map3DProps> = ({ darkMode }) => {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const isInitialStyle = useRef(true);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [styleVersion, setStyleVersion] = useState(0);

  const { data: cityData, isLoading, error, refetch } = useCityData();
  const ingestMutation = useIngest();
  const {
    setCityDataLoaded,
    setDataSourceType,
    setLastUpdate,
    floodPrediction,
    selectedHour,
    rerouteResult,
    trafficViewMode,
    assetRiskData,
    closeRoadMode,
    toggleClosedSegment,
  } = useAppStore();

  const recenterMap = () => {
    map.current?.flyTo({
      center: [75.870, 22.730],
      zoom: 14,
      pitch: 45,
      bearing: -17,
      duration: 800,
    });
  };

  // Initialize map
  useEffect(() => {
    if (!mapContainer.current || map.current) return;

    const m = new maplibregl.Map({
      container: mapContainer.current,
      style: darkMode ? DARK_STYLE : LIGHT_STYLE,
      center: [75.870, 22.730], // Indore center
      zoom: 14,
      pitch: 45,
      bearing: -17,
      antialias: true,
    });

    m.addControl(new maplibregl.NavigationControl(), 'top-right');
    m.addControl(
      new maplibregl.ScaleControl({ maxWidth: 200, unit: 'metric' }),
      'bottom-right',
    );

    m.on('load', () => {
      setMapLoaded(true);
    });

    map.current = m;

    return () => {
      m.remove();
      map.current = null;
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Update style on dark mode change (skip first mount)
  useEffect(() => {
    if (!map.current) return;
    if (isInitialStyle.current) {
      isInitialStyle.current = false;
      return;
    }
    map.current.setStyle(darkMode ? DARK_STYLE : LIGHT_STYLE);
    map.current.once('style.load', () => {
      if (cityData) addDataLayers(cityData);
      setStyleVersion((v) => v + 1);
    });
  }, [darkMode]); // eslint-disable-line react-hooks/exhaustive-deps

  // Add data layers when city data loads
  const addDataLayers = useCallback(
    (data: typeof cityData) => {
      const m = map.current;
      if (!m || !data) return;

      // Remove existing sources/layers if present
      const layerIds = [
        'buildings-3d',
        'roads-line',
        'roads-line-casing',
        'waterways-line',
      ];
      for (const id of layerIds) {
        if (m.getLayer(id)) m.removeLayer(id);
      }
      for (const id of ['buildings', 'roads', 'waterways']) {
        if (m.getSource(id)) m.removeSource(id);
      }

      // Add buildings source + 3D extrusion layer
      if (data.buildings?.features?.length) {
        m.addSource('buildings', {
          type: 'geojson',
          data: data.buildings,
        });

        m.addLayer({
          id: 'buildings-3d',
          type: 'fill-extrusion',
          source: 'buildings',
          paint: {
            'fill-extrusion-color': darkMode ? '#4a90d9' : '#6ba3e8',
            'fill-extrusion-height': ['get', 'height_m'],
            'fill-extrusion-base': 0,
            'fill-extrusion-opacity': 0.7,
          },
        });
      }

      // Add roads source + line layer
      if (data.roads?.features?.length) {
        m.addSource('roads', {
          type: 'geojson',
          data: data.roads,
        });

        // Road casing (outline)
        m.addLayer({
          id: 'roads-line-casing',
          type: 'line',
          source: 'roads',
          paint: {
            'line-color': darkMode ? '#111827' : '#d1d5db',
            'line-width': [
              'match',
              ['get', 'road_type'],
              'motorway', 8,
              'trunk', 7,
              'primary', 6,
              'secondary', 5,
              'tertiary', 4,
              'residential', 3,
              2.5,
            ],
            'line-opacity': 0.6,
          },
          layout: {
            'line-cap': 'round',
            'line-join': 'round',
          },
        });

        // Road fill (colored by congestion or flood status if available, else default)
        m.addLayer({
          id: 'roads-line',
          type: 'line',
          source: 'roads',
          paint: {
            'line-color': [
              'match',
              ['get', 'traffic_status'],
              'blocked', '#111827',
              'congested', '#ef4444',
              'moderate', '#f97316',
              'free', '#22c55e',
              [
                'match',
                ['get', 'flood_status'],
                'blocked', '#111827',
                'slow', '#eab308',
                'passable', '#22c55e',
                [
                  'case',
                  ['==', ['get', 'is_underpass'], true],
                  '#a855f7',
                  ROAD_COLOR_DEFAULT,
                ],
              ],
            ],
            'line-width': [
              'match',
              ['get', 'road_type'],
              'motorway', 7,
              'trunk', 6,
              'primary', 5,
              'secondary', 3.8,
              'tertiary', 3,
              'residential', 2.5,
              2,
            ],
            'line-opacity': 0.95,
          },
          layout: {
            'line-cap': 'round',
            'line-join': 'round',
          },
        });

        // Click handler for roads (supports closeRoadMode toggle or popup)
        m.on('click', 'roads-line', (e) => {
          if (!e.features?.length) return;
          const props = e.features[0].properties;
          if (useAppStore.getState().closeRoadMode && props.segment_id) {
            toggleClosedSegment(String(props.segment_id));
            return;
          }
          new maplibregl.Popup()
            .setLngLat(e.lngLat)
            .setHTML(
              `<div class="text-sm">
                <strong>${props.name || 'Unnamed Road'}</strong><br/>
                Type: ${props.road_type}<br/>
                Lanes: ${props.lanes}<br/>
                Speed: ${props.speed_limit_kmh} km/h<br/>
                ${props.is_underpass === 'true' || props.is_underpass === true ? '🚇 Underpass<br/>' : ''}
                ${props.flood_status ? `💧 Flood: <strong>${props.flood_status.toUpperCase()}</strong> (${props.depth_cm} cm, ${props.risk_level} risk, conf ${Math.round((props.confidence || 0) * 100)}%)<br/>` : ''}
                ${props.vc_ratio !== undefined ? `🚗 Traffic v/c: <strong>${props.vc_ratio}</strong> (${props.traffic_status})<br/>` : ''}
                <span class="text-xs opacity-70">Source: ${props.data_source}</span>
              </div>`,
            )
            .addTo(m);
        });

        // Hover cursor
        m.on('mouseenter', 'roads-line', () => {
          m.getCanvas().style.cursor = 'pointer';
        });
        m.on('mouseleave', 'roads-line', () => {
          m.getCanvas().style.cursor = '';
        });
      }

      // Add waterways
      if (data.waterways?.features?.length) {
        m.addSource('waterways', {
          type: 'geojson',
          data: data.waterways,
        });

        m.addLayer({
          id: 'waterways-line',
          type: 'line',
          source: 'waterways',
          paint: {
            'line-color': '#3b82f6',
            'line-width': 3,
            'line-dasharray': [3, 2],
            'line-opacity': 0.8,
          },
        });
      }
    },
    [darkMode],
  );

  // Add data when both map and data are ready
  useEffect(() => {
    if (mapLoaded && cityData) {
      addDataLayers(cityData);
      setCityDataLoaded(true);
      setDataSourceType(
        (cityData.data_source_type as 'LIVE' | 'HISTORICAL' | 'SIMULATED') ||
          'SIMULATED',
      );
      setLastUpdate(cityData.generated_at);
    }
  }, [mapLoaded, cityData, addDataLayers, setCityDataLoaded, setDataSourceType, setLastUpdate]);

  // Update flood overlay & road flood status when floodPrediction or selectedHour changes
  useEffect(() => {
    const m = map.current;
    if (!m || !mapLoaded || !floodPrediction) return;

    const hourIdx = Math.min(selectedHour, floodPrediction.hourly_overlays.length - 1);
    const overlayData = floodPrediction.hourly_overlays[hourIdx] || {
      type: 'FeatureCollection',
      features: [],
    };

    const existingOverlay = m.getSource('flood-overlay') as maplibregl.GeoJSONSource | undefined;
    if (existingOverlay) {
      existingOverlay.setData(overlayData);
    } else {
      m.addSource('flood-overlay', {
        type: 'geojson',
        data: overlayData,
      });
      // Insert flood water BELOW road grid & 3D buildings so streets stay visible on top
      const beforeLayer = m.getLayer('roads-line-casing')
        ? 'roads-line-casing'
        : m.getLayer('buildings-3d')
          ? 'buildings-3d'
          : undefined;
      m.addLayer(
        {
          id: 'flood-overlay-fill',
          type: 'fill',
          source: 'flood-overlay',
          paint: {
            'fill-color': [
              'interpolate',
              ['linear'],
              ['get', 'depth_cm'],
              10, '#60a5fa',
              25, '#3b82f6',
              45, '#1d4ed8',
            ],
            'fill-opacity': [
              'interpolate',
              ['linear'],
              ['get', 'depth_cm'],
              10, 0.24,
              30, 0.40,
              60, 0.56,
            ],
          },
        },
        beforeLayer,
      );
    }

    // Update road features with flood + traffic status
    const impacts = floodPrediction?.hourly_road_impacts[hourIdx] || [];
    const impactMap = new Map(impacts.map((imp) => [imp.segment_id, imp]));
    const trafficMap = new Map(
      (rerouteResult?.segments || []).map((seg) => [seg.segment_id, seg]),
    );
    const roadsSrc = m.getSource('roads') as maplibregl.GeoJSONSource | undefined;
    if (roadsSrc && cityData?.roads) {
      const updatedFeatures = cityData.roads.features.map((feat) => {
        const segId = feat.properties?.segment_id;
        const imp = segId ? impactMap.get(segId) : undefined;
        const traf = segId ? trafficMap.get(segId) : undefined;
        if (!imp && !traf) return feat;

        let trafficStatus: string | undefined;
        let vcRatio: number | undefined;
        if (traf) {
          vcRatio = trafficViewMode === 'before' ? traf.vc_before : traf.vc_after;
          if (traf.is_blocked && trafficViewMode === 'after') {
            trafficStatus = 'blocked';
          } else if (vcRatio > 0.9) {
            trafficStatus = 'congested';
          } else if (vcRatio >= 0.5) {
            trafficStatus = 'moderate';
          } else {
            trafficStatus = 'free';
          }
        }

        return {
          ...feat,
          properties: {
            ...feat.properties,
            ...(imp
              ? {
                  flood_status: imp.status,
                  depth_cm: imp.depth_cm,
                  risk_level: imp.risk_level,
                  confidence: imp.confidence,
                }
              : {}),
            ...(traf
              ? {
                  traffic_status: trafficStatus,
                  vc_ratio: vcRatio,
                }
              : {}),
          },
        };
      });
      roadsSrc.setData({ type: 'FeatureCollection', features: updatedFeatures });
    }
  }, [mapLoaded, styleVersion, floodPrediction, selectedHour, rerouteResult, trafficViewMode, cityData]);

  // Update infrastructure asset markers colored by risk level
  useEffect(() => {
    const m = map.current;
    if (!m || !mapLoaded || !assetRiskData?.geojson) return;

    const existing = m.getSource('assets') as maplibregl.GeoJSONSource | undefined;
    if (existing) {
      existing.setData(assetRiskData.geojson);
    } else {
      m.addSource('assets', {
        type: 'geojson',
        data: assetRiskData.geojson,
      });

      m.addLayer({
        id: 'assets-circle',
        type: 'circle',
        source: 'assets',
        paint: {
          'circle-radius': [
            'case',
            ['==', ['get', 'risk_level'], 'Critical'], 10,
            ['==', ['get', 'risk_level'], 'High'], 8,
            7,
          ],
          'circle-color': [
            'match',
            ['get', 'risk_level'],
            'Critical', '#ef4444',
            'High', '#f97316',
            'Medium', '#eab308',
            '#22c55e',
          ],
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff',
        },
      });

      m.on('click', 'assets-circle', (e) => {
        if (!e.features?.length) return;
        const p = e.features[0].properties;
        new maplibregl.Popup()
          .setLngLat(e.lngLat)
          .setHTML(
            `<div class="text-sm">
              <strong>${p.name}</strong> (${p.asset_id})<br/>
              Type: ${p.asset_type} | Age: ${p.age_years}y<br/>
              Risk: <strong>${p.risk_score}/100 (${p.risk_level})</strong><br/>
              Load: ${p.load_pct}% | Conf: ${Math.round((p.confidence || 0) * 100)}%<br/>
              ${p.is_anomaly === true || p.is_anomaly === 'true' ? '🚨 <strong>Sensor Anomaly Detected</strong><br/>' : ''}
              <span class="text-xs opacity-70">Water: ${p.water_level_cm}cm | Current: ${p.pump_current_a}A</span>
            </div>`,
          )
          .addTo(m);
      });

      m.on('mouseenter', 'assets-circle', () => {
        m.getCanvas().style.cursor = 'pointer';
      });
      m.on('mouseleave', 'assets-circle', () => {
        m.getCanvas().style.cursor = '';
      });
    }
  }, [mapLoaded, styleVersion, assetRiskData]);

  // Handle ingest click
  const handleIngest = async () => {
    try {
      await ingestMutation.mutateAsync(false);
      await refetch();
    } catch (err) {
      console.error('Ingest failed:', err);
    }
  };

  return (
    <div className="relative w-full h-full">
      {/* Map container */}
      <div ref={mapContainer} className="w-full h-full" />

      {/* Loading overlay */}
      {(isLoading || ingestMutation.isPending) && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/40 z-10">
          <div className="bg-gray-800 rounded-xl px-6 py-4 flex items-center gap-3 shadow-xl">
            <svg
              className="animate-spin h-5 w-5 text-blue-400"
              viewBox="0 0 24 24"
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
                fill="none"
              />
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
              />
            </svg>
            <span className="text-white font-medium">
              {ingestMutation.isPending
                ? 'Ingesting city data...'
                : 'Loading map data...'}
            </span>
          </div>
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="absolute top-4 left-1/2 -translate-x-1/2 z-10 bg-red-900/90 border border-red-700 rounded-lg px-4 py-3 text-white max-w-md">
          <p className="font-semibold">Failed to load city data</p>
          <p className="text-sm text-red-200 mt-1">{(error as Error).message}</p>
          <button
            onClick={() => refetch()}
            className="mt-2 px-3 py-1 bg-red-700 hover:bg-red-600 rounded text-sm font-medium transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {/* Empty state */}
      {!isLoading &&
        !error &&
        cityData &&
        !cityData.roads?.features?.length &&
        !cityData.buildings?.features?.length && (
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-10 bg-gray-800/95 border border-gray-600 rounded-xl px-8 py-6 text-center max-w-sm shadow-2xl">
            <div className="text-4xl mb-3">🏙️</div>
            <h3 className="text-white font-semibold text-lg">
              No City Data Loaded
            </h3>
            <p className="text-gray-300 text-sm mt-2">
              Click below to ingest OpenStreetMap data for Indore's Vijay Nagar /
              Rajwada district.
            </p>
            <button
              onClick={handleIngest}
              disabled={ingestMutation.isPending}
              className="mt-4 px-5 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-lg text-white font-medium transition-colors"
            >
              {ingestMutation.isPending ? 'Ingesting...' : '📥 Ingest City Data'}
            </button>
          </div>
        )}

      {/* Close Road Mode banner */}
      {closeRoadMode && (
        <div className="absolute top-3 left-1/2 -translate-x-1/2 z-20 px-4 py-2 rounded-full bg-amber-500 text-white text-xs font-semibold shadow-lg flex items-center gap-2">
          <span>🚧 Click any road on the map to close/reopen it</span>
          <button
            type="button"
            onClick={() => useAppStore.getState().toggleCloseRoadMode()}
            className="px-2 py-0.5 rounded-full bg-black/20 hover:bg-black/30 text-[11px]"
          >
            Done
          </button>
        </div>
      )}

      {/* Stats + Recenter pill */}
      {cityData &&
        (cityData.roads?.features?.length > 0 ||
          cityData.buildings?.features?.length > 0) && (
          <div className="absolute top-3 left-3 z-10 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200 dark:border-slate-700 rounded-xl px-3.5 py-2.5 text-xs shadow-lg space-y-1.5">
            <div className="flex items-center justify-between gap-4">
              <span className="font-bold text-slate-900 dark:text-white">
                📍 Indore District
              </span>
              <button
                type="button"
                onClick={recenterMap}
                className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 text-[11px] font-medium transition-colors"
                title="Reset camera to district center"
              >
                🎯 Reset View
              </button>
            </div>
            <div className="flex items-center gap-3 text-slate-600 dark:text-slate-300">
              <span>🛣️ {cityData.roads?.features?.length || 0}</span>
              <span>🏗️ {cityData.buildings?.features?.length || 0}</span>
              <span>💧 {cityData.waterways?.features?.length || 0}</span>
            </div>
          </div>
        )}

      {/* Compact color-blind-safe map legend */}
      <div className="hidden sm:flex items-center gap-3 absolute bottom-3 left-3 z-10 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-1.5 text-[11px] text-slate-700 dark:text-slate-200 shadow-lg">
        <span>🟢 Clear</span>
        <span>🟡 Slow</span>
        <span>🟠 Congested</span>
        <span>⬛ Blocked</span>
        <span>🟦 Flood</span>
        <span>🔴 Critical Asset</span>
      </div>
    </div>
  );
};
