"""Calibrate the congestion multiplier from observed trips (GPS traces, taxi or ambulance logs).

Input CSV columns: origin_lat, origin_lon, dest_lat, dest_lon, observed_seconds[, hour]
Each trip is routed on the model graph at multiplier 1.0 and compared with what was observed.
The median of observed / modelled time is the measured multiplier; the spread is reported so you
can see how uniform congestion really is. Nothing here invents data: no input, no calibration.
"""

from __future__ import annotations

import csv
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

from src.algorithms.graph import RoadGraph, haversine_meters
from src.algorithms.shortest_path import astar

MIN_MODEL_SECONDS = 120.0   # very short trips are dominated by start-up noise
MAX_SNAP_M = 500.0


def _q(vals: list[float], p: float) -> float:
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, round(p * (len(s) - 1))))]


def calibrate(graph: RoadGraph, rows: list[dict[str, str]], source: str = "observed trips") -> dict:
    ratios: list[float] = []
    by_hour: dict[int, list[float]] = {}
    skipped = 0
    for r in rows:
        try:
            lat0, lon0, lat1, lon1 = (float(r[k]) for k in ("origin_lat", "origin_lon", "dest_lat", "dest_lon"))
            observed = float(r["observed_seconds"])
        except (KeyError, ValueError):
            skipped += 1
            continue
        if not all(map(math.isfinite, (lat0, lon0, lat1, lon1, observed))) or observed <= 0:
            skipped += 1
            continue
        a, b = graph.nearest_node(lat0, lon0), graph.nearest_node(lat1, lon1)
        if (a is None or b is None
                or haversine_meters(lat0, lon0, *graph.nodes[a]) > MAX_SNAP_M
                or haversine_meters(lat1, lon1, *graph.nodes[b]) > MAX_SNAP_M):
            skipped += 1
            continue
        res = astar(graph, a, b)
        if not res.found or res.cost_seconds < MIN_MODEL_SECONDS:
            skipped += 1
            continue
        ratio = observed / res.cost_seconds
        ratios.append(ratio)
        if r.get("hour", "").strip().isdigit():
            by_hour.setdefault(int(r["hour"]) % 24, []).append(ratio)
    if len(ratios) < 5:
        raise ValueError(f"Only {len(ratios)} usable trips ({skipped} skipped); need at least 5 for a stable median.")
    return {
        "multiplier": round(statistics.median(ratios), 3),
        "p25": round(_q(ratios, 0.25), 3),
        "p75": round(_q(ratios, 0.75), 3),
        "trips_used": len(ratios),
        "trips_skipped": skipped,
        "by_hour": {str(h): round(statistics.median(v), 3) for h, v in sorted(by_hour.items()) if len(v) >= 5},
        "source": source,
        "calibrated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def read_trips(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_measured(root: Path) -> dict | None:
    """The stored calibration, or None when no observed data has been supplied."""
    f = root / "data" / "calibration" / "traffic.json"
    if not f.exists():
        return None
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if float(d["multiplier"]) > 0 else None
    except (ValueError, KeyError, OSError):
        return None
