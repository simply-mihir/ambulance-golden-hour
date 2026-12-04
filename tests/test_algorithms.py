"""Unit tests for custom MinHeap, Dijkstra, A*, and multi-source Dijkstra."""

from __future__ import annotations

import math
import random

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
    step = 0.005  # ~550m per step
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


def test_min_heap_ordering() -> None:
    heap: MinHeap[str] = MinHeap()
    items = [(5.0, "e"), (1.0, "a"), (3.0, "c"), (1.0, "a2"), (4.0, "d"), (2.0, "b")]
    for p, val in items:
        heap.push(p, val)

    assert len(heap) == 6
    popped = [heap.pop() for _ in range(len(items))]
    assert [p for p, _ in popped] == [1.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    assert not heap


def test_min_heap_random_fuzz() -> None:
    rng = random.Random(42)
    heap: MinHeap[int] = MinHeap()
    vals = [rng.uniform(0, 1000) for _ in range(200)]
    for i, v in enumerate(vals):
        heap.push(v, i)
    extracted = [heap.pop()[0] for _ in range(len(vals))]
    assert extracted == sorted(vals)


def test_min_heap_empty_raises() -> None:
    heap: MinHeap[int] = MinHeap()
    with pytest.raises(IndexError):
        heap.pop()
    with pytest.raises(IndexError):
        heap.peek()


def test_dijkstra_and_astar_agree() -> None:
    g = _build_grid_graph(6, 6)
    res_d = dijkstra(g, 0, 35)
    res_a = astar(g, 0, 35)

    assert res_d.found and res_a.found
    assert res_d.cost_seconds == pytest.approx(res_a.cost_seconds)
    # 5 horizontal steps * 60 + 5 vertical steps * 75 = 300 + 375 = 675s
    assert res_d.cost_seconds == pytest.approx(675.0)
    assert res_d.path[0] == 0 and res_d.path[-1] == 35
    assert res_a.path[0] == 0 and res_a.path[-1] == 35
    # A* should explore no more nodes than Dijkstra
    assert res_a.nodes_explored <= res_d.nodes_explored


def test_dijkstra_unreachable() -> None:
    g = RoadGraph()
    g.add_node(1, 12.97, 77.59)
    g.add_node(2, 12.98, 77.60)
    res_d = dijkstra(g, 1, 2)
    res_a = astar(g, 1, 2)
    assert not res_d.found and math.isinf(res_d.cost_seconds)
    assert not res_a.found and math.isinf(res_a.cost_seconds)


def test_multi_source_dijkstra() -> None:
    g = _build_grid_graph(5, 5)
    # Two sources at opposite corners: 0 and 24
    ms = multi_source_dijkstra(g, [0, 24])
    assert ms.dist[0] == 0.0
    assert ms.dist[24] == 0.0
    assert ms.nearest_source[1] == 0
    assert ms.nearest_source[23] == 24
    # Path from nearest source to node 7
    path = reconstruct_path(ms, 7)
    assert path[0] in (0, 24)
    assert path[-1] == 7
