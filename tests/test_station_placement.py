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
