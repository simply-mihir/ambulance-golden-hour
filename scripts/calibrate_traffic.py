"""Turn observed trips into a measured traffic scenario.

python -m scripts.calibrate_traffic path/to/trips.csv [--source "Fleet GPS, Nov 2026"]

Writes data/calibration/traffic.json; the API then offers a "measured" scenario beside free_flow,
normal and peak. Columns: origin_lat, origin_lon, dest_lat, dest_lon, observed_seconds[, hour].
See data/templates/observed_trips_template.csv.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.config import ROOT
from src.data.calibration import calibrate, read_trips
from src.data.city_loader import load_bengaluru_dataset


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trips_csv", type=Path)
    ap.add_argument("--source", default="observed trips (user supplied)")
    ap.add_argument("--note", default="", help="Caveat shown next to the measured scenario (what the trips represent)")
    a = ap.parse_args()
    out = calibrate(load_bengaluru_dataset().graph, read_trips(a.trips_csv), a.source)
    if a.note:
        out["note"] = a.note
    dest = ROOT / "data" / "calibration" / "traffic.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    print(f"\nWrote {dest}. Restart the API to use the measured scenario.")


if __name__ == "__main__":
    main()
