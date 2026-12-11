"""Offline benchmark suite comparing custom Dijkstra, custom A*, and NetworkX reference."""

from __future__ import annotations

import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

import networkx as nx

from src.algorithms.graph import RoadGraph
from src.algorithms.min_heap import MinHeap
from src.algorithms.multi_source import multi_source_dijkstra
from src.algorithms.shortest_path import astar, dijkstra
from src.data.city_loader import CACHE_DIR, load_bengaluru_dataset

BENCHMARK_FILE = CACHE_DIR / "benchmark_latest.json"


def _to_nx_digraph(graph: RoadGraph) -> nx.DiGraph:
    g = nx.DiGraph()
    for nid in graph.nodes:
        g.add_node(nid)
    for u, edges in graph.adj.items():
        for v, t, _ in edges:
            if not g.has_edge(u, v) or t < g[u][v]["weight"]:
                g.add_edge(u, v, weight=t)
    return g


def _check_heap(rng: random.Random) -> bool:
    heap: MinHeap[int] = MinHeap()
    best: dict[int, float] = {}
    for _ in range(500):
        item, pri = rng.randrange(200), rng.random()
        heap.push(pri, item)
        best[item] = min(pri, best.get(item, pri))
    return [heap.pop_min()[0] for _ in range(len(heap))] == sorted(best.values())


def _check_multi_source(graph: RoadGraph, rng: random.Random) -> bool:
    nids = list(graph.nodes)
    sources = rng.sample(nids, min(3, len(nids)))
    multi = multi_source_dijkstra(graph, sources)
    for target in rng.sample(nids, min(5, len(nids))):
        best = min(dijkstra(graph, s, target).cost_seconds for s in sources)
        got = multi.dist.get(target, float("inf"))
        if got != best and abs(got - best) > 1e-6:
            return False
    return True


def _check_fixture() -> tuple[bool, bool]:
    """(disconnected target is unreachable, one-way + parallel edges behave)."""
    g = RoadGraph()
    for i in (1, 2, 3):
        g.add_node(i, 12.97 + i * 0.001, 77.59)
    g.add_edge(1, 2, 50.0)
    g.add_edge(1, 2, 10.0)
    g.update_max_speed()
    disconnected = not dijkstra(g, 1, 3).found and not astar(g, 1, 3).found
    one_way = dijkstra(g, 1, 2).cost_seconds == 10.0 and not dijkstra(g, 2, 1).found
    return disconnected, one_way


def run_benchmark(
    graph: RoadGraph,
    num_queries: int = 30,
    seed: int = 42,
) -> dict[str, Any]:
    """Benchmark Dijkstra vs A* vs NetworkX on random origin-destination pairs."""
    rng = random.Random(seed)
    nids = list(graph.nodes.keys())
    nx_g = _to_nx_digraph(graph)

    dijk_times_ms: list[float] = []
    astar_times_ms: list[float] = []
    dijk_explored: list[int] = []
    astar_explored: list[int] = []
    dijk_relaxed: list[int] = []
    astar_relaxed: list[int] = []
    speedups: list[float] = []
    reference_mismatches = 0
    astar_mismatches = 0

    for _ in range(num_queries):
        src = rng.choice(nids)
        dst = rng.choice(nids)

        res_d = dijkstra(graph, src, dst)
        res_a = astar(graph, src, dst)

        try:
            ref_cost = float(nx.shortest_path_length(nx_g, src, dst, weight="weight"))
            ref_found = True
        except nx.NetworkXNoPath:
            ref_cost = float("inf")
            ref_found = False

        if res_d.found != ref_found or (ref_found and abs(res_d.cost_seconds - ref_cost) > 1e-4):
            reference_mismatches += 1
        if res_d.found != res_a.found or (res_d.found and abs(res_d.cost_seconds - res_a.cost_seconds) > 1e-4):
            astar_mismatches += 1

        dijk_times_ms.append(res_d.runtime_ms)
        astar_times_ms.append(res_a.runtime_ms)
        dijk_explored.append(res_d.nodes_explored)
        astar_explored.append(res_a.nodes_explored)
        dijk_relaxed.append(res_d.edges_relaxed)
        astar_relaxed.append(res_a.edges_relaxed)
        if res_a.runtime_ms > 0:
            speedups.append(res_d.runtime_ms / res_a.runtime_ms)

    disconnected_ok, one_way_ok = _check_fixture()
    ordered = sorted(speedups) or [1.0]
    summary: dict[str, Any] = {
        "seed": seed,
        "num_queries": num_queries,
        "graph_nodes": len(graph.nodes),
        "graph_edges": sum(len(e) for e in graph.adj.values()),
        "validation_mismatches": reference_mismatches + astar_mismatches,
        "dijkstra_median_ms": round(statistics.median(dijk_times_ms), 3),
        "astar_median_ms": round(statistics.median(astar_times_ms), 3),
        "dijkstra_mean_nodes": round(statistics.mean(dijk_explored), 1),
        "astar_mean_nodes": round(statistics.mean(astar_explored), 1),
        "dijkstra_mean_edges": round(statistics.mean(dijk_relaxed), 1),
        "astar_mean_edges": round(statistics.mean(astar_relaxed), 1),
        "astar_median_speedup": round(statistics.median(ordered), 2),
        "speedup_distribution": {
            f"p{q}": round(ordered[min(len(ordered) - 1, int(q / 100 * len(ordered)))], 2)
            for q in (10, 25, 50, 75, 90)
        },
        "checks": [
            {"name": "Binary min-heap randomized decrease-key", "passed": _check_heap(rng)},
            {"name": "Dijkstra path cost == NetworkX reference", "passed": reference_mismatches == 0},
            {"name": "A* path cost == Dijkstra", "passed": astar_mismatches == 0},
            {"name": "Multi-source == min(single-source), sampled", "passed": _check_multi_source(graph, rng)},
            {"name": "Disconnected graph behaviour", "passed": disconnected_ok},
            {"name": "One-way streets and parallel edges", "passed": one_way_ok},
        ],
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    return summary


if __name__ == "__main__":
    ds = load_bengaluru_dataset()
    result = run_benchmark(ds.graph, num_queries=40, seed=42)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    BENCHMARK_FILE.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
