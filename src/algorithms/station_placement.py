"""Greedy maximum-coverage algorithm for optimal ambulance station placement."""

from __future__ import annotations

import math
from dataclasses import dataclass

from src.algorithms.graph import RoadGraph, haversine_meters
from src.algorithms.multi_source import MultiSourceResult, multi_source_dijkstra


@dataclass
class PlacedStation:
    """A recommended new ambulance station with marginal gain and beneficiary ward breakdown."""

    rank: int
    candidate_id: str
    node_id: int
    lat: float
    lon: float
    ward_name: str
    newly_covered_population: float
    cumulative_newly_covered: float
    coverage_pct_after: float
    beneficiary_wards: list[str]
    newly_covered_cells: int = 0


@dataclass
class PlacementPlan:
    """Complete greedy placement plan for k=1..max_k stations."""

    threshold_seconds: float
    baseline_covered_population: float
    total_population: float
    baseline_coverage_pct: float
    candidate_strategy: str
    min_candidate_spacing_m: float
    stations: list[PlacedStation]


def select_candidate_nodes(
    graph: RoadGraph,
    uncovered_nodes: set[int],
    node_pop: dict[int, float],
    min_candidate_spacing_m: float = 1000.0,
    max_candidates: int = 250,
    strategy: str = "underserved_population",
) -> list[int]:
    """Select spatially separated candidate road nodes from underserved regions.

    Uses spatial grid aggregation + minimum spacing filter so candidates do not cluster.
    """
    if not uncovered_nodes:
        return []

    if strategy == "underserved_population":
        # Score each ~550m spatial cell by total uncovered population, pick representative node
        grid_deg = max(0.004, min_candidate_spacing_m / 111_000.0 * 0.65)
        cells: dict[tuple[int, int], tuple[float, int, float]] = {}
        for nid in sorted(uncovered_nodes):
            lat, lon = graph.nodes[nid]
            cell = (int(math.floor(lat / grid_deg)), int(math.floor(lon / grid_deg)))
            pop = node_pop.get(nid, 0.0)
            if cell not in cells:
                cells[cell] = (pop, nid, pop)
            else:
                tot, best_nid, best_pop = cells[cell]
                if (pop, -nid) > (best_pop, -best_nid):
                    cells[cell] = (tot + pop, nid, pop)
                else:
                    cells[cell] = (tot + pop, best_nid, best_pop)
        ordered = [best_nid for _, best_nid, _ in sorted(cells.values(), key=lambda x: x[0], reverse=True)]
    else:
        ordered = sorted(uncovered_nodes, key=lambda n: node_pop.get(n, 0.0), reverse=True)

    selected: list[int] = []
    selected_coords: list[tuple[float, float]] = []
    for nid in ordered:
        lat, lon = graph.nodes[nid]
        if min_candidate_spacing_m > 0 and any(
            haversine_meters(lat, lon, slat, slon) < min_candidate_spacing_m
            for slat, slon in selected_coords
        ):
            continue
        selected.append(nid)
        selected_coords.append((lat, lon))
        if len(selected) >= max_candidates:
            break
    return selected


def greedy_max_coverage(
    graph: RoadGraph,
    existing_sources: list[int],
    node_pop: dict[int, float],
    node_ward_name: dict[int, str],
    threshold_seconds: float = 600.0,
    max_k: int = 10,
    baseline: MultiSourceResult | None = None,
    reverse: bool = False,
    min_candidate_spacing_m: float = 1000.0,
    candidate_strategy: str = "underserved_population",
    max_candidates: int = 250,
) -> PlacementPlan:
    """Greedily place up to max_k new ambulance stations to maximize newly covered population."""
    if baseline is None:
        baseline = multi_source_dijkstra(graph, existing_sources, reverse=reverse)

    total_pop = sum(node_pop.values())
    still_uncovered: set[int] = set()
    baseline_covered = 0.0

    for nid, pop in node_pop.items():
        d = baseline.dist.get(nid, math.inf)
        if d <= threshold_seconds:
            baseline_covered += pop
        else:
            still_uncovered.add(nid)

    baseline_pct = (baseline_covered / total_pop * 100.0) if total_pop > 0 else 0.0

    if not still_uncovered or max_k <= 0:
        return PlacementPlan(
            threshold_seconds=threshold_seconds,
            baseline_covered_population=baseline_covered,
            total_population=total_pop,
            baseline_coverage_pct=baseline_pct,
            candidate_strategy=candidate_strategy,
            min_candidate_spacing_m=min_candidate_spacing_m,
            stations=[],
        )

    candidates = select_candidate_nodes(
        graph=graph,
        uncovered_nodes=still_uncovered,
        node_pop=node_pop,
        min_candidate_spacing_m=min_candidate_spacing_m,
        max_candidates=max_candidates,
        strategy=candidate_strategy,
    )

    reach_sets: dict[int, list[int]] = {}
    for cand in candidates:
        res = multi_source_dijkstra(
            graph,
            [cand],
            max_time_seconds=threshold_seconds,
            reverse=reverse,
        )
        covered_by_cand = [u for u in res.dist if u in still_uncovered]
        if covered_by_cand:
            reach_sets[cand] = covered_by_cand

    stations: list[PlacedStation] = []
    cumulative_new = 0.0
    used_candidates: set[int] = set()

    for rank in range(1, max_k + 1):
        best_cand: int | None = None
        best_gain = 0.0

        for cand, reach in reach_sets.items():
            if cand in used_candidates:
                continue
            gain = sum(node_pop.get(u, 0.0) for u in reach if u in still_uncovered)
            if gain > best_gain:
                best_gain = gain
                best_cand = cand

        if best_cand is None or best_gain <= 0.0:
            break

        used_candidates.add(best_cand)
        ward_gains: dict[str, float] = {}
        new_cells = 0
        for u in reach_sets[best_cand]:
            if u in still_uncovered:
                new_cells += node_pop.get(u, 0.0) > 0
                wname = node_ward_name.get(u, "Unknown Ward")
                ward_gains[wname] = ward_gains.get(wname, 0.0) + node_pop.get(u, 0.0)
                still_uncovered.discard(u)

        top_wards = [
            w for w, _ in sorted(ward_gains.items(), key=lambda item: item[1], reverse=True)[:4]
        ]

        cumulative_new += best_gain
        lat, lon = graph.nodes[best_cand]
        cov_pct = (
            (baseline_covered + cumulative_new) / total_pop * 100.0
            if total_pop > 0
            else 0.0
        )

        stations.append(
            PlacedStation(
                rank=rank,
                candidate_id=f"C_{rank:04d}",
                node_id=best_cand,
                lat=lat,
                lon=lon,
                ward_name=node_ward_name.get(best_cand, "Unknown Ward"),
                newly_covered_population=best_gain,
                cumulative_newly_covered=cumulative_new,
                coverage_pct_after=cov_pct,
                beneficiary_wards=top_wards,
                newly_covered_cells=new_cells,
            )
        )

    return PlacementPlan(
        threshold_seconds=threshold_seconds,
        baseline_covered_population=baseline_covered,
        total_population=total_pop,
        baseline_coverage_pct=baseline_pct,
        candidate_strategy=candidate_strategy,
        min_candidate_spacing_m=min_candidate_spacing_m,
        stations=stations,
    )
