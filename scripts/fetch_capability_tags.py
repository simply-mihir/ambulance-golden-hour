"""Collect the OpenStreetMap tags that say what each hospital can treat.

python -m scripts.fetch_capability_tags

Matches every hospital in the snapshot to its OSM feature (same name, within 400 m) and writes
data/capability/osm_tags.csv: healthcare, healthcare:speciality, operator:type, beds, building, ...
These tags are sparse in Bengaluru (about 15% have a speciality), which is why the capability model also
uses names and an optional curated file. Needs internet the first time; OSMnx caches the response.
"""

from __future__ import annotations

import csv

import osmnx as ox

from src.algorithms.graph import haversine_meters
from src.config import ROOT, load_config
from src.data.city_loader import load_bengaluru_dataset

KEEP = ["healthcare", "healthcare:speciality", "operator", "operator:type", "beds", "emergency",
        "building", "opening_hours", "amenity", "wikidata"]


def main() -> None:
    cfg = load_config()
    c = cfg["city"]
    ox.settings.requests_timeout = 600
    gdf = ox.features_from_point(tuple(c["center"]), tags={"amenity": ["hospital", "clinic"], "healthcare": True},
                                 dist=int(c["radius_m"]))
    gdf = gdf[gdf["name"].notna()].copy()
    gdf["_pt"] = gdf.geometry.representative_point()
    feats = [(str(r["name"]).strip().lower(), r["_pt"].y, r["_pt"].x, r) for _, r in gdf.iterrows()]

    rows, matched = [], 0
    for h in load_bengaluru_dataset().hospitals:
        best = None
        for name, lat, lon, r in feats:
            d = haversine_meters(h.lat, h.lon, lat, lon)
            if name == h.name.strip().lower() and d < 400 and (best is None or d < best[0]):
                best = (d, r)
        tags = {k: ("" if best is None or str(best[1].get(k)) in ("nan", "None") else str(best[1].get(k))) for k in KEEP}
        matched += best is not None
        rows.append({"hospital_id": h.id, "name": h.name, "matched": int(best is not None), **tags})
    out = ROOT / "data" / "capability" / "osm_tags.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    spec = sum(1 for r in rows if r["healthcare:speciality"])
    print(f"{matched}/{len(rows)} matched; {spec} have a healthcare:speciality tag -> {out}")


if __name__ == "__main__":
    main()
