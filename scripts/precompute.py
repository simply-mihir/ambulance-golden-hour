"""Write processed artifacts and print headline metrics: python -m scripts.precompute"""

from __future__ import annotations

import csv
import json
import platform
from importlib.metadata import version
from pathlib import Path
from typing import Any

from src.api.app import CityService
from src.config import ROOT, load_config

OUT_DIR = ROOT / "data" / "processed"


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def precompute(
    service: CityService, out_dir: Path = OUT_DIR, scenario: str = "normal", threshold: int | None = None
) -> dict[str, Any]:
    cfg = load_config()
    threshold = threshold or cfg["coverage"]["default_threshold_min"]
    out_dir.mkdir(parents=True, exist_ok=True)
    ds, cov = service.dataset, service.access_coverage

    features = []
    for nid, pop in ds.node_pop.items():
        if pop <= 0:
            continue
        lat, lon = ds.graph.nodes[nid]
        src = cov.nearest_source.get(nid)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "node_id": nid,
                    "population": pop,
                    "ward_id": ds.node_ward[nid].id,
                    "travel_time_min": cov.dist[nid] / 60.0 if nid in cov.dist else None,
                    "hospital_id": service.hospital_by_node[src].id if src is not None else None,
                },
            }
        )

    overview = service.overview_v1(threshold, scenario=scenario)
    wards = service.wards(threshold, scenario=scenario)["wards"]
    hospitals = service.hospitals(threshold, scenario)["hospitals"]
    results = []
    for k in (0, 1, 3):
        opt = service.optimize(threshold, k, scenario=scenario)
        results.append(
            {key: opt[key] for key in (
                "k", "final_covered_population", "coverage_pct_after",
                "mean_time_after_min", "p90_time_after_min",
            )}
        )

    documents = {
        "coverage_cells.geojson": {"type": "FeatureCollection", "features": features},
        "overview.json": overview,
        "optimization.json": service.optimize(threshold, cfg["optimization"]["max_k"], scenario=scenario),
        "results_table.json": results,
        "data_quality.json": ds.quality,
        "run_metadata.json": {
            "config": cfg,
            "python": platform.python_version(),
            "packages": {p: version(p) for p in ("osmnx", "networkx", "fastapi")},
        },
    }
    for name, doc in documents.items():
        (out_dir / name).write_text(json.dumps(doc, indent=2), encoding="utf-8")
    _write_csv(out_dir / "ward_stats.csv", wards)
    _write_csv(out_dir / "hospital_stats.csv", hospitals)
    return {"overview": overview, "results": results, "quality": ds.quality}


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="normal", choices=list(load_config()["traffic_scenarios"]))
    ap.add_argument("--threshold", type=int)
    args = ap.parse_args()
    summary = precompute(CityService(), scenario=args.scenario, threshold=args.threshold)
    ov = summary["overview"]
    print(json.dumps(summary["quality"], indent=2))
    print(
        f"Within {ov['threshold_min']} min: {ov['population_covered']:,} of "
        f"{ov['population_total']:,} ({ov['population_covered_pct']}%), "
        f"mean {ov['weighted_mean_time_min']} min, p90 {ov['weighted_p90_time_min']} min"
    )
    print(f"Scenario: {args.scenario}")
    for row in summary["results"]:
        print(row)
    print(f"Artifacts written to {OUT_DIR}")
