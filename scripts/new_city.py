"""Scaffold a config for another city: python -m scripts.new_city mysuru "Mysuru" 12.2958 76.6394 --radius-km 12

Writes config/cities/<id>.toml (copied from config/default.toml with the city, radius and data
folders changed) and prints the commands that build its data. Nothing is downloaded here.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from src.config import ROOT


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("city_id", help="short lowercase id, e.g. mysuru")
    ap.add_argument("name", help='display name, e.g. "Mysuru"')
    ap.add_argument("lat", type=float)
    ap.add_argument("lon", type=float)
    ap.add_argument("--radius-km", type=float, default=15.0)
    ap.add_argument("--raster", default="data/raw/ind_ppp_2020_constrained_100m.tif",
                    help="WorldPop raster covering the city (a national file works)")
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", a.city_id):
        raise SystemExit("city_id must be lowercase letters, digits and underscores")

    text = (ROOT / "config" / "default.toml").read_text(encoding="utf-8")

    def swap(pattern: str, repl: str) -> None:
        nonlocal text
        text, n = re.subn(pattern, repl, text, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"default.toml no longer matches {pattern!r}; update scripts/new_city.py")

    swap(r'^id = ".*"$', f'id = "{a.city_id}"')
    swap(r'^name = ".*"$', f'name = "{a.name}"')
    swap(r"^center = \[.*\]$", f"center = [{a.lat}, {a.lon}]")
    swap(r"^radius_m = \d+$", f"radius_m = {int(a.radius_km * 1000)}")
    swap(r'^snapshot = ".*"$', f'snapshot = "data/{a.city_id}/snapshot"')
    swap(r'^raster = ".*"$', f'raster = "{a.raster}"')
    swap(r'^source_csv = ".*"$', f'source_csv = "data/{a.city_id}/population/cells.csv"')
    swap(r'^ward_geojson = ".*"$', f'ward_geojson = "data/{a.city_id}/population/wards.geojson"')
    swap(r"^core_radius_m = \d+$", f"core_radius_m = {int(a.radius_km * 1000 * 0.8)}")

    out = ROOT / "config" / "cities" / f"{a.city_id}.toml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    (ROOT / "data" / a.city_id / "population").mkdir(parents=True, exist_ok=True)
    rel = out.relative_to(ROOT)
    print(f"Wrote {rel}. Build its data (slow, needs internet), then run the API with it:\n")
    print(f"  export GOLDENHOUR_CONFIG={rel}")
    print("  python -m scripts.fetch_population   # WorldPop cells + OSM ward polygons")
    print("  python -m scripts.build_snapshot     # OSM roads + hospitals")
    print("  python -m scripts.precompute && uvicorn src.api.app:app")
    print("\nOptional: set hospitals.curated_csv using data/templates/hospitals_curated_template.csv.")


if __name__ == "__main__":
    main()
