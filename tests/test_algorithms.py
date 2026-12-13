"""Unit and property/reference tests for MinHeap, Dijkstra, A*, and multi-source Dijkstra."""

from __future__ import annotations

import math
import random

import networkx as nx
import pytest

from src.algorithms import (
    MinHeap,
    RoadGraph,
    astar,
    dijkstra,
    multi_source_dijkstra,
    reconstruct_path,
)


def _build_grid_graph(rows: int = 5, cols: int = 5) -> RoadGraph:
    """Create a directed grid graph with realistic lat/lon coordinates and travel times."""
    g = RoadGraph()
    base_lat, base_lon = 12.9716, 77.5946
    step = 0.005
    for r in range(rows):
        for c in range(cols):
            nid = r * cols + c
            g.add_node(nid, base_lat + r * step, base_lon + c * step)

    for r in range(rows):
        for c in range(cols):
            u = r * cols + c
            if c + 1 < cols:
                v = r * cols + (c + 1)
                g.add_edge(u, v, 60.0)
                g.add_edge(v, u, 60.0)
            if r + 1 < rows:
                v = (r + 1) * cols + c
                g.add_edge(u, v, 75.0)
                g.add_edge(v, u, 75.0)
    g.update_max_speed()
    return g


def test_min_heap_ordering_and_decrease_key() -> None:
    heap: MinHeap[str] = MinHeap()
    items = [(5.0, "e"), (1.0, "a"), (3.0, "c"), (1.0, "a2"), (4.0, "d"), (2.0, "b")]
    for p, val in items:
        heap.push(p, val)

    # Repeated decrease_key updates position map and min ordering
    heap.decrease_key("e", 0.5)
    heap.decrease_key("d", 0.2)
    assert heap.peek() == (0.2, "d")

    popped = [heap.pop_min() for _ in range(len(items))]
    assert [p for p, _ in popped] == [0.2, 0.5, 1.0, 1.0, 2.0, 3.0]
    assert heap.is_empty()
    assert len(heap._pos) == 0


def test_min_heap_random_fuzz_and_invariants() -> None:
    rng = random.Random(42)
    heap: MinHeap[int] = MinHeap()
    vals = [rng.uniform(0, 1000) for _ in range(200)]
    for i, v in enumerate(vals):
        heap.push(v, i)
        # Verify position map invariant
        for item, pos in heap._pos.items():
            assert heap._data[pos][2] == item
    extracted = [heap.pop_min()[0] for _ in range(len(vals))]
    assert extracted == sorted(vals)


def test_min_heap_empty_raises() -> None:
    heap: MinHeap[int] = MinHeap()
    with pytest.raises(IndexError):
        heap.pop_min()
    with pytest.raises(IndexError):
        heap.peek()


def test_dijkstra_edge_cases_oneway_parallel_zero_cost() -> None:
    g = RoadGraph()
    g.add_node(1, 12.970, 77.590)
    g.add_node(2, 12.971, 77.591)
    g.add_node(3, 12.972, 77.592)
    # Parallel edges 1 -> 2 (cheaper 10s vs 50s) and zero-cost 2 -> 3 (one-way)
    g.add_edge(1, 2, 50.0, 500.0)
    g.add_edge(1, 2, 10.0, 120.0)
    g.add_edge(2, 3, 0.0, 30.0)
    g.update_max_speed()

    res = dijkstra(g, 1, 3)
    assert res.found
    assert res.cost_seconds == pytest.approx(10.0)
    assert res.distance_m == pytest.approx(150.0)
    assert res.path == [1, 2, 3]

    # One-way: reverse direction 3 -> 1 must be unreachable
    rev = dijkstra(g, 3, 1)
    assert not rev.found
    # Unless reverse=True (measuring target -> source along reversed edges)
    rev_mode = dijkstra(g, 3, 1, reverse=True)
    assert rev_mode.found
    assert rev_mode.cost_seconds == pytest.approx(10.0)


def test_dijkstra_and_astar_agree_and_zero_heuristic() -> None:
    g = _build_grid_graph(6, 6)
    res_d = dijkstra(g, 0, 35)
    res_a = astar(g, 0, 35)
    res_a_zero = astar(g, 0, 35, max_speed_mps=0.0)

    assert res_d.found and res_a.found and res_a_zero.found
    assert res_d.cost_seconds == pytest.approx(res_a.cost_seconds)
    assert res_d.cost_seconds == pytest.approx(res_a_zero.cost_seconds)
    assert res_d.cost_seconds == pytest.approx(675.0)
    assert res_a.nodes_explored <= res_d.nodes_explored


