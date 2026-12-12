"""Population-weighted accessibility analytics, travel-time bands, ward & hospital summaries."""

from __future__ import annotations

import math
from typing import Any

from src.algorithms.multi_source import MultiSourceResult
from src.data.city_loader import CityDataset


def weighted_mean(values: list[float], weights: list[float]) -> float:
    """Compute population-weighted arithmetic mean."""
    total_w = sum(weights)
    if total_w <= 0.0:
        return 0.0
    return sum(v * w for v, w in zip(values, weights)) / total_w


def weighted_quantile(values: list[float], weights: list[float], q: float) -> float:
    """Compute population-weighted quantile q in [0, 1]."""
    if not values or not weights:
        return 0.0
    pairs = sorted((v, w) for v, w in zip(values, weights) if w > 0.0)
    if not pairs:
        return 0.0
    total_w = sum(w for _, w in pairs)
    cutoff = q * total_w
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= cutoff:
            return v
    return pairs[-1][0]


def travel_time_band(minutes: float) -> str:
    """Classify travel time in minutes into standard 4-tier band."""
    if minutes <= 10.0:
        return "0-10"
    if minutes <= 20.0:
        return "10-20"
    if minutes <= 30.0:
        return "20-30"
    return "30+"


def compute_population_stats(
    node_pop: dict[int, float],
    cov: MultiSourceResult,
    threshold_min: float,
    time_scale: float = 1.0,
) -> dict[str, Any]:
    """Compute citywide weighted accessibility metrics, 4-band split, and 5-min histogram."""
    vals_min: list[float] = []
    weights: list[float] = []

    bands = {"0-10": 0.0, "10-20": 0.0, "20-30": 0.0, "30+": 0.0}
    hist_labels = ["0-5", "5-10", "10-15", "15-20", "20-25", "25-30", "30-35", "35+"]
    hist_counts = {lbl: 0.0 for lbl in hist_labels}

    covered = 0.0
    total = 0.0
    unreachable = 0.0

    for nid, pop in node_pop.items():
        if pop <= 0.0:
            continue
        t_sec = cov.dist.get(nid, math.inf)
        t_min = t_sec * time_scale / 60.0
        total += pop
        if math.isinf(t_min):
            # Counted as uncovered, but excluded from time statistics.
            unreachable += pop
        else:
            vals_min.append(t_min)
            weights.append(pop)
        if t_min <= threshold_min:
            covered += pop

        bands[travel_time_band(t_min)] += pop
        bucket_idx = 7 if math.isinf(t_min) else min(7, int(t_min // 5.0))
        hist_counts[hist_labels[bucket_idx]] += pop

    uncovered = max(0.0, total - covered)
    cov_pct = (covered / total * 100.0) if total > 0 else 0.0

    return {
        "population_total": round(total),
        "population_covered": round(covered),
        "population_covered_pct": round(cov_pct, 2),
        "population_uncovered": round(uncovered),
        "population_unreachable": round(unreachable),
        "cdf": [
            {
                "minutes": m,
                "pct": round(100.0 * sum(w for v, w in zip(vals_min, weights) if v <= m) / total, 2)
                if total > 0
                else 0.0,
            }
            for m in range(0, 61, 2)
        ],
        "weighted_mean_time_min": round(weighted_mean(vals_min, weights), 2),
        "weighted_median_time_min": round(weighted_quantile(vals_min, weights, 0.5), 2),
        "weighted_p90_time_min": round(weighted_quantile(vals_min, weights, 0.9), 2),
        "bands": [
            {
                "band": b,
                "population": round(pop),
                "pct": round((pop / total * 100.0) if total > 0 else 0.0, 1),
            }
            for b, pop in bands.items()
        ],
        "histogram": [
            {
                "bucket": lbl,
                "population": round(hist_counts[lbl]),
                "pct": round((hist_counts[lbl] / total * 100.0) if total > 0 else 0.0, 1),
            }
            for lbl in hist_labels
        ],
    }


def compute_ward_metrics(
    dataset: CityDataset,
    cov: MultiSourceResult,
    threshold_min: float,
    time_scale: float = 1.0,
) -> list[dict[str, Any]]:
    """Aggregate population-weighted response-time metrics per ward."""
    grouped: dict[str, dict[str, Any]] = {}

    for nid, pop in dataset.node_pop.items():
        w = dataset.node_ward[nid]
        entry = grouped.setdefault(
            w.id,
            {
                "ward_id": w.id,
                "ward": w.name,
                "zone": w.zone,
                "vals": [],
                "weights": [],
                "covered": 0.0,
                "total": 0.0,
            },
        )
        t_sec = cov.dist.get(nid, math.inf)
        if pop <= 0.0:
            continue
        t_min = t_sec * time_scale / 60.0
        if not math.isinf(t_min):
            entry["vals"].append(t_min)
            entry["weights"].append(pop)
        entry["total"] += pop
        if t_min <= threshold_min:
            entry["covered"] += pop

    rows: list[dict[str, Any]] = []
    for e in grouped.values():
        tot = e["total"]
        if tot <= 0:
            continue
        uncov = max(0.0, tot - e["covered"])
        cov_pct = (e["covered"] / tot * 100.0) if tot > 0 else 0.0
        beyond_pct = 100.0 - cov_pct
        rows.append(
            {
                "ward_id": e["ward_id"],
                "ward": e["ward"],
                "zone": e["zone"],
                "unassigned": e["ward_id"] == "W_UNASSIGNED",
                "total_population": round(tot),
                "covered_population": round(e["covered"]),
                "uncovered_population": round(uncov),
                "coverage_pct": round(cov_pct, 1),
                "pct_beyond_target": round(beyond_pct, 1),
                "avg_response_min": round(weighted_mean(e["vals"], e["weights"]), 1),
                "p90_response_min": round(weighted_quantile(e["vals"], e["weights"], 0.9), 1),
            }
        )
    rows.sort(key=lambda r: r["uncovered_population"], reverse=True)
    return rows


def compute_hospital_catchments(
    dataset: CityDataset,
    baseline_cov: MultiSourceResult,
    threshold_min: float,
    time_scale: float = 1.0,
) -> list[dict[str, Any]]:
    """Compute road-network catchment population and access-time distribution per hospital."""
    by_node = {h.node_id: h for h in dataset.hospitals}
    acc: dict[str, dict[str, Any]] = {
        h.id: {
            "hospital": h,
            "vals": [],
            "weights": [],
            "within_target": 0.0,
            "total": 0.0,
            "wards": set(),
        }
        for h in dataset.hospitals
    }

    for nid, pop in dataset.node_pop.items():
        src = baseline_cov.nearest_source.get(nid)
        if pop <= 0.0 or src is None or src not in by_node:
            continue
        h = by_node[src]
        t_min = baseline_cov.dist[nid] * time_scale / 60.0
        rec = acc[h.id]
        rec["vals"].append(t_min)
        rec["weights"].append(pop)
        rec["total"] += pop
        if t_min <= threshold_min:
            rec["within_target"] += pop
        rec["wards"].add(dataset.node_ward[nid].id)

    results: list[dict[str, Any]] = []
    for rec in acc.values():
        h = rec["hospital"]
        results.append(
            {
                "id": h.id,
                "name": h.name,
                "lat": h.lat,
                "lon": h.lon,
                "node_id": h.node_id,
                "catchment_population": round(rec["total"]),
                "within_target_population": round(rec["within_target"]),
                "median_access_min": round(weighted_quantile(rec["vals"], rec["weights"], 0.5), 1),
                "p90_access_min": round(weighted_quantile(rec["vals"], rec["weights"], 0.9), 1),
                "wards_served": len(rec["wards"]),
                "emergency_department": h.emergency_department,
                "trauma_level": h.trauma_level,
                "beds": h.beds,
            }
        )
    results.sort(key=lambda r: r["catchment_population"], reverse=True)
    return results


def erlang_b(units: int, offered_load: float) -> float:
    """Probability that all `units` ambulances at a base are busy (Erlang-B loss formula).

    offered_load = calls per hour x average job hours (an input you must measure).
    """
    if units <= 0:
        return 1.0
    b = 1.0
    for c in range(1, units + 1):
        b = offered_load * b / (c + offered_load * b)
    return b


def expected_covered_fraction(
    node_pop: dict[int, float],
    first: dict[int, float],
    second: dict[int, float],
    limit_seconds: float,
    busy: float,
) -> float:
    """Population share reached in time when a base is busy with probability `busy`.

    A person is served by their nearest base if it is free, otherwise by the next-nearest one.
    """
    total = sum(node_pop.values())
    if total <= 0:
        return 0.0
    got = 0.0
    for n, pop in node_pop.items():
        free = 1.0 if first.get(n, float("inf")) <= limit_seconds else 0.0
        backup = 1.0 if second.get(n, float("inf")) <= limit_seconds else 0.0
        got += pop * ((1.0 - busy) * free + busy * backup)
    return got / total
