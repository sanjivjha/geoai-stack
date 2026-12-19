"""Chapter 1, Why "where" is different: first look at Chennai on public data.

Functions the chapter notebook calls. Every number the chapter quotes comes from one of them.
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Geod
from shapely.geometry import box

from .config import city
from .data import DATA

UTM = "EPSG:32644"        # WGS 84 / UTM zone 44N (config/city.yaml)
WEB_MERCATOR = "EPSG:3857"


def area_by_crs(boundary):
    """Area of the boundary four ways; only geodesic and UTM give true km²."""
    geom = boundary.geometry.iloc[0]
    geod_area, _ = Geod(ellps="WGS84").geometry_area_perimeter(geom)
    utm = boundary.to_crs(UTM).area.iloc[0]
    merc = boundary.to_crs(WEB_MERCATOR).area.iloc[0]
    rows = [
        ("Geodesic on the WGS 84 ellipsoid", abs(geod_area) / 1e6, "km²"),
        ("UTM zone 44N (EPSG:32644)", utm / 1e6, "km²"),
        ("Web Mercator (EPSG:3857)", merc / 1e6, "km² (nominal)"),
        ("Raw longitude and latitude (EPSG:4326)", geom.area, "sq. degrees"),
    ]
    df = pd.DataFrame(rows, columns=["method", "area", "unit"])
    ref = df.loc[0, "area"]
    in_km2 = df.unit.str.startswith("km²")
    df["error_vs_geodesic_pct"] = np.where(
        in_km2, 100 * (df.area / ref - 1), np.nan)
    return df


def _source_dataset(sources):
    """The dataset that supplied a building's geometry (the entry with no property path)."""
    for s in sources:
        if not s.get("property"):
            return s.get("dataset")
    return sources[0].get("dataset") if len(sources) else None


def buildings_in_boundary(buildings, boundary):
    """Buildings whose representative point falls inside the boundary, in UTM, with their source dataset."""
    b = buildings.to_crs(UTM)
    pts = b.set_geometry(b.representative_point())
    inside = gpd.sjoin(pts, boundary.to_crs(UTM), predicate="within", how="inner").index
    out = b.loc[inside].copy()
    out["dataset"] = out["sources"].map(_source_dataset)
    out["footprint_m2"] = out.area
    return out


def building_summary(bldg, boundary):
    """Counts, footprint area, and coverage by source dataset."""
    area_km2 = boundary.to_crs(UTM).area.iloc[0] / 1e6
    by_src = (bldg.groupby("dataset").agg(buildings=("id", "size"), footprint_km2=("footprint_m2", "sum"))
              .assign(footprint_km2=lambda d: d.footprint_km2 / 1e6)
              .sort_values("buildings", ascending=False))
    by_src["share_of_buildings_pct"] = 100 * by_src.buildings / by_src.buildings.sum()
    total = {
        "boundary_area_km2": area_km2,
        "buildings": int(len(bldg)),
        "footprint_km2": bldg.footprint_m2.sum() / 1e6,
        "footprint_share_of_city_pct": 100 * bldg.footprint_m2.sum() / 1e6 / area_km2,
        "median_footprint_m2": float(bldg.footprint_m2.median()),
        "with_height_pct": 100 * bldg.height.notna().mean(),
        "with_floors_pct": 100 * bldg.num_floors.notna().mean(),
    }
    return total, by_src


def density_grid(bldg, boundary, cell_m=500):
    """Square UTM grid over the boundary: share of each cell covered by building footprints."""
    bnd = boundary.to_crs(UTM)
    x0, y0, x1, y1 = bnd.total_bounds
    xs, ys = np.arange(x0, x1, cell_m), np.arange(y0, y1, cell_m)
    cells = gpd.GeoDataFrame(geometry=[box(x, y, x + cell_m, y + cell_m) for x in xs for y in ys], crs=UTM)
    cells = cells[cells.intersects(bnd.geometry.iloc[0])].reset_index(drop=True)
    pts = bldg.set_geometry(bldg.representative_point())[["footprint_m2", "geometry"]]
    joined = gpd.sjoin(pts, cells, predicate="within")
    cells["footprint_m2"] = joined.groupby("index_right").footprint_m2.sum().reindex(cells.index).fillna(0)
    cells["built_share"] = cells.footprint_m2 / cell_m ** 2
    return cells


