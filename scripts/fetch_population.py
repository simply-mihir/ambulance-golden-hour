"""Build population cells and ward polygons from a WorldPop raster plus OSM wards.

Input : population.raster in the config (WorldPop, CC BY 4.0; 100 m building-constrained)
Output: data/population/cells.csv, data/population/wards.geojson
Run   : python -m scripts.fetch_population
Needs : rasterio (only for this script)
"""

from __future__ import annotations

import csv
import json
import math

import numpy as np
import pandas as pd
import osmnx as ox
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import mapping, Point
from shapely.strtree import STRtree

from src.algorithms.graph import haversine_meters
from src.config import ROOT, load_config

OUT = ROOT / "data" / "population"


def main() -> None:
    city = load_config()["city"]
    lat0, lon0 = city["center"]
    radius = float(city["radius_m"]) + 2000.0
    dlat = radius / 111_000.0
    dlon = radius / (111_000.0 * math.cos(math.radians(lat0)))

    ox.settings.requests_timeout = 600
    ox.settings.overpass_rate_limit = False
    parts = []
    for level, prio in (("10", 0), ("9", 1)):  # wards first, villages only where no ward exists
        g = ox.features_from_point(
            (lat0, lon0), tags={"boundary": "administrative", "admin_level": level},
            dist=radius + 3000,
        )
        g = g[g.geom_type.isin(["Polygon", "MultiPolygon"]) & g["name"].notna()].reset_index()
        # Keep ward-sized polygons only (drops district and taluk shapes).
        g = g[g.to_crs(32643).area / 1e6 < 60].copy()
        g["prio"] = prio
        parts.append(g[["id", "name", "geometry", "prio"]])
    wards = pd.concat(parts, ignore_index=True)
    wards["id"] = wards["id"].astype(str)
    geoms = list(wards.geometry)
    tree = STRtree(geoms)
    print(f"{len(geoms)} OSM ward/village polygons")

    raster = ROOT / load_config()["population"]["raster"]
    with rasterio.open(raster) as src:
        win = from_bounds(lon0 - dlon, lat0 - dlat, lon0 + dlon, lat0 + dlat, src.transform)
        data = src.read(1, window=win, masked=True)
        tf = src.window_transform(win)

    arr = np.ma.filled(data.astype("float64"), 0.0)
    rows, cols = np.nonzero(arr > 0)
    lons = tf.c + (cols + 0.5) * tf.a
    lats = tf.f + (rows + 0.5) * tf.e
    # Equirectangular distance is plenty accurate for a radius filter at this scale.
    dy = (lats - lat0) * 111_320.0
    dx = (lons - lon0) * 111_320.0 * math.cos(math.radians(lat0))
    keep = np.hypot(dx, dy) <= radius
    rows, cols, lons, lats = rows[keep], cols[keep], lons[keep], lats[keep]
    vals = arr[rows, cols]

    from shapely import points

    pts = points(lons, lats)
    best: dict[int, tuple[int, float, int]] = {}  # cell -> (priority, area, polygon)
    cell_idx, poly_idx = tree.query(pts, predicate="within")
    prio = wards["prio"].to_numpy()
    for c, p in zip(cell_idx.tolist(), poly_idx.tolist()):
        key = (int(prio[p]), geoms[p].area, p)  # wards before villages, then most specific
        if c not in best or key < best[c]:
            best[c] = key
    cells = []
    for n in range(len(vals)):
        hit = best.get(n)
        wid = f"W{wards.loc[hit[2], 'id']}" if hit else "W_UNASSIGNED"
        wname = wards.loc[hit[2], "name"] if hit else "Outside ward boundaries"
        cells.append((f"C{rows[n]}_{cols[n]}", round(float(lats[n]), 5), round(float(lons[n]), 5),
                      round(float(vals[n]), 2), wid, wname))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "cells.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cell_id", "lat", "lon", "population", "ward_id", "ward_name"])
        w.writerows(cells)

    features = [
        {
            "type": "Feature",
            "properties": {
                "ward_id": f"W{wards.loc[i, 'id']}",
                "name": wards.loc[i, "name"],
                "prio": int(wards.loc[i, "prio"]),
            },
            "geometry": mapping(wards.geometry[i].simplify(0.0002)),
        }
        for i in range(len(wards))
    ]
    (OUT / "wards.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8"
    )
    total = sum(c[3] for c in cells)
    used = {hit[2] for hit in best.values()}
    print(f"{len(cells)} cells, {total:,.0f} people, {len(features)} wards -> {OUT}")


if __name__ == "__main__":
    main()
