"""SQLAlchemy ORM models and Pydantic response schemas for city data."""

import uuid
from typing import Any, Optional

from geoalchemy2 import Geometry
from pydantic import BaseModel
from sqlalchemy import Column, String, Float, Integer, Boolean

from app.db import Base


# ---------------------------------------------------------------------------
# SQLAlchemy ORM models
# ---------------------------------------------------------------------------

class RoadSegment(Base):
    """A single road segment in the city network."""

    __tablename__ = "road_segments"

    id: str = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    segment_id: str = Column(String, unique=True, nullable=False)
    name: Optional[str] = Column(String, nullable=True)
    road_type: str = Column(String, nullable=False, default="residential")
    lanes: int = Column(Integer, default=2)
    speed_limit_kmh: float = Column(Float, default=40.0)
    length_m: float = Column(Float, default=0.0)
    mean_elevation_m: Optional[float] = Column(Float, nullable=True)
    min_elevation_m: Optional[float] = Column(Float, nullable=True)
    is_underpass: bool = Column(Boolean, default=False)
    geometry = Column(Geometry("LINESTRING", srid=4326))
    data_source: str = Column(String, default="osm")


class Building(Base):
    """A building footprint with height information."""

    __tablename__ = "buildings"

    id: str = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    osm_id: Optional[str] = Column(String, nullable=True)
    height_m: float = Column(Float, default=9.0)
    levels: int = Column(Integer, default=3)
    geometry = Column(Geometry("POLYGON", srid=4326))
    data_source: str = Column(String, default="osm")


class Waterway(Base):
    """A waterway (river, stream, nalla, drain) in the city."""

    __tablename__ = "waterways"

    id: str = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    osm_id: Optional[str] = Column(String, nullable=True)
    name: Optional[str] = Column(String, nullable=True)
    waterway_type: str = Column(String, default="stream")
    geometry = Column(Geometry("LINESTRING", srid=4326))
    data_source: str = Column(String, default="osm")


class DrainageFeature(Base):
    """A drainage feature (storm drain, manhole, etc.)."""

    __tablename__ = "drainage_features"

    id: str = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    osm_id: Optional[str] = Column(String, nullable=True)
    drain_type: str = Column(String, default="storm_drain")
    capacity_mm_hr: float = Column(Float, default=20.0)
    geometry = Column(Geometry("GEOMETRY", srid=4326))
    data_source: str = Column(String, default="osm")


# ---------------------------------------------------------------------------
# Pydantic response schemas
# ---------------------------------------------------------------------------

class RoadSegmentResponse(BaseModel):
    """Pydantic schema for a road segment API response."""

    id: str
    segment_id: str
    name: Optional[str] = None
    road_type: str
    lanes: int
    speed_limit_kmh: float
    length_m: float
    mean_elevation_m: Optional[float] = None
    min_elevation_m: Optional[float] = None
    is_underpass: bool
    geometry: Any
    data_source: str

    model_config = {"from_attributes": True}


class BuildingResponse(BaseModel):
    """Pydantic schema for a building API response."""

    id: str
    osm_id: Optional[str] = None
    height_m: float
    levels: int
    geometry: Any
    data_source: str

    model_config = {"from_attributes": True}


class WaterwayResponse(BaseModel):
    """Pydantic schema for a waterway API response."""

    id: str
    osm_id: Optional[str] = None
    name: Optional[str] = None
    waterway_type: str
    geometry: Any
    data_source: str

    model_config = {"from_attributes": True}


class CityDataResponse(BaseModel):
    """Pydantic schema for the full city data response."""

    roads: list[dict]
    buildings: list[dict]
    waterways: list[dict]
    data_source_type: str
    generated_at: str
    model_version: str = "0.1.0"

    model_config = {"from_attributes": True}
