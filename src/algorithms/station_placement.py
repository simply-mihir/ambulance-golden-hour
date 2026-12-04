"""Greedy maximum-coverage algorithm for optimal ambulance station placement."""

from __future__ import annotations

import math
from dataclasses import dataclass

from src.algorithms.graph import RoadGraph
from src.algorithms.multi_source import MultiSourceResult, multi_source_dijkstra


@dataclass
class PlacedStation:
    """A recommended new ambulance station with marginal and cumulative impact."""

    rank: int
    node_id: int
    lat: float
    lon: float
    ward_name: str
    newly_covered_population: float
    cumulative_newly_covered: float
    coverage_pct_after: float


@dataclass
class PlacementPlan:
    """Complete greedy placement plan for k=1..max_k stations."""

    threshold_seconds: float
    baseline_covered_population: float
    total_population: float
    baseline_coverage_pct: float
    stations: list[PlacedStation]


def select_candidate_nodes(
    graph: RoadGraph,
    uncovered_nodes: set[int],
    node_pop: dict[int, float],
    grid_size_deg: float = 0.006,
    max_candidates: int = 250,
) -> list[int]:
    """Select one representative road node per spatial grid cell in uncovered areas.

    Prioritizes grid cells with the highest uncovered population.
    """
    if not uncovered_nodes:
        return []

    cells: dict[tuple[int, int], tuple[float, int, float]] = {}
    # cell -> (total_uncovered_pop_in_cell, best_node_id, best_node_pop)
    for nid in uncovered_nodes:
        lat, lon = graph.nodes[nid]
        cell = (int(math.floor(lat / grid_size_deg)), int(math.floor(lon / grid_size_deg)))
        pop = node_pop.get(nid, 0.0)
        if cell not in cells:
            cells[cell] = (pop, nid, pop)
        else:
            tot, best_nid, best_pop = cells[cell]
            if pop > best_pop:
                cells[cell] = (tot + pop, nid, pop)
            else:
                cells[cell] = (tot + pop, best_nid, best_pop)

    ranked_cells = sorted(cells.values(), key=lambda x: x[0], reverse=True)
    return [best_nid for _, best_nid, _ in ranked_cells[:max_candidates]]


def greedy_max_coverage(
    graph: RoadGraph,
    existing_sources: list[int],
    node_pop: dict[int, float],
    node_ward_name: dict[int, str],
    threshold_seconds: float = 600.0,
    max_k: int = 10,
    baseline: MultiSourceResult | None = None,
    reverse: bool = False,
) -> PlacementPlan:
    """Greedily place up to max_k new ambulance stations to maximize covered population.

    Uses bounded Dijkstra from spatial candidate nodes and submodular greedy selection.
    """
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
            stations=[],
        )

    candidates = select_candidate_nodes(graph, still_uncovered, node_pop)

    # Precompute the uncovered nodes each candidate can reach within threshold_seconds.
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
        for u in reach_sets[best_cand]:
            still_uncovered.discard(u)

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
                node_id=best_cand,
                lat=lat,
                lon=lon,
                ward_name=node_ward_name.get(best_cand, "Unknown Ward"),
                newly_covered_population=best_gain,
                cumulative_newly_covered=cumulative_new,
                coverage_pct_after=cov_pct,
            )
        )

    return PlacementPlan(
        threshold_seconds=threshold_seconds,
        baseline_covered_population=baseline_covered,
        total_population=total_pop,
        baseline_coverage_pct=baseline_pct,
        stations=stations,
    )
