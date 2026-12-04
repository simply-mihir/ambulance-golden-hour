"""Point-to-point shortest-path algorithms (Dijkstra and A*) using custom MinHeap."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .graph import RoadGraph, haversine_meters
from .min_heap import MinHeap


@dataclass
class PathResult:
    """Result of a point-to-point shortest path query."""

    found: bool
    cost_seconds: float
    path: list[int]
    nodes_explored: int


def _rebuild_path(parent: dict[int, int | None], target: int) -> list[int]:
    path: list[int] = []
    cur: int | None = target
    while cur is not None:
        path.append(cur)
        cur = parent.get(cur)
    path.reverse()
    return path


def dijkstra(
    graph: RoadGraph,
    source: int,
    target: int,
    reverse: bool = False,
) -> PathResult:
    """Find shortest travel-time path from source to target using Dijkstra's algorithm."""
    if source not in graph.nodes or target not in graph.nodes:
        return PathResult(found=False, cost_seconds=math.inf, path=[], nodes_explored=0)
    if source == target:
        return PathResult(found=True, cost_seconds=0.0, path=[source], nodes_explored=1)

    dist: dict[int, float] = {source: 0.0}
    parent: dict[int, int | None] = {source: None}
    pq: MinHeap[int] = MinHeap()
    pq.push(0.0, source)
    explored = 0

    while pq:
        d, u = pq.pop()
        if d > dist.get(u, math.inf):
            continue
        explored += 1
        if u == target:
            return PathResult(
                found=True,
                cost_seconds=d,
                path=_rebuild_path(parent, target),
                nodes_explored=explored,
            )

        for v, weight in graph.neighbors(u, reverse=reverse):
            nd = d + weight
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                parent[v] = u
                pq.push(nd, v)

    return PathResult(found=False, cost_seconds=math.inf, path=[], nodes_explored=explored)


def astar(
    graph: RoadGraph,
    source: int,
    target: int,
    max_speed_mps: float | None = None,
    reverse: bool = False,
) -> PathResult:
    """Find shortest travel-time path from source to target using A* with Haversine heuristic."""
    if source not in graph.nodes or target not in graph.nodes:
        return PathResult(found=False, cost_seconds=math.inf, path=[], nodes_explored=0)
    if source == target:
        return PathResult(found=True, cost_seconds=0.0, path=[source], nodes_explored=1)

    speed = max_speed_mps if max_speed_mps is not None else graph.max_speed_mps
    t_lat, t_lon = graph.nodes[target]

    def heuristic(node_id: int) -> float:
        n_lat, n_lon = graph.nodes[node_id]
        return haversine_meters(n_lat, n_lon, t_lat, t_lon) / speed

    g_score: dict[int, float] = {source: 0.0}
    parent: dict[int, int | None] = {source: None}
    pq: MinHeap[int] = MinHeap()
    pq.push(heuristic(source), source)
    explored = 0

    while pq:
        f, u = pq.pop()
        g_u = g_score.get(u, math.inf)
        # Skip stale heap entries
        if f > g_u + heuristic(u) + 1e-9:
            continue
        explored += 1
        if u == target:
            return PathResult(
                found=True,
                cost_seconds=g_u,
                path=_rebuild_path(parent, target),
                nodes_explored=explored,
            )

        for v, weight in graph.neighbors(u, reverse=reverse):
            tentative_g = g_u + weight
            if tentative_g < g_score.get(v, math.inf):
                g_score[v] = tentative_g
                parent[v] = u
                pq.push(tentative_g + heuristic(v), v)

    return PathResult(found=False, cost_seconds=math.inf, path=[], nodes_explored=explored)
