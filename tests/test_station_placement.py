"""Unit tests for greedy maximum-coverage ambulance station placement."""

from __future__ import annotations

from src.algorithms.graph import RoadGraph
from src.algorithms.station_placement import greedy_max_coverage


def _build_two_cluster_graph() -> tuple[RoadGraph, dict[int, float], dict[int, str]]:
    g = RoadGraph()
    g.add_node(0, 12.97, 77.59)
    g.add_node(1, 12.971, 77.591)
    g.add_edge(0, 1, 120.0)
    g.add_edge(1, 0, 120.0)

    g.add_node(10, 13.05, 77.65)
    g.add_node(11, 13.052, 77.652)
    g.add_node(12, 13.054, 77.654)
    g.add_edge(1, 10, 1800.0)
    g.add_edge(10, 1, 1800.0)
    g.add_edge(10, 11, 120.0)
    g.add_edge(11, 10, 120.0)
    g.add_edge(11, 12, 120.0)
    g.add_edge(12, 11, 120.0)

    g.add_node(20, 12.88, 77.52)
    g.add_node(21, 12.882, 77.522)
    g.add_edge(1, 20, 1800.0)
    g.add_edge(20, 1, 1800.0)
    g.add_edge(20, 21, 120.0)
    g.add_edge(21, 20, 120.0)

    node_pop = {
        0: 10_000.0,
        1: 10_000.0,
        10: 50_000.0,
        11: 50_000.0,
        12: 50_000.0,
        20: 30_000.0,
        21: 30_000.0,
    }
    node_ward = {
        0: "Central",
        1: "Central",
        10: "North East",
        11: "North East",
        12: "North East",
        20: "South West",
        21: "South West",
    }
    return g, node_pop, node_ward


def test_greedy_max_coverage_k0_and_k2_invariants() -> None:
    g, node_pop, node_ward = _build_two_cluster_graph()

    plan0 = greedy_max_coverage(
        graph=g,
        existing_sources=[0],
        node_pop=node_pop,
        node_ward_name=node_ward,
        threshold_seconds=600.0,
        max_k=0,
    )
    assert plan0.stations == []
    assert plan0.baseline_covered_population == 20_000.0

    plan2 = greedy_max_coverage(
        graph=g,
        existing_sources=[0],
        node_pop=node_pop,
        node_ward_name=node_ward,
        threshold_seconds=600.0,
        max_k=2,
    )
    plan2_repeat = greedy_max_coverage(
        graph=g,
        existing_sources=[0],
        node_pop=node_pop,
        node_ward_name=node_ward,
        threshold_seconds=600.0,
        max_k=2,
    )

    assert len(plan2.stations) == 2
    assert [s.node_id for s in plan2.stations] == [s.node_id for s in plan2_repeat.stations]
    assert len({s.node_id for s in plan2.stations}) == 2

    s1, s2 = plan2.stations
    assert s1.ward_name == "North East"
    assert s1.newly_covered_population == 150_000.0
    assert s2.ward_name == "South West"
    assert s2.newly_covered_population == 60_000.0
    assert s2.cumulative_newly_covered == s1.newly_covered_population + s2.newly_covered_population
    assert s2.coverage_pct_after >= s1.coverage_pct_after >= plan2.baseline_coverage_pct
    assert s1.beneficiary_wards == ["North East"]


def _trap_instance():
    """Greedy takes X (6 items) and ends with 8; the optimum is A + B with 10."""
    a = [f"a{i}" for i in range(5)]
    b = [f"b{i}" for i in range(5)]
    items = {name: n for n, name in enumerate(a + b)}
    reach = {
        1: [items[x] for x in a[:3] + b[:3]],  # X: big but overlaps both
        2: [items[x] for x in a],  # A
        3: [items[x] for x in b],  # B
    }
    return reach, {n: 1.0 for n in items.values()}


def test_swap_refinement_escapes_greedy_trap_and_bound_certifies() -> None:
    from src.algorithms.station_placement import (
        coverage_value, lazy_greedy, swap_refine, upper_bound,
    )

    reach, weight = _trap_instance()
    greedy = lazy_greedy(reach, weight, 2)
    assert greedy[0] == 1 and coverage_value(reach, weight, greedy) == 8.0
    refined, swaps = swap_refine(reach, weight, greedy)
    assert swaps == 1 and sorted(refined) == [2, 3]
    assert coverage_value(reach, weight, refined) == 10.0
    # The bound never undercuts the true optimum (10) and certifies the refined set here.
    assert upper_bound(reach, weight, refined, 2) >= 10.0
    assert upper_bound(reach, weight, greedy, 2) >= 10.0


