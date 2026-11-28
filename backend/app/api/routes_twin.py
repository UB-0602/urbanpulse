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
        roads = db.query(RoadSegment).all()
        result["roads"] = {
            "type": "FeatureCollection",
            "features": [_feature_from_road(r) for r in roads],
        }
    else:
        result["roads"] = {"type": "FeatureCollection", "features": []}
    
    if "buildings" in layer_list:
        buildings = db.query(Building).all()
        result["buildings"] = {
            "type": "FeatureCollection",
            "features": [_feature_from_building(b) for b in buildings],
        }
    else:
        result["buildings"] = {"type": "FeatureCollection", "features": []}
    
    if "waterways" in layer_list:
        waterways = db.query(Waterway).all()
        result["waterways"] = {
            "type": "FeatureCollection",
            "features": [_feature_from_waterway(w) for w in waterways],
        }
    else:
        result["waterways"] = {"type": "FeatureCollection", "features": []}
    
    return result


@router.get("/roads")
def get_roads(db: Session = Depends(get_db)) -> dict:
    """Get road segments as a GeoJSON FeatureCollection."""
    roads = db.query(RoadSegment).all()
    return {
        "type": "FeatureCollection",
        "features": [_feature_from_road(r) for r in roads],
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.get("/buildings")
def get_buildings(db: Session = Depends(get_db)) -> dict:
    """Get buildings as a GeoJSON FeatureCollection."""
    buildings = db.query(Building).all()
    return {
        "type": "FeatureCollection",
        "features": [_feature_from_building(b) for b in buildings],
        "data_source_type": settings.data_mode.upper(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model_version": MODEL_VERSION,
    }


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)) -> dict:
    """Get statistics about the ingested city data."""
    return {
        "total_roads": db.query(RoadSegment).count(),
        "total_buildings": db.query(Building).count(),
        "total_waterways": db.query(Waterway).count(),
        "total_drains": db.query(DrainageFeature).count(),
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