def test_dijkstra_unreachable() -> None:
    g = RoadGraph()
    g.add_node(1, 12.97, 77.59)
    g.add_node(2, 12.98, 77.60)
    res_d = dijkstra(g, 1, 2)
    res_a = astar(g, 1, 2)
    assert not res_d.found and math.isinf(res_d.cost_seconds)
    assert not res_a.found and math.isinf(res_a.cost_seconds)


def test_property_equivalence_with_networkx() -> None:
    rng = random.Random(123)
    g = RoadGraph()
    nx_g = nx.DiGraph()
    n = 30
    for i in range(n):
        lat = 12.95 + rng.uniform(0, 0.05)
        lon = 77.55 + rng.uniform(0, 0.05)
        g.add_node(i, lat, lon)
        nx_g.add_node(i)

    for _ in range(110):
        u, v = rng.randrange(n), rng.randrange(n)
        if u == v:
            continue
        t = rng.uniform(10.0, 200.0)
        g.add_edge(u, v, t)
        if not nx_g.has_edge(u, v) or t < nx_g[u][v]["weight"]:
            nx_g.add_edge(u, v, weight=t)
    g.update_max_speed()

    for _ in range(25):
        s, t = rng.randrange(n), rng.randrange(n)
        res_d = dijkstra(g, s, t)
        res_a = astar(g, s, t)
        try:
            ref = float(nx.shortest_path_length(nx_g, s, t, weight="weight"))
            assert res_d.found and res_a.found
            assert res_d.cost_seconds == pytest.approx(ref)
            assert res_a.cost_seconds == pytest.approx(ref)
        except nx.NetworkXNoPath:
            assert not res_d.found and not res_a.found

    # Multi-source must equal elementwise min of single-source Dijkstra
    sources = [0, 7, 15]
    ms = multi_source_dijkstra(g, sources)
    for target in range(n):
        best_single = min(dijkstra(g, s, target).cost_seconds for s in sources)
        got = ms.dist.get(target, math.inf)
        if math.isinf(best_single):
            assert math.isinf(got)
        else:
            assert got == pytest.approx(best_single)


def test_multi_source_dijkstra_reconstruct() -> None:
    g = _build_grid_graph(5, 5)
    ms = multi_source_dijkstra(g, [0, 24], track_parent=True)
    assert ms.dist[0] == 0.0
    assert ms.dist[24] == 0.0
    assert ms.nearest_source[1] == 0
    assert ms.nearest_source[23] == 24
    path = reconstruct_path(ms, 7)
    assert path[0] in (0, 24)
    assert path[-1] == 7


def test_alt_landmarks_keep_astar_exact_and_reduce_work() -> None:
    from src.algorithms.landmarks import build_landmarks

    rng = random.Random(5)
    g = RoadGraph()
    n = 120
    for i in range(n):
        g.add_node(i, 12.95 + rng.uniform(0, 0.08), 77.55 + rng.uniform(0, 0.08))
    for i in range(n):  # ring keeps it strongly connected, chords add shortcuts and one-ways
        g.add_edge(i, (i + 1) % n, rng.uniform(20, 90))
        g.add_edge((i + 1) % n, i, rng.uniform(20, 90))
    for _ in range(200):
        u, v = rng.randrange(n), rng.randrange(n)
        if u != v:
            g.add_edge(u, v, rng.uniform(10, 300))
    g.update_max_speed()

    plain = [astar(g, s, t, use_landmarks=False) for s, t in [(0, 60), (5, 99), (30, 3)]]
    g.landmarks = build_landmarks(g, k=4)
    for (s, t), ref in zip([(0, 60), (5, 99), (30, 3)], plain):
        alt = astar(g, s, t)
        assert alt.cost_seconds == pytest.approx(dijkstra(g, s, t).cost_seconds)
        assert alt.nodes_explored <= ref.nodes_explored
    for _ in range(40):
        s, t = rng.randrange(n), rng.randrange(n)
        assert astar(g, s, t).cost_seconds == pytest.approx(dijkstra(g, s, t).cost_seconds)