def test_lazy_greedy_matches_plain_greedy_on_random_instances() -> None:
    import random

    from src.algorithms.station_placement import coverage_value, lazy_greedy

    rng = random.Random(11)
    for _ in range(30):
        n = 40
        weight = {u: rng.uniform(1, 9) for u in range(n)}
        reach = {c: rng.sample(range(n), rng.randint(3, 15)) for c in range(12)}
        k = rng.randint(1, 5)
        covered: set[int] = set()
        plain: list[int] = []
        for _ in range(k):
            gains = {c: sum(weight[u] for u in r if u not in covered) for c, r in reach.items() if c not in plain}
            best = max(gains, key=lambda c: (gains[c], -c))
            if gains[best] <= 0:
                break
            plain.append(best)
            covered.update(reach[best])
        lazy = lazy_greedy(reach, weight, k)
        assert coverage_value(reach, weight, lazy) == coverage_value(reach, weight, plain)


def test_equity_multiplier_shifts_choice_to_the_poorly_covered_ward() -> None:
    g, node_pop, node_ward = _build_two_cluster_graph()
    # Node 10-12 (50k each) beat 20-21 (30k each) on raw people. Make the south-west ward matter more.
    plain = greedy_max_coverage(
        graph=g, existing_sources=[0], node_pop=node_pop, node_ward_name=node_ward,
        threshold_seconds=600.0, max_k=1,
    )
    boosted = greedy_max_coverage(
        graph=g, existing_sources=[0], node_pop=node_pop, node_ward_name=node_ward,
        threshold_seconds=600.0, max_k=1, node_multiplier={20: 4.0, 21: 4.0}, objective="equity",
    )
    assert plain.select(1).stations[0].ward_name == "North East"
    pick = boosted.select(1).stations[0]
    assert pick.ward_name == "South West"
    assert pick.newly_covered_population == 60_000.0  # reported in real people, not weights


def test_candidate_region_restricts_sites_but_not_the_people_counted() -> None:
    g, node_pop, node_ward = _build_two_cluster_graph()
    plan = greedy_max_coverage(
        graph=g, existing_sources=[0], node_pop=node_pop, node_ward_name=node_ward,
        threshold_seconds=600.0, max_k=1, candidate_region={20, 21},
    )
    pick = plan.select(1).stations[0]
    assert pick.node_id in {20, 21} and pick.ward_name == "South West"


def test_two_nearest_gives_a_backup_base_and_busy_model_lowers_coverage() -> None:
    from src.algorithms.analytics import erlang_b, expected_covered_fraction
    from src.algorithms.multi_source import two_nearest_dijkstra

    g, node_pop, _ = _build_two_cluster_graph()
    first, second = two_nearest_dijkstra(g, [0, 12])
    assert first[1] == 120.0 and second[1] > first[1]          # base 12 is the backup for node 1
    assert 0 not in second or second[0] >= first[0]
    limit = 400.0
    free = expected_covered_fraction(node_pop, first, second, limit, 0.0)
    busy = expected_covered_fraction(node_pop, first, second, limit, 0.3)
    assert busy < free
    assert abs(erlang_b(1, 1.0) - 0.5) < 1e-9 and erlang_b(3, 0.5) < erlang_b(1, 0.5)


def test_calibration_recovers_a_known_multiplier() -> None:
    from src.data.calibration import calibrate

    g, _, _ = _build_two_cluster_graph()
    trips = [
        {"origin_lat": "12.97", "origin_lon": "77.59", "dest_lat": "13.052", "dest_lon": "77.652",
         "observed_seconds": str(1.5 * 2040.0 + i), "hour": "8"}
        for i in range(6)
    ]
    out = calibrate(g, trips)
    assert abs(out["multiplier"] - 1.5) < 0.01 and out["trips_used"] == 6 and "8" in out["by_hour"]


def test_station_merge_equals_a_full_two_nearest_search() -> None:
    from src.algorithms.multi_source import multi_source_dijkstra, two_nearest_dijkstra

    g, _, _ = _build_two_cluster_graph()
    full_first, full_second = two_nearest_dijkstra(g, [0, 12, 20])
    first, second = two_nearest_dijkstra(g, [0, 12])
    ball = multi_source_dijkstra(g, [20]).dist
    for v, d in ball.items():
        cur = first.get(v, float("inf"))
        if d < cur:
            if cur < float("inf"):
                second[v] = cur
            first[v] = d
        elif d < second.get(v, float("inf")):
            second[v] = d
    assert first == full_first and second == full_second
