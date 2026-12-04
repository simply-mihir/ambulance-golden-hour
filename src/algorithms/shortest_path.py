"""Point-to-point shortest-path algorithms (Dijkstra and A*) using custom indexed MinHeap."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from .graph import RoadGraph, haversine_meters
from .min_heap import MinHeap


@dataclass
class PathResult:
    """Result of a point-to-point shortest path query with full instrumentation."""

    found: bool
    cost_seconds: float
    distance_m: float
    path: list[int]
    nodes_explored: int
    edges_relaxed: int
    runtime_ms: float


def _rebuild_path_and_distance(
    parent: dict[int, int | None],
    edge_len: dict[int, float],
    target: int,
) -> tuple[list[int], float]:
    path: list[int] = []
    total_len = 0.0
    cur: int | None = target
    while cur is not None:
        path.append(cur)
        total_len += edge_len.get(cur, 0.0)
        cur = parent.get(cur)
    path.reverse()
    return path, total_len


def dijkstra(
    graph: RoadGraph,
    source: int,
    target: int,
    reverse: bool = False,
) -> PathResult:
    """Find shortest travel-time path from source to target using Dijkstra's algorithm."""
    t0 = time.perf_counter()
    if source not in graph.nodes or target not in graph.nodes:
        return PathResult(
            found=False,
            cost_seconds=math.inf,
            distance_m=0.0,
            path=[],
            nodes_explored=0,
            edges_relaxed=0,
            runtime_ms=0.0,
        )
    if source == target:
        return PathResult(
            found=True,
            cost_seconds=0.0,
            distance_m=0.0,
            path=[source],
            nodes_explored=1,
            edges_relaxed=0,
            runtime_ms=(time.perf_counter() - t0) * 1000.0,
        )

    dist: dict[int, float] = {source: 0.0}
    parent: dict[int, int | None] = {source: None}
    edge_len: dict[int, float] = {source: 0.0}
    pq: MinHeap[int] = MinHeap()
    pq.push(0.0, source)
    explored = 0
    relaxed = 0

    while pq:
        d, u = pq.pop_min()
        explored += 1
        if u == target:
            path, total_len = _rebuild_path_and_distance(parent, edge_len, target)
            return PathResult(
                found=True,
                cost_seconds=d,
                distance_m=total_len,
                path=path,
                nodes_explored=explored,
                edges_relaxed=relaxed,
                runtime_ms=(time.perf_counter() - t0) * 1000.0,
            )

        for v, weight, length_m in graph.neighbors(u, reverse=reverse):
            relaxed += 1
            nd = d + weight
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                parent[v] = u
                edge_len[v] = length_m
                pq.push(nd, v)

    return PathResult(
        found=False,
        cost_seconds=math.inf,
        distance_m=0.0,
        path=[],
        nodes_explored=explored,
        edges_relaxed=relaxed,
        runtime_ms=(time.perf_counter() - t0) * 1000.0,
    )


def astar(
    graph: RoadGraph,
    source: int,
    target: int,
    max_speed_mps: float | None = None,
    reverse: bool = False,
) -> PathResult:
    """Find shortest travel-time path from source to target using A* with admissible Haversine heuristic."""
    t0 = time.perf_counter()
    if source not in graph.nodes or target not in graph.nodes:
        return PathResult(
            found=False,
            cost_seconds=math.inf,
            distance_m=0.0,
            path=[],
            nodes_explored=0,
            edges_relaxed=0,
            runtime_ms=0.0,
        )
    if source == target:
        return PathResult(
            found=True,
            cost_seconds=0.0,
            distance_m=0.0,
            path=[source],
            nodes_explored=1,
            edges_relaxed=0,
            runtime_ms=(time.perf_counter() - t0) * 1000.0,
        )

    speed = max_speed_mps if max_speed_mps is not None else graph.max_speed_mps
    t_lat, t_lon = graph.nodes[target]

    def heuristic(node_id: int) -> float:
        if speed <= 0:
            return 0.0
        n_lat, n_lon = graph.nodes[node_id]
        return haversine_meters(n_lat, n_lon, t_lat, t_lon) / speed

    g_score: dict[int, float] = {source: 0.0}
    parent: dict[int, int | None] = {source: None}
    edge_len: dict[int, float] = {source: 0.0}
    closed: set[int] = set()
    pq: MinHeap[int] = MinHeap()
    pq.push(heuristic(source), source)
    explored = 0
    relaxed = 0

    while pq:
        _, u = pq.pop_min()
        if u in closed:
            continue
        closed.add(u)
        g_u = g_score[u]
        explored += 1
        if u == target:
            path, total_len = _rebuild_path_and_distance(parent, edge_len, target)
            return PathResult(
                found=True,
                cost_seconds=g_u,
                distance_m=total_len,
                path=path,
                nodes_explored=explored,
                edges_relaxed=relaxed,
                runtime_ms=(time.perf_counter() - t0) * 1000.0,
            )

        for v, weight, length_m in graph.neighbors(u, reverse=reverse):
            if v in closed:
                continue
            relaxed += 1
            tentative_g = g_u + weight
            if tentative_g < g_score.get(v, math.inf):
                g_score[v] = tentative_g
                parent[v] = u
                edge_len[v] = length_m
                pq.push(tentative_g + heuristic(v), v)

    return PathResult(
        found=False,
        cost_seconds=math.inf,
        distance_m=0.0,
        path=[],
        nodes_explored=explored,
        edges_relaxed=relaxed,
        runtime_ms=(time.perf_counter() - t0) * 1000.0,
    )
