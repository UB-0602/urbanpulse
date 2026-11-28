"""API routes for the digital twin city model."""

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from geoalchemy2.shape import to_shape

from app.db import get_db
from app.config import settings
from app.models.city import (
    RoadSegment, Building, Waterway, DrainageFeature,
    CityDataResponse,
)
from app.services.ingest.osm import OSMIngester
from app.services.ingest.dem import DEMIngester

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/twin", tags=["Digital Twin"])

MODEL_VERSION = "0.1.0"


def _feature_from_road(road: RoadSegment) -> dict:
    """Convert a RoadSegment to a GeoJSON Feature."""
    geom = to_shape(road.geometry)
    return {
        "type": "Feature",
        "geometry": geom.__geo_interface__,
        "properties": {
            "id": road.id,
            "segment_id": road.segment_id,
            "name": road.name,
            "road_type": road.road_type,
            "lanes": road.lanes,
            "speed_limit_kmh": road.speed_limit_kmh,
            "length_m": road.length_m,
            "mean_elevation_m": road.mean_elevation_m,
            "min_elevation_m": road.min_elevation_m,
            "is_underpass": road.is_underpass,
            "data_source": road.data_source,
        },
    }


def _feature_from_building(bldg: Building) -> dict:
    """Convert a Building to a GeoJSON Feature."""
    geom = to_shape(bldg.geometry)
    return {
        "type": "Feature",
        "geometry": geom.__geo_interface__,
        "properties": {
            "id": bldg.id,
            "osm_id": bldg.osm_id,
            "height_m": bldg.height_m,
            "levels": bldg.levels,
            "data_source": bldg.data_source,
        },
    }


def _feature_from_waterway(ww: Waterway) -> dict:
    """Convert a Waterway to a GeoJSON Feature."""
    geom = to_shape(ww.geometry)
    return {
        "type": "Feature",
        "geometry": geom.__geo_interface__,
        "properties": {
            "id": ww.id,
            "osm_id": ww.osm_id,
            "name": ww.name,
            "waterway_type": ww.waterway_type,
            "data_source": ww.data_source,
        },
    }


def _safe_query_all(db: Session, model):
    """Query all rows or return None if database is unreachable."""
    try:
        return db.query(model).all()
    except Exception as exc:
        logger.warning("Database query skipped (%s); using simulated fallback.", exc)
        return None


def _safe_count(db: Session, model) -> int:
    try:
        return db.query(model).count()
    except Exception:
        return 0


def _fallback_roads_geojson() -> list[dict]:
    from app.services.traffic.graph import build_fallback_graph

    G = build_fallback_graph()
    seen: set[str] = set()
    feats = []
    for u, v, data in G.edges(data=True):
        sid = data.get("segment_id")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        feats.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[u[0], u[1]], [v[0], v[1]]]},
            "properties": {
                "id": sid,
                "segment_id": sid,
                "name": data.get("name"),
                "road_type": data.get("road_type", "secondary"),
                "lanes": data.get("lanes", 2),
                "speed_limit_kmh": data.get("speed_limit_kmh", 40.0),
                "length_m": data.get("length_m", 100.0),
                "is_underpass": bool(data.get("is_underpass", False)),
                "data_source": "simulated",
            },
        })
    return feats


def _fallback_buildings_geojson() -> list[dict]:
    """Generate simulated extruded building footprints inside grid blocks when DB is offline."""
    north, south, east, west = settings.bbox_tuple
    n = 8
    lat_step = (north - south) / (n - 1)
    lon_step = (east - west) / (n - 1)
    feats = []
    for r in range(n - 1):
        for c in range(n - 1):
            for b in range(3):
                base_lat = south + r * lat_step + lat_step * (0.14 + b * 0.25)
                base_lon = west + c * lon_step + lon_step * (0.15 + ((r + b) % 2) * 0.35)
                w = lon_step * 0.28
                h = lat_step * 0.18
                height_m = float(9 + ((r * 7 + c * 5 + b * 3) % 18))
                feats.append({
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [base_lon, base_lat],
                            [base_lon + w, base_lat],
                            [base_lon + w, base_lat + h],
                            [base_lon, base_lat + h],
                            [base_lon, base_lat],
                        ]],
                    },
                    "properties": {
                        "id": f"sim_bldg_{r}_{c}_{b}",
                        "height_m": height_m,
                        "levels": round(height_m / 3),
                        "data_source": "simulated",
                    },
                })
    return feats


