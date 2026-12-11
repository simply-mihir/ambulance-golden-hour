"""Build population cells and ward polygons from a WorldPop raster plus OSM wards.

Input : data/raw/ind_ppp_2020_1km_Aggregated.tif (WorldPop, CC BY 4.0)
Output: data/population/cells.csv, data/population/wards.geojson
Run   : python -m scripts.fetch_population
Needs : rasterio (only for this script)
"""

from __future__ import annotations

import csv
import json
import math

import numpy as np
import osmnx as ox
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import mapping, Point
from shapely.strtree import STRtree

from src.algorithms.graph import haversine_meters
from src.config import ROOT, load_config

RASTER = ROOT / "data" / "raw" / "ind_ppp_2020_1km_Aggregated.tif"
OUT = ROOT / "data" / "population"


def main() -> None:
    city = load_config()["city"]
    lat0, lon0 = city["center"]
    radius = float(city["radius_m"]) + 2000.0
    dlat = radius / 111_000.0
    dlon = radius / (111_000.0 * math.cos(math.radians(lat0)))

    ox.settings.requests_timeout = 600
    ox.settings.overpass_rate_limit = False
    wards = ox.features_from_point(
        (lat0, lon0), tags={"boundary": "administrative", "admin_level": "10"},
        dist=radius + 3000,
    )
    wards = wards[wards.geom_type.isin(["Polygon", "MultiPolygon"]) & wards["name"].notna()]
    wards = wards.reset_index()
    # Keep ward-sized polygons only (drops district and taluk shapes at the same admin level).
    wards = wards[wards.to_crs(32643).area / 1e6 < 60].reset_index(drop=True)
    geoms = list(wards.geometry)
    tree = STRtree(geoms)
    print(f"{len(geoms)} OSM ward polygons")

    with rasterio.open(RASTER) as src:
        win = from_bounds(lon0 - dlon, lat0 - dlat, lon0 + dlon, lat0 + dlat, src.transform)
        data = src.read(1, window=win, masked=True)
        tf = src.window_transform(win)

    cells, used = [], set()
    for r in range(data.shape[0]):
        for c in range(data.shape[1]):
            v = data[r, c]
            if np.ma.is_masked(v) or v <= 0:
                continue
            lon, lat = tf * (c + 0.5, r + 0.5)
            if haversine_meters(lat0, lon0, lat, lon) > radius:
                continue
            ward = None
            hits = tree.query(Point(lon, lat), predicate="within")
            if len(hits):  # most specific polygon wins
                ward = int(min(hits, key=lambda i: geoms[i].area))
            wid = f"W{wards.loc[ward, 'id']}" if ward is not None else "W_UNASSIGNED"
            wname = wards.loc[ward, "name"] if ward is not None else "Outside ward boundaries"
            if ward is not None:
                used.add(ward)
            cells.append((f"C{r}_{c}", round(lat, 5), round(lon, 5), round(float(v), 1), wid, wname))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "cells.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["cell_id", "lat", "lon", "population", "ward_id", "ward_name"])
        w.writerows(cells)

    features = [
        {
            "type": "Feature",
            "properties": {"ward_id": f"W{wards.loc[i, 'id']}", "name": wards.loc[i, "name"]},
            "geometry": mapping(wards.geometry[i].simplify(0.0003)),
        }
        for i in sorted(used)
    ]
    (OUT / "wards.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8"
    )
    total = sum(c[3] for c in cells)
    print(f"{len(cells)} cells, {total:,.0f} people, {len(features)} wards -> {OUT}")


if __name__ == "__main__":
    main()
