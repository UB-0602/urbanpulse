"""OpenStreetMap data ingestion for roads, buildings, waterways, and drains."""

import logging
import os
import pickle
import uuid
from pathlib import Path
from typing import Any

import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point, Polygon, MultiPolygon, mapping
from shapely.ops import linemerge
from sqlalchemy.orm import Session

from app.config import settings
from app.models.city import RoadSegment, Building, Waterway, DrainageFeature

logger = logging.getLogger(__name__)

def _get_cache_dir() -> Path:
    """Return /app/data/cache in Docker, or repo data/cache locally/in CI."""
    if Path("/app/data").exists():
        p = Path("/app/data/cache")
    else:
        p = Path(__file__).resolve().parents[4] / "data" / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


class OSMIngester:
    """Ingests OpenStreetMap data for roads, buildings, waterways, and drains."""
    
    def __init__(self, bbox: tuple[float, float, float, float]):
        """Initialize with bbox as (north, south, east, west)."""
        self.north, self.south, self.east, self.west = bbox
        self.cache_dir = _get_cache_dir()
    
    def _try_osmnx_import(self):
        """Try to import osmnx, return None if unavailable."""
        try:
            import osmnx as ox
            return ox
        except ImportError:
            logger.warning("OSMnx not available, using simulated data")
            return None
    
    def ingest_roads(self, session: Session) -> int:
        """Download road network from OSM or generate simulated roads."""
        # Check if roads already exist
        existing = session.query(RoadSegment).count()
        if existing > 0:
            logger.info(f"Roads already ingested ({existing} segments), skipping")
            return existing
        
        ox = self._try_osmnx_import()
        roads_cache = self.cache_dir / "roads.gpkg"
        
        if roads_cache.exists():
            logger.info("Loading roads from cache")
            gdf = gpd.read_file(roads_cache)
            data_source = "cached"
        elif ox is not None:
            try:
                logger.info("Downloading road network from OpenStreetMap...")
                G = ox.graph_from_bbox(
                    north=self.north, south=self.south,
                    east=self.east, west=self.west,
                    network_type="drive"
                )
                gdf = ox.graph_to_gdfs(G, nodes=False, edges=True)
                gdf.to_file(roads_cache, driver="GPKG")
                data_source = "osm"
            except Exception as e:
                logger.warning(f"OSM download failed: {e}, generating simulated roads")
                gdf = self._generate_simulated_roads()
                data_source = "simulated"
        else:
            gdf = self._generate_simulated_roads()
            data_source = "simulated"
        
        count = 0
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            
            # Extract attributes safely
            name = row.get("name", None)
            if isinstance(name, list):
                name = name[0] if name else None
            
            highway = row.get("highway", "residential")
            if isinstance(highway, list):
                highway = highway[0]
            
            lanes = row.get("lanes", 2)
            if isinstance(lanes, str):
                try:
                    lanes = int(lanes)
                except ValueError:
                    lanes = 2
            if isinstance(lanes, list):
                lanes = int(lanes[0]) if lanes else 2
            
            maxspeed = row.get("maxspeed", 40)
            if isinstance(maxspeed, str):
                try:
                    maxspeed = float(maxspeed.replace(" km/h", "").replace("kmh", ""))
                except ValueError:
                    maxspeed = 40.0
            if isinstance(maxspeed, list):
                maxspeed = 40.0
            
            is_underpass = False
            tunnel = row.get("tunnel", None)
            layer = row.get("layer", None)
            if tunnel and tunnel not in [None, "no", False, 0]:
                is_underpass = True
            if layer is not None:
                try:
                    if int(layer) < 0:
                        is_underpass = True
                except (ValueError, TypeError):
                    pass
            
            segment = RoadSegment(
                id=str(uuid.uuid4()),
                segment_id=f"seg_{count}_{idx}" if not isinstance(idx, tuple) else f"seg_{count}_{idx[0]}_{idx[1]}",
                name=str(name) if name else None,
                road_type=str(highway),
                lanes=int(lanes) if lanes else 2,
                speed_limit_kmh=float(maxspeed) if maxspeed else 40.0,
                length_m=geom.length * 111320,  # Approximate degrees to meters at this latitude
                is_underpass=is_underpass,
                geometry=f"SRID=4326;{geom.wkt}",
                data_source=data_source,
            )
            session.add(segment)
            count += 1
        
        session.commit()
        logger.info(f"Ingested {count} road segments (source: {data_source})")
        return count
    
    def _generate_simulated_roads(self) -> gpd.GeoDataFrame:
        """Generate a grid-like simulated road network."""
        logger.info("Generating simulated road network...")
        roads = []
        lat_step = (self.north - self.south) / 15
        lon_step = (self.east - self.west) / 15
        
        road_types = ["primary", "secondary", "tertiary", "residential"]
        
        # Horizontal roads
        for i in range(16):
            lat = self.south + i * lat_step
            line = LineString([(self.west, lat), (self.east, lat)])
            rt = road_types[min(i % 4, 3)]
            roads.append({
                "geometry": line, "name": f"Simulated Road H{i}",
                "highway": rt, "lanes": 4 if rt == "primary" else 2,
                "maxspeed": 60 if rt == "primary" else 40,
                "tunnel": None, "layer": None,
            })
        
        # Vertical roads
        for j in range(16):
            lon = self.west + j * lon_step
            line = LineString([(lon, self.south), (lon, self.north)])
            rt = road_types[min(j % 4, 3)]
            roads.append({
                "geometry": line, "name": f"Simulated Road V{j}",
                "highway": rt, "lanes": 4 if rt == "primary" else 2,
                "maxspeed": 60 if rt == "primary" else 40,
                "tunnel": None, "layer": None,
            })
        
        # Add a few underpasses
        for idx in [3, 7, 11]:
            if idx < len(roads):
                roads[idx]["tunnel"] = "yes"
                roads[idx]["name"] = f"Simulated Underpass {idx}"
        
        gdf = gpd.GeoDataFrame(roads, crs="EPSG:4326")
        gdf.to_file(self.cache_dir / "roads.gpkg", driver="GPKG")
        return gdf
    
    def ingest_buildings(self, session: Session) -> int:
        """Download buildings from OSM or generate simulated buildings."""
        existing = session.query(Building).count()
        if existing > 0:
            logger.info(f"Buildings already ingested ({existing}), skipping")
            return existing
        
        ox = self._try_osmnx_import()
        buildings_cache = self.cache_dir / "buildings.gpkg"
        
        if buildings_cache.exists():
            gdf = gpd.read_file(buildings_cache)
            data_source = "cached"
        elif ox is not None:
            try:
                logger.info("Downloading buildings from OpenStreetMap...")
                gdf = ox.features_from_bbox(
                    north=self.north, south=self.south,
                    east=self.east, west=self.west,
                    tags={"building": True}
                )
                gdf.to_file(buildings_cache, driver="GPKG")
                data_source = "osm"
            except Exception as e:
                logger.warning(f"Building download failed: {e}")
                gdf = self._generate_simulated_buildings()
                data_source = "simulated"
        else:
            gdf = self._generate_simulated_buildings()
            data_source = "simulated"
        
        count = 0
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty:
                continue
            if geom.geom_type == "MultiPolygon":
                geom = list(geom.geoms)[0]
            if geom.geom_type == "Point":
                geom = geom.buffer(0.0001)  # ~11m radius
            if geom.geom_type != "Polygon":
                continue
            
            # Extract height
            height = 9.0
            levels = 3
            h_tag = row.get("height", None)
            l_tag = row.get("building:levels", None)
            if h_tag is not None:
                try:
                    height = float(str(h_tag).replace("m", "").strip())
                except ValueError:
                    pass
            elif l_tag is not None:
                try:
                    levels = int(float(str(l_tag)))
                    height = levels * 3.0
                except ValueError:
                    pass
            
            osm_id_val = None
            if hasattr(idx, '__len__') and len(idx) >= 2:
                osm_id_val = str(idx[1]) if isinstance(idx, tuple) else str(idx)
            elif not isinstance(idx, tuple):
                osm_id_val = str(idx)
            
            building = Building(
                id=str(uuid.uuid4()),
                osm_id=osm_id_val,
                height_m=height,
                levels=levels,
                geometry=f"SRID=4326;{geom.wkt}",
                data_source=data_source,
            )
            session.add(building)
            count += 1
        
        session.commit()
        logger.info(f"Ingested {count} buildings (source: {data_source})")
        return count
    
    def _generate_simulated_buildings(self) -> gpd.GeoDataFrame:
        """Generate simulated buildings as small rectangles."""
        logger.info("Generating simulated buildings...")
        buildings = []
        rng = np.random.default_rng(42)
        
        for _ in range(500):
            lat = rng.uniform(self.south, self.north)
            lon = rng.uniform(self.west, self.east)
            w = rng.uniform(0.0002, 0.0005)
            h = rng.uniform(0.0002, 0.0005)
            poly = Polygon([
                (lon, lat), (lon + w, lat), (lon + w, lat + h), (lon, lat + h), (lon, lat)
            ])
            levels = int(rng.choice([2, 3, 3, 3, 4, 5], p=[0.1, 0.3, 0.3, 0.1, 0.1, 0.1]))
            buildings.append({
                "geometry": poly,
                "building:levels": levels,
                "height": levels * 3.0,
            })
        
        gdf = gpd.GeoDataFrame(buildings, crs="EPSG:4326")
        gdf.to_file(self.cache_dir / "buildings.gpkg", driver="GPKG")
        return gdf
    
    def ingest_waterways(self, session: Session) -> int:
        """Download waterways from OSM or generate simulated ones."""
        existing = session.query(Waterway).count()
        if existing > 0:
            return existing
        
        ox = self._try_osmnx_import()
        ww_cache = self.cache_dir / "waterways.gpkg"
        
        if ww_cache.exists():
            gdf = gpd.read_file(ww_cache)
            data_source = "cached"
        elif ox is not None:
            try:
                gdf = ox.features_from_bbox(
                    north=self.north, south=self.south,
                    east=self.east, west=self.west,
                    tags={"waterway": True}
                )
                gdf.to_file(ww_cache, driver="GPKG")
                data_source = "osm"
            except Exception as e:
                logger.warning(f"Waterway download failed: {e}")
                gdf = self._generate_simulated_waterways()
                data_source = "simulated"
        else:
            gdf = self._generate_simulated_waterways()
            data_source = "simulated"
        
        count = 0
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if geom is None or geom.is_empty or geom.geom_type not in ("LineString", "MultiLineString"):
                continue
            if geom.geom_type == "MultiLineString":
                geom = linemerge(geom)
                if geom.geom_type != "LineString":
                    continue
            
            ww_type = row.get("waterway", "stream")
            name = row.get("name", None)
            
            ww = Waterway(
                id=str(uuid.uuid4()),
                osm_id=str(idx) if not isinstance(idx, tuple) else str(idx[1]) if len(idx) >= 2 else None,
                name=str(name) if name else None,
                waterway_type=str(ww_type),
                geometry=f"SRID=4326;{geom.wkt}",
                data_source=data_source,
            )
            session.add(ww)
            count += 1
        
        session.commit()
        logger.info(f"Ingested {count} waterways (source: {data_source})")
        return count
    
    def _generate_simulated_waterways(self) -> gpd.GeoDataFrame:
        """Generate a few simulated waterways (nallas)."""
        mid_lat = (self.north + self.south) / 2
        mid_lon = (self.east + self.west) / 2
        waterways = [
            {"geometry": LineString([(self.west, mid_lat), (self.east, mid_lat)]),
             "waterway": "stream", "name": "Simulated Nalla 1"},
            {"geometry": LineString([(mid_lon, self.south), (mid_lon, self.north)]),
             "waterway": "drain", "name": "Simulated Nalla 2"},
        ]
        return gpd.GeoDataFrame(waterways, crs="EPSG:4326")
    
    def ingest_drains(self, session: Session) -> int:
        """Ingest drainage features or generate simulated ones."""
        existing = session.query(DrainageFeature).count()
        if existing > 0:
            return existing
        
        # Always generate simulated drains for now (OSM drain coverage is sparse)
        logger.info("Generating simulated drainage features along major roads...")
        roads = session.query(RoadSegment).filter(
            RoadSegment.road_type.in_(["primary", "secondary", "tertiary"])
        ).all()
        
        count = 0
        rng = np.random.default_rng(42)
        for road in roads:
            from geoalchemy2.shape import to_shape
            geom = to_shape(road.geometry)
            length = geom.length * 111320
            n_drains = max(1, int(length / 200))
            for i in range(n_drains):
                frac = (i + 0.5) / n_drains
                point = geom.interpolate(frac, normalized=True)
                drain = DrainageFeature(
                    id=str(uuid.uuid4()),
                    drain_type="storm_drain",
                    capacity_mm_hr=rng.uniform(15, 30),
                    geometry=f"SRID=4326;{point.wkt}",
                    data_source="simulated",
                )
                session.add(drain)
                count += 1
        
        session.commit()
        logger.info(f"Generated {count} simulated drainage features")
        return count
    
    def build_road_graph(self, session: Session) -> nx.DiGraph:
        """Build a NetworkX directed graph from road segments."""
        from geoalchemy2.shape import to_shape
        
        G = nx.DiGraph()
        roads = session.query(RoadSegment).all()
        
        for road in roads:
            geom = to_shape(road.geometry)
            coords = list(geom.coords)
            if len(coords) < 2:
                continue
            
            start = coords[0]
            end = coords[-1]
            speed = road.speed_limit_kmh or 40.0
            length = road.length_m or (geom.length * 111320)
            travel_time = (length / 1000) / speed * 60  # minutes
            
            G.add_edge(
                start, end,
                segment_id=road.segment_id,
                road_type=road.road_type,
                lanes=road.lanes,
                length_m=length,
                speed_limit_kmh=speed,
                travel_time_min=travel_time,
                is_underpass=road.is_underpass,
            )
            # Add reverse edge for bidirectional roads
            if road.road_type not in ("motorway", "motorway_link"):
                G.add_edge(end, start, **G.edges[start, end])
        
        # Save to cache
        graph_path = self.cache_dir / "road_graph.pkl"
        with open(graph_path, "wb") as f:
            pickle.dump(G, f)
        
        graphml_path = self.cache_dir / "road_graph.graphml"
        try:
            # GraphML requires string node labels
            G_str = nx.relabel_nodes(G, {n: f"{n[0]:.6f},{n[1]:.6f}" for n in G.nodes()})
            nx.write_graphml(G_str, str(graphml_path))
        except Exception as e:
            logger.warning(f"Could not write GraphML: {e}")
        
        logger.info(f"Built road graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
        return G
    
    def run_all(self, session: Session) -> dict:
        """Run all ingestion steps and return summary."""
        summary = {
            "roads": self.ingest_roads(session),
            "buildings": self.ingest_buildings(session),
            "waterways": self.ingest_waterways(session),
            "drains": self.ingest_drains(session),
        }
        
        graph = self.build_road_graph(session)
        summary["graph_nodes"] = graph.number_of_nodes()
        summary["graph_edges"] = graph.number_of_edges()
        summary["data_source"] = settings.data_mode
        
        return summary