def _fallback_waterways_geojson() -> list[dict]:
    """Generate simulated Kanh River / drainage nalla geometry when DB is offline."""
    north, south, east, west = settings.bbox_tuple
    mid_lat = (north + south) / 2
    return [{
        "type": "Feature",
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [west, mid_lat - 0.004],
                [west + (east - west) * 0.35, mid_lat],
                [west + (east - west) * 0.70, mid_lat + 0.003],
                [east, mid_lat + 0.006],
            ],
        },
        "properties": {
            "id": "sim_ww_1",
            "name": "Kanh River / Nalla (Simulated)",
            "waterway_type": "stream",
            "data_source": "simulated",
        },
    }]


@router.get("/city")
def get_city_data(
    layers: str = Query(default="roads,buildings,waterways", description="Comma-separated layers to include"),
    db: Session = Depends(get_db),
) -> dict:
    """
    Get the full city model as GeoJSON feature collections.
    
    Layers: roads, buildings, waterways (comma-separated).
    """
    layer_list = [l.strip() for l in layers.split(",")]
    
    result = {
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
    
    if "roads" in layer_list:
        roads = _safe_query_all(db, RoadSegment)
        if roads is None:
            result["roads"] = {"type": "FeatureCollection", "features": _fallback_roads_geojson()}
            result["data_source_type"] = "SIMULATED"
        else:
            result["roads"] = {
                "type": "FeatureCollection",
                "features": [_feature_from_road(r) for r in roads],
            }
    else:
        result["roads"] = {"type": "FeatureCollection", "features": []}
    
    if "buildings" in layer_list:
        buildings = _safe_query_all(db, Building)
        result["buildings"] = {
            "type": "FeatureCollection",
            "features": _fallback_buildings_geojson() if buildings is None else [_feature_from_building(b) for b in buildings],
        }
    else:
        result["buildings"] = {"type": "FeatureCollection", "features": []}
    
    if "waterways" in layer_list:
        waterways = _safe_query_all(db, Waterway)
        result["waterways"] = {
            "type": "FeatureCollection",
            "features": _fallback_waterways_geojson() if waterways is None else [_feature_from_waterway(w) for w in waterways],
        }
    else:
        result["waterways"] = {"type": "FeatureCollection", "features": []}
    
    return result


@router.get("/roads")
def get_roads(db: Session = Depends(get_db)) -> dict:
    """Get road segments as a GeoJSON FeatureCollection."""
    roads = _safe_query_all(db, RoadSegment)
    features = _fallback_roads_geojson() if roads is None else [_feature_from_road(r) for r in roads]
    return {
        "type": "FeatureCollection",
        "features": features,
        "data_source_type": "SIMULATED" if roads is None else settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.get("/buildings")
def get_buildings(db: Session = Depends(get_db)) -> dict:
    """Get buildings as a GeoJSON FeatureCollection."""
    buildings = _safe_query_all(db, Building)
    return {
        "type": "FeatureCollection",
        "features": [_feature_from_building(b) for b in buildings] if buildings else [],
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)) -> dict:
    """Get statistics about the ingested city data."""
    return {
        "total_roads": _safe_count(db, RoadSegment),
        "total_buildings": _safe_count(db, Building),
        "total_waterways": _safe_count(db, Waterway),
        "total_drains": _safe_count(db, DrainageFeature),
        "bbox": {
            "min_lat": settings.bbox_min_lat,
            "min_lon": settings.bbox_min_lon,
            "max_lat": settings.bbox_max_lat,
            "max_lon": settings.bbox_max_lon,
        },
        "data_mode": settings.data_mode,
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.post("/ingest")
def trigger_ingest(
    force: bool = Query(default=False, description="Force re-ingestion even if data exists"),
    db: Session = Depends(get_db),
) -> dict:
    """
    Trigger data ingestion from OpenStreetMap and DEM sources.
    
    Idempotent: skips if data already exists unless force=true.
    """
    if not force:
        road_count = db.query(RoadSegment).count()
        if road_count > 0:
            return {
                "status": "skipped",
                "message": f"Data already exists ({road_count} roads). Use force=true to re-ingest.",
                "data_source_type": settings.data_mode.upper(),
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "model_version": MODEL_VERSION,
            }
    
    # Clear existing data if forcing
    if force:
        db.query(DrainageFeature).delete()
        db.query(Waterway).delete()
        db.query(Building).delete()
        db.query(RoadSegment).delete()
        db.commit()
    
    # Run OSM ingestion
    osm = OSMIngester(settings.bbox_tuple)
    osm_summary = osm.run_all(db)
    
    # Run DEM ingestion
    dem = DEMIngester(settings.bbox_tuple)
    dem_summary = dem.run()
    
    return {
        "status": "completed",
        "osm": osm_summary,
        "dem": dem_summary,
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }
