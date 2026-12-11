"""Compact on-disk snapshot of the processed road network and hospitals.

A fresh clone can start from the snapshot in seconds instead of re-downloading OpenStreetMap
(30+ minutes, ~2 GB RAM). The snapshot is the OSM extract exactly as it was when built, so it
also pins the data version for reproducibility.
"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from src.algorithms.graph import RoadGraph


def save_snapshot(dataset: Any, directory: Path, explicit_speed_edge_pct: float) -> None:
    from src.config import load_config

    directory.mkdir(parents=True, exist_ok=True)
    g = dataset.graph
    node_ids = np.array(list(g.nodes), dtype=np.int64)
    index = {int(n): i for i, n in enumerate(node_ids)}
    coords = np.array([g.nodes[int(n)] for n in node_ids], dtype=np.float64)
    src, dst, secs, meters = [], [], [], []
    for u, edges in g.adj.items():
        for v, t, length in edges:
            src.append(index[u])
            dst.append(index[v])
            secs.append(t)
            meters.append(length)
    np.savez_compressed(
        directory / "graph.npz",
        node_ids=node_ids,
        lat=coords[:, 0],
        lon=coords[:, 1],
        src=np.array(src, dtype=np.int32),
        dst=np.array(dst, dtype=np.int32),
        seconds=np.array(secs, dtype=np.float32),
        meters=np.array(meters, dtype=np.float32),
    )
    with (directory / "hospitals.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "name", "lat", "lon", "node_id", "snap_distance_m", "emergency", "trauma", "beds"])
        for h in dataset.hospitals:
            w.writerow([h.id, h.name, h.lat, h.lon, h.node_id, round(h.snap_distance_m, 1),
                        h.emergency_department or "", h.trauma_level or "", h.beds or ""])
    cfg = load_config()
    (directory / "meta.json").write_text(
        json.dumps(
            {
                "source": "OpenStreetMap contributors (ODbL), via OSMnx",
                "built_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "center": cfg["city"]["center"],
                "radius_m": cfg["city"]["radius_m"],
                "nodes": len(node_ids),
                "edges": len(src),
                "hospital_filter": "emergency=yes" if cfg["hospitals"]["osm_require_emergency_yes"] else "all",
                "explicit_speed_edge_pct": explicit_speed_edge_pct,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def load_snapshot(directory: Path) -> tuple[RoadGraph, list[Any], dict[str, Any]]:
    from src.data.city_loader import Hospital

    z = np.load(directory / "graph.npz")
    ids = z["node_ids"].tolist()
    graph = RoadGraph()
    for nid, lat, lon in zip(ids, z["lat"].tolist(), z["lon"].tolist()):
        graph.add_node(nid, lat, lon)
    for s, d, t, m in zip(z["src"].tolist(), z["dst"].tolist(), z["seconds"].tolist(), z["meters"].tolist()):
        graph.add_edge(ids[s], ids[d], t, m)
    graph.update_max_speed()
    with (directory / "hospitals.csv").open(newline="", encoding="utf-8") as f:
        hospitals = [
            Hospital(
                id=r["id"], name=r["name"], lat=float(r["lat"]), lon=float(r["lon"]),
                node_id=int(r["node_id"]), snap_distance_m=float(r["snap_distance_m"]),
                emergency_department=r["emergency"] or None,
                trauma_level=r["trauma"] or None, beds=r["beds"] or None,
            )
            for r in csv.DictReader(f)
        ]
    meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
    return graph, hospitals, meta
