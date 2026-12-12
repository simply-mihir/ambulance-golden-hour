"""Maximum-coverage station siting: lazy greedy, swap refinement, certified bound, equity weights."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.algorithms.graph import RoadGraph, haversine_meters
from src.algorithms.min_heap import MinHeap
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
    objective: str = "population"
    # Internals kept so the plan can be refined for any k without recomputing reach sets.
    reach_sets: dict[int, list[int]] = field(default_factory=dict, repr=False)
    node_pop: dict[int, float] = field(default_factory=dict, repr=False)
    node_weight: dict[int, float] = field(default_factory=dict, repr=False)
    node_ward_name: dict[int, str] = field(default_factory=dict, repr=False)
    graph: object | None = field(default=None, repr=False)
    uncovered_total: float = 0.0
    _selections: dict = field(default_factory=dict, repr=False)

    def select(self, k: int, improve: bool = True) -> "Selection":
        """Best-known k stations: lazy greedy, then swap refinement, with a certified bound."""
        key = (k, improve)
        if key not in self._selections:
            self._selections[key] = _build_selection(self, k, improve)
        return self._selections[key]


@dataclass
class Selection:
    """k chosen stations with the evidence about how good the choice is."""

    stations: list[PlacedStation]
    weighted_value: float
    greedy_weighted_value: float
    upper_bound: float
    swaps: int
    greedy_sites: list[int] = field(default_factory=list)

    @property
    def certified_ratio(self) -> float:
        """Value achieved / upper bound on the best possible value over the same candidates."""
        return 1.0 if self.upper_bound <= 0 else min(1.0, self.weighted_value / self.upper_bound)

    @property
    def improvement_over_greedy_pct(self) -> float:
        g = self.greedy_weighted_value
        return 0.0 if g <= 0 else 100.0 * (self.weighted_value - g) / g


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


def _gain(reach: list[int], weight: dict[int, float], covered: set[int] | dict[int, int]) -> float:
    return sum(weight[u] for u in reach if u not in covered)


def lazy_greedy(
    reach_sets: dict[int, list[int]], weight: dict[int, float], k: int
) -> list[int]:
    """CELF lazy greedy for monotone submodular max coverage (deterministic ties by node id)."""
    total = {c: sum(weight[u] for u in r) for c, r in reach_sets.items()}
    heap: MinHeap[int] = MinHeap()
    for c in sorted(reach_sets):
        heap.push((-total[c], c), c)
    covered: set[int] = set()
    chosen: list[int] = []
    fresh: dict[int, int] = {}
    while heap and len(chosen) < k:
        (neg, _), c = heap.pop_min()
        if fresh.get(c) == len(chosen) or not chosen:
            if -neg <= 0.0:
                break
            chosen.append(c)
            covered.update(reach_sets[c])
        else:
            g = _gain(reach_sets[c], weight, covered)
            fresh[c] = len(chosen)
            heap.push((-g, c), c)
    return chosen


def swap_refine(
    reach_sets: dict[int, list[int]], weight: dict[int, float], chosen: list[int], max_passes: int = 3
) -> tuple[list[int], int]:
    """1-swap local search: replace one chosen site by the best outside candidate while it helps."""
    chosen = list(chosen)
    total = {c: sum(weight[u] for u in r) for c, r in reach_sets.items()}
    by_total = sorted(reach_sets, key=lambda c: (-total[c], c))
    count: dict[int, int] = {}
    for c in chosen:
        for u in reach_sets[c]:
            count[u] = count.get(u, 0) + 1
    swaps = 0
    for _ in range(max_passes):
        changed = False
        for i, s in enumerate(list(chosen)):
            for u in reach_sets[s]:
                count[u] -= 1
                if count[u] == 0:
                    del count[u]
            best_gain, best = _gain(reach_sets[s], weight, count), s
            others = set(chosen) - {s}
            for c in by_total:
                if total[c] <= best_gain:  # no remaining candidate can beat the incumbent
                    break
                if c in others or c == s:
                    continue
                g = _gain(reach_sets[c], weight, count)
                if g > best_gain + 1e-9:
                    best_gain, best = g, c
            for u in reach_sets[best]:
                count[u] = count.get(u, 0) + 1
            if best != s:
                chosen[i] = best
                swaps += 1
                changed = True
        if not changed:
            break
    return chosen, swaps


def coverage_value(reach_sets: dict[int, list[int]], weight: dict[int, float], chosen: list[int]) -> float:
    covered: set[int] = set()
    for c in chosen:
        covered.update(reach_sets[c])
    return sum(weight[u] for u in covered)


def upper_bound(
    reach_sets: dict[int, list[int]], weight: dict[int, float], chosen: list[int], k: int
) -> float:
    """Valid upper bound on the best k-site value: OPT <= f(S) + (k largest marginals over S).

    Holds for any set S when f is monotone submodular, so the tightest bound over the empty
    set and every prefix of the chosen sites is returned.
    """
    best = math.inf
    covered: set[int] = set()
    for j in range(len(chosen) + 1):
        if j:
            covered.update(reach_sets[chosen[j - 1]])
        base = sum(weight[u] for u in covered)
        gains = sorted((_gain(r, weight, covered) for r in reach_sets.values()), reverse=True)
        best = min(best, base + sum(gains[:k]))
    return best


def _build_selection(plan: "PlacementPlan", k: int, improve: bool) -> Selection:
    reach, weight = plan.reach_sets, plan.node_weight
    greedy = lazy_greedy(reach, weight, k)
    greedy_value = coverage_value(reach, weight, greedy)
    chosen, swaps = swap_refine(reach, weight, greedy) if (improve and greedy) else (greedy, 0)
    value = coverage_value(reach, weight, chosen)
    bound = upper_bound(reach, weight, chosen, k) if chosen else 0.0

    # Present sites in the order of their marginal contribution.
    covered: set[int] = set()
    remaining = list(chosen)
    ordered: list[int] = []
    while remaining:
        best = max(remaining, key=lambda c: (_gain(reach[c], weight, covered), -c))
        ordered.append(best)
        remaining.remove(best)
        covered.update(reach[best])

    covered = set()
    cumulative = 0.0
    stations: list[PlacedStation] = []
    for rank, c in enumerate(ordered, start=1):
        wards: dict[str, float] = {}
        gain_pop, cells = 0.0, 0
        for u in reach[c]:
            if u in covered:
                continue
            covered.add(u)
            pop = plan.node_pop.get(u, 0.0)
            gain_pop += pop
            cells += pop > 0
            name = plan.node_ward_name.get(u, "Unknown Ward")
            wards[name] = wards.get(name, 0.0) + pop
        cumulative += gain_pop
        lat, lon = plan.graph.nodes[c]
        stations.append(
            PlacedStation(
                rank=rank,
                candidate_id=f"C_{rank:04d}",
                node_id=c,
                lat=lat,
                lon=lon,
                ward_name=plan.node_ward_name.get(c, "Unknown Ward"),
                newly_covered_population=gain_pop,
                cumulative_newly_covered=cumulative,
                coverage_pct_after=(plan.baseline_covered_population + cumulative)
                / plan.total_population * 100.0 if plan.total_population > 0 else 0.0,
                beneficiary_wards=[w for w, _ in sorted(wards.items(), key=lambda it: -it[1])[:4]],
                newly_covered_cells=cells,
            )
        )
    return Selection(stations, value, greedy_value, bound, swaps, greedy)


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
    node_multiplier: dict[int, float] | None = None,
    objective: str = "population",
    candidate_region: set[int] | None = None,
) -> PlacementPlan:
    """Build the siting plan: candidates, their coverage sets and the nested greedy stations.

    node_multiplier scales each node's weight in the objective (used for equity weighting);
    reported gains are always real people.
    """
    if baseline is None:
        baseline = multi_source_dijkstra(graph, existing_sources, reverse=reverse)

    total_pop = sum(node_pop.values())
    still_uncovered: set[int] = set()
    baseline_covered = 0.0
    for nid, pop in node_pop.items():
        if baseline.dist.get(nid, math.inf) <= threshold_seconds:
            baseline_covered += pop
        elif pop > 0.0:
            still_uncovered.add(nid)

    baseline_pct = (baseline_covered / total_pop * 100.0) if total_pop > 0 else 0.0
    weight = {u: node_pop[u] * (node_multiplier.get(u, 1.0) if node_multiplier else 1.0) for u in still_uncovered}

    reach_sets: dict[int, list[int]] = {}
    if still_uncovered and max_k > 0:
        candidates = select_candidate_nodes(
            graph=graph,
            # Sites may be restricted to a region; coverage is still counted over everyone.
            uncovered_nodes=still_uncovered if candidate_region is None else still_uncovered & candidate_region,
            node_pop=weight,  # rank candidates by the same weights the objective uses
            min_candidate_spacing_m=min_candidate_spacing_m,
            max_candidates=max_candidates,
            strategy=candidate_strategy,
        )
        for cand in candidates:
            res = multi_source_dijkstra(graph, [cand], max_time_seconds=threshold_seconds, reverse=reverse)
            covered_by_cand = [u for u in res.dist if u in still_uncovered]
            if covered_by_cand:
                reach_sets[cand] = covered_by_cand

    plan = PlacementPlan(
        threshold_seconds=threshold_seconds,
        baseline_covered_population=baseline_covered,
        total_population=total_pop,
        baseline_coverage_pct=baseline_pct,
        candidate_strategy=candidate_strategy,
        min_candidate_spacing_m=min_candidate_spacing_m,
        stations=[],
        objective=objective,
        reach_sets=reach_sets,
        node_pop=node_pop,
        node_weight=weight,
        node_ward_name=node_ward_name,
        graph=graph,
        uncovered_total=sum(node_pop[u] for u in still_uncovered),
    )
    if reach_sets:
        plan.stations = plan.select(max_k, improve=False).stations  # nested greedy prefixes
    return plan
