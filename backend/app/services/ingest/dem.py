"""DEM (Digital Elevation Model) ingestion and processing."""

import logging
import os
from pathlib import Path
from typing import Optional

import numpy as np

from app.config import settings

logger = logging.getLogger(__name__)

def _default_cache_dir() -> Path:
    """Return /app/data/cache in Docker, or repo data/cache locally/in CI."""
    if Path("/app/data").exists():
        return Path("/app/data/cache")
    return Path(__file__).resolve().parents[4] / "data" / "cache"


class DEMIngester:
    """Downloads, caches, and processes Digital Elevation Model data."""
    
    def __init__(
        self,
        bbox: tuple[float, float, float, float],
        cache_dir: Optional[str] = None,
        resolution_m: float = 10.0,
    ):
        """
        Initialize DEM ingester.
        
        Args:
            bbox: (north, south, east, west) bounding box
            cache_dir: Directory to cache DEM files
            resolution_m: Target resolution in meters
        """
        self.north, self.south, self.east, self.west = bbox
        self.cache_dir = Path(cache_dir) if cache_dir else _default_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.resolution_m = resolution_m
        self.dem_path = self.cache_dir / "dem_10m.tif"
        self.slope_path = self.cache_dir / "slope_10m.tif"
        self._dem: Optional[np.ndarray] = None
        self._transform = None
        self._crs = None
        self.data_source = "simulated"
    
    def download_or_load(self) -> np.ndarray:
        """
        Load DEM from cache or generate simulated elevation data.
        
        Returns:
            2D numpy array of elevation values in meters.
        """
        if self.dem_path.exists():
            logger.info("Loading cached DEM...")
            try:
                import rasterio
                with rasterio.open(self.dem_path) as src:
                    self._dem = src.read(1)
                    self._transform = src.transform
                    self._crs = src.crs
                self.data_source = "cached"
                return self._dem
            except Exception as e:
                logger.warning(f"Failed to load cached DEM: {e}")
        
        # Try downloading from an open source
        try:
            self._dem = self._download_srtm()
            self.data_source = "historical"
        except Exception as e:
            logger.warning(f"DEM download failed: {e}, generating simulated DEM")
            self._dem = self._generate_simulated_dem()
            self.data_source = "simulated"
        
        self._save_as_geotiff(self._dem, self.dem_path)
        return self._dem
    
    def _download_srtm(self) -> np.ndarray:
        """Attempt to download SRTM data. Raises if unavailable."""
        raise NotImplementedError(
            "SRTM download requires network access. Using simulated DEM."
        )
    
    def _generate_simulated_dem(self) -> np.ndarray:
        """
        Generate a simulated DEM for Indore district.
        
        Indore sits at ~540-570m elevation with a gentle slope.
        We simulate: base elevation + slope + depressions (low spots for flood modeling).
        """
        logger.info("Generating simulated DEM...")
        
        # Calculate grid size from bounding box
        lat_range = self.north - self.south  # ~0.045 degrees
        lon_range = self.east - self.west    # ~0.050 degrees
        
        # ~10m resolution: 1 degree ≈ 111,320m at equator
        n_rows = int(lat_range * 111320 / self.resolution_m)
        n_cols = int(lon_range * 111320 / self.resolution_m)
        n_rows = max(n_rows, 50)
        n_cols = max(n_cols, 50)
        
        rng = np.random.default_rng(42)
        
        # Base elevation: Indore is around 550m
        base = 550.0
        
        # Gentle slope from NW (higher) to SE (lower) — typical for Indore
        y_slope = np.linspace(5, -5, n_rows).reshape(-1, 1)
        x_slope = np.linspace(3, -3, n_cols).reshape(1, -1)
        slope_surface = y_slope + x_slope
        
        # Add some smooth terrain variation
        noise = rng.normal(0, 2, (n_rows, n_cols))
        try:
            from scipy.ndimage import gaussian_filter  # type: ignore
            smooth_noise = gaussian_filter(noise, sigma=5)
        except ImportError:
            smooth_noise = noise * 0.5
        
        # Create depressions (low spots where water collects)
        depressions = np.zeros((n_rows, n_cols))
        # Place 5-8 depressions at known flood-prone locations
        dep_locations = [
            (0.3, 0.4, 3.0),   # Near Rajwada
            (0.6, 0.7, 2.5),   # Near Vijay Nagar
            (0.5, 0.5, 2.0),   # Near Nehru Park
            (0.2, 0.3, 1.5),   # Cloth market
            (0.7, 0.6, 2.0),   # Palasia
        ]
        for rel_y, rel_x, depth in dep_locations:
            cy, cx = int(rel_y * n_rows), int(rel_x * n_cols)
            for dy in range(-15, 16):
                for dx in range(-15, 16):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < n_rows and 0 <= nx < n_cols:
                        dist = np.sqrt(dy**2 + dx**2)
                        if dist < 15:
                            depressions[ny, nx] -= depth * np.exp(-dist**2 / 50)
        
        dem = base + slope_surface + smooth_noise + depressions
        
        logger.info(f"Generated DEM: {n_rows}x{n_cols}, range {dem.min():.1f}-{dem.max():.1f}m")
        return dem
    
    def _save_as_geotiff(self, data: np.ndarray, path: Path) -> None:
        """Save a numpy array as a GeoTIFF."""
        try:
            import rasterio
            from rasterio.transform import from_bounds
            from rasterio.crs import CRS
            
            n_rows, n_cols = data.shape
            transform = from_bounds(
                self.west, self.south, self.east, self.north,
                n_cols, n_rows
            )
            
            with rasterio.open(
                str(path), "w", driver="GTiff",
                height=n_rows, width=n_cols,
                count=1, dtype=data.dtype,
                crs=CRS.from_epsg(4326),
                transform=transform,
            ) as dst:
                dst.write(data, 1)
            
            self._transform = transform
            self._crs = CRS.from_epsg(4326)
            logger.info(f"Saved DEM to {path}")
        except ImportError:
            logger.warning("rasterio not available, saving as numpy file")
            np.save(str(path).replace(".tif", ".npy"), data)
    
    def compute_slope(self, dem: Optional[np.ndarray] = None) -> np.ndarray:
        """
        Compute slope in degrees from the DEM.
        
        Args:
            dem: Optional DEM array. Uses cached if not provided.
            
        Returns:
            2D array of slope values in degrees.
        """
        if dem is None:
            dem = self._dem
        if dem is None:
            raise ValueError("No DEM loaded. Call download_or_load() first.")
        
        # Compute gradient (cell size in meters)
        cell_size = self.resolution_m
        dy, dx = np.gradient(dem, cell_size)
        slope_rad = np.arctan(np.sqrt(dx**2 + dy**2))
        slope_deg = np.degrees(slope_rad)
        
        self._save_as_geotiff(slope_deg, self.slope_path)
        logger.info(f"Computed slope: mean={slope_deg.mean():.2f}°, max={slope_deg.max():.2f}°")
        return slope_deg
    
    def get_elevation_at_points(
        self, points: list[tuple[float, float]]
    ) -> list[float]:
        """
        Sample DEM elevation at given (lat, lon) points.
        
        Args:
            points: List of (latitude, longitude) tuples.
            
        Returns:
            List of elevation values in meters.
        """
        if self._dem is None:
            self.download_or_load()
        
        dem = self._dem
        n_rows, n_cols = dem.shape
        elevations = []
        
        for lat, lon in points:
            # Convert lat/lon to pixel coordinates
            row = int((self.north - lat) / (self.north - self.south) * n_rows)
            col = int((lon - self.west) / (self.east - self.west) * n_cols)
            row = max(0, min(row, n_rows - 1))
            col = max(0, min(col, n_cols - 1))
            elevations.append(float(dem[row, col]))
        
        return elevations
    
    def get_low_spots(self, threshold_percentile: float = 15) -> list[dict]:
        """
        Find cells below the threshold percentile as potential flood zones.
        
        Args:
            threshold_percentile: Percentile below which cells are flagged.
            
        Returns:
            List of dicts with lat, lon, elevation for each low spot cluster centroid.
        """
        if self._dem is None:
            self.download_or_load()
        
        dem = self._dem
        threshold = np.percentile(dem, threshold_percentile)
        low_mask = dem < threshold
        
        # Find connected components (simple approach)
        n_rows, n_cols = dem.shape
        low_spots = []
        
        # Sample low-spot centroids
        low_indices = np.argwhere(low_mask)
        if len(low_indices) == 0:
            return low_spots
        
        # Cluster by proximity (simple grid-based)
        cluster_size = 20  # cells
        visited = set()
        for idx in low_indices:
            key = (idx[0] // cluster_size, idx[1] // cluster_size)
            if key in visited:
                continue
            visited.add(key)
            
            # Get cluster members
            mask = (
                (low_indices[:, 0] >= key[0] * cluster_size) &
                (low_indices[:, 0] < (key[0] + 1) * cluster_size) &
                (low_indices[:, 1] >= key[1] * cluster_size) &
                (low_indices[:, 1] < (key[1] + 1) * cluster_size)
            )
            cluster = low_indices[mask]
            if len(cluster) < 3:
                continue
            
            # Centroid in pixel coords -> lat/lon
            centroid_row = cluster[:, 0].mean()
            centroid_col = cluster[:, 1].mean()
            lat = self.north - (centroid_row / n_rows) * (self.north - self.south)
            lon = self.west + (centroid_col / n_cols) * (self.east - self.west)
            elev = float(dem[int(centroid_row), int(centroid_col)])
            
            low_spots.append({
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "elevation_m": round(elev, 1),
                "area_cells": int(len(cluster)),
            })
        
        logger.info(f"Found {len(low_spots)} low-spot clusters below {threshold:.1f}m")
        return low_spots
    
    def run(self) -> dict:
        """Execute full DEM pipeline."""
        dem = self.download_or_load()
        slope = self.compute_slope(dem)
        low_spots = self.get_low_spots()
        
        return {
            "dem_shape": dem.shape,
            "dem_range_m": (float(dem.min()), float(dem.max())),
            "slope_mean_deg": float(slope.mean()),
            "low_spots_count": len(low_spots),
            "data_source": self.data_source,
        }
