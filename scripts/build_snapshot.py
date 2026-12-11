"""Rebuild data/snapshot from live OpenStreetMap (slow): python -m scripts.build_snapshot"""

from __future__ import annotations

import os

os.environ["GOLDENHOUR_NO_SNAPSHOT"] = "1"  # must be set before the loader runs

from src.config import ROOT, load_config  # noqa: E402
from src.data.city_loader import load_bengaluru_dataset  # noqa: E402
from src.data.snapshot import save_snapshot  # noqa: E402

if __name__ == "__main__":
    ds = load_bengaluru_dataset(force_refresh=True)
    if ds.data_source != "osmnx":
        raise SystemExit("Refusing to snapshot a synthetic network.")
    out = ROOT / load_config()["roads"]["snapshot"]
    save_snapshot(ds, out, ds.quality.get("explicit_speed_edge_pct", 0.0))
    print(f"Snapshot written to {out}")