def morans_i(cells, column="built_share", permutations=999, seed=0):
    """Global Moran's I of a grid column with queen contiguity, and a permutation p-value."""
    from esda.moran import Moran
    from libpysal.weights import Queen
    w = Queen.from_dataframe(cells, use_index=True, silence_warnings=True)
    w.transform = "r"
    np.random.seed(seed)
    m = Moran(cells[column].values, w, permutations=permutations)
    return {"I": float(m.I), "expected_I": float(m.EI), "p_sim": float(m.p_sim), "cells": int(len(cells))}


def shuffled_morans_i(cells, column="built_share", seed=0):
    """Moran's I after shuffling the values across cells: the same numbers with the 'where' removed."""
    rng = np.random.default_rng(seed)
    shuffled = cells.copy()
    shuffled[column] = rng.permutation(shuffled[column].values)
    return morans_i(shuffled, column)


def partial_read_stats():
    """How much of the Sentinel-2 scene the download read, from the download's metadata."""
    item = city()["data"]["sentinel2_item"]
    meta = json.loads((DATA / "sentinel2" / f"{item}.meta.json").read_text())
    meta["share_read_pct"] = 100 * meta["pixels_read"] / meta["pixels_in_scene"]
    return meta


def plot_glance(axes, image_path, boundary, cells):
    """Two panels: (a) Sentinel-2 true color with the city boundary, (b) built-up share per 500 m cell."""
    import matplotlib.pyplot as plt
    import rasterio
    from rasterio.enums import Resampling

    bnd = boundary.to_crs(UTM)
    with rasterio.open(image_path) as src:
        f = 4
        img = src.read(out_shape=(3, src.height // f, src.width // f), resampling=Resampling.average)
        l, b, r, t = src.bounds
    rgb = np.clip(np.moveaxis(img, 0, -1) / 255 * 1.6, 0, 1)   # brighten for print
    ax = axes[0]
    ax.imshow(rgb, extent=(l, r, b, t))
    bnd.boundary.plot(ax=ax, color="#C00000", linewidth=0.8)
    ax.set_title("(a) Sentinel-2, 13 February 2025")
    ax = axes[1]
    cells.plot(column="built_share", ax=ax, cmap="Blues", vmin=0, vmax=0.5, linewidth=0,
               legend=True, legend_kwds={"label": "Share of cell covered by buildings", "shrink": 0.7})
    bnd.boundary.plot(ax=ax, color="#1F3864", linewidth=0.6)
    ax.set_title("(b) Built-up share, 500 m cells")
    x0, y0, x1, y1 = bnd.total_bounds
    for ax in axes:
        ax.set_xlim(x0 - 2000, x1 + 2000); ax.set_ylim(y0 - 4000, y1 + 2000)
        ax.set_axis_off(); ax.set_aspect("equal")
        # 5 km scale bar and north arrow, below the map area
        sx, sy = x0, y0 - 3000
        ax.plot([sx, sx + 5000], [sy, sy], color="black", linewidth=1.5)
        ax.text(sx + 2500, sy + 500, "5 km", ha="center", va="bottom", fontsize=7)
        ax.annotate("N", xy=(x1, sy + 2400), xytext=(x1, sy), ha="center", va="top", fontsize=7,
                    arrowprops={"arrowstyle": "-|>", "color": "black", "lw": 1})
    return axes


def duckdb_source_counts(parquet_path):
    """Buildings by source dataset in the whole bbox, in SQL on GeoParquet.

    The source is the entry that supplied the geometry (no property path),
    as in buildings_in_boundary.
    """
    import duckdb
    sql = """
        SELECT coalesce(
                 list_filter(sources, lambda s: coalesce(s.property, '') = '')
                   [1].dataset,
                 sources[1].dataset) AS dataset,
               count(*) AS buildings,
               100 * avg((height IS NOT NULL)::INT) AS with_height_pct
        FROM read_parquet(?)
        GROUP BY dataset
        ORDER BY buildings DESC
    """
    return duckdb.connect().execute(sql, [str(parquet_path)]).df()


def coordinates_only_cv(cells, column="built_share", block_m=5000,
                        folds=5, seed=0):
    """Predict a cell's built-up share from x and y alone, scored two ways.

    Random k-fold lets test cells sit next to training cells; spatial block
    k-fold holds out whole blocks of block_m metres. The model knows only
    position, so its skill under random folds comes from nearness.
    """
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.model_selection import GroupKFold, KFold, cross_val_score

    c = cells.geometry.centroid
    X = np.column_stack([c.x, c.y])
    y = cells[column].values
    bx = np.floor(c.x / block_m).astype(int)
    by = np.floor(c.y / block_m).astype(int)
    blocks = (bx * 1000 + by).values
    model = RandomForestRegressor(n_estimators=200, min_samples_leaf=2,
                                  random_state=seed, n_jobs=-1)
    rand = KFold(folds, shuffle=True, random_state=seed)
    spatial = GroupKFold(folds)
    rows = []
    for name, cv in (("Random", rand),
                     (f"Spatial blocks of {block_m // 1000} km", spatial)):
        g = blocks if cv is spatial else None
        r2 = cross_val_score(model, X, y, cv=cv, groups=g, scoring="r2")
        # Baseline: predict the training cells' mean for every test cell
        base = cross_val_score(DummyRegressor(), X, y, cv=cv, groups=g,
                               scoring="r2")
        rows.append({"validation": name, "mean_r2": r2.mean(),
                     "min_r2": r2.min(), "max_r2": r2.max(),
                     "baseline_r2": base.mean(),
                     "blocks": np.nan if g is None else len(set(g))})
    return pd.DataFrame(rows)


def plot_area_by_crs(ax, areas, official_km2):
    """Horizontal bars: the city's area by measurement method, against the official figure."""
    df = areas[areas.unit.str.startswith("km²")].iloc[::-1]
    labels = df.method.str.replace(" (EPSG:32644)", "", regex=False).str.replace(" (EPSG:3857)", "", regex=False)
    colors = ["#C00000" if "Mercator" in m else "#1F3864" for m in df.method]
    ax.barh(labels, df.area, color=colors, height=0.55)
    for i, (a, e) in enumerate(zip(df.area, df.error_vs_geodesic_pct)):
        note = "reference" if abs(e) < 1e-9 else f"{e:+.2f}%" if abs(e) < 1 else f"{e:+.1f}%"
        ax.text(a + 3, i, f"{a:.1f} km²  ({note})", va="center", fontsize=8)
    ax.axvline(official_km2, color="#7F7F7F", linestyle="--", linewidth=1)
    ax.text(official_km2 - 3, len(df) - 0.45, f"Official: {official_km2} km²", ha="right", fontsize=8, color="#7F7F7F")
    ax.set_xlim(0, 560)
    ax.set_xlabel("Area of the Greater Chennai Corporation boundary (km²)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    return ax


def plot_shuffle(axes, cells, boundary, seed=0):
    """Two panels with identical values: (a) where they are, (b) shuffled across the same cells."""
    bnd = boundary.to_crs(UTM)
    rng = np.random.default_rng(seed)
    shuffled = cells.copy()
    shuffled["built_share"] = rng.permutation(cells.built_share.values)
    for ax, df, title in ((axes[0], cells, "(a) Chennai as it is"), (axes[1], shuffled, "(b) Same values, shuffled")):
        legend = ax is axes[1]
        df.plot(column="built_share", ax=ax, cmap="Blues", vmin=0, vmax=0.5, linewidth=0, legend=legend,
                legend_kwds={"label": "Share of cell covered by buildings", "shrink": 0.7} if legend else None)
        bnd.boundary.plot(ax=ax, color="#1F3864", linewidth=0.6)
        ax.set_title(title)
        x0, y0, x1, y1 = bnd.total_bounds
        ax.set_xlim(x0 - 2000, x1 + 2000); ax.set_ylim(y0 - 4000, y1 + 2000)
        ax.set_axis_off(); ax.set_aspect("equal")
        sx, sy = x0, y0 - 3000
        ax.plot([sx, sx + 5000], [sy, sy], color="black", linewidth=1.5)
        ax.text(sx + 2500, sy + 500, "5 km", ha="center", va="bottom", fontsize=7)
        ax.annotate("N", xy=(x1, sy + 2400), xytext=(x1, sy), ha="center", va="top", fontsize=7,
                    arrowprops={"arrowstyle": "-|>", "color": "black", "lw": 1})
    return axes
