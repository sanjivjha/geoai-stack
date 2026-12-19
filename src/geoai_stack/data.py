"""Loaders for the public datasets that data/download_*.py fetches.

Each loader reads from data/raw/ and raises a clear error if the download script has not
been run. Add one loader per dataset as chapters need it.
"""
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "raw"


def require(path, script):
    """Raise a clear error if a download script has not been run."""
    if not Path(path).exists():
        raise FileNotFoundError(f"{path} not found; run `uv run python data/{script}` first")


def load_boundary():
    """Greater Chennai Corporation boundary (OSM relation 1766358) as a GeoDataFrame in EPSG:4326."""
    import geopandas as gpd
    path = DATA / "boundary" / "chennai_gcc.geojson"
    require(path, "download_boundary.py")
    gdf = gpd.read_file(path)[["geometry"]]
    return gdf.set_crs("EPSG:4326", allow_override=True)


def load_buildings(columns=("id", "geometry", "sources", "height", "num_floors")):
    """Overture buildings in the Chennai AOI (release pinned in config/city.yaml), EPSG:4326."""
    import geopandas as gpd
    from .config import city
    release = city()["data"]["overture_release"]
    path = DATA / "overture" / f"buildings_{release}.parquet"
    require(path, "download_overture.py")
    return gpd.read_parquet(path, columns=list(columns))


def sentinel2_path():
    """Path of the clipped Sentinel-2 true-color GeoTIFF (scene pinned in config/city.yaml)."""
    from .config import city
    item = city()["data"]["sentinel2_item"]
    path = DATA / "sentinel2" / f"{item}_visual_aoi.tif"
    require(path, "download_sentinel2.py")
    return path
