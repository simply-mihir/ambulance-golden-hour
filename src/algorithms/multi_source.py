"""Multi-source Dijkstra for city-wide ambulance coverage mapping."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .graph import RoadGraph
from .min_heap import MinHeap


@dataclass
class MultiSourceResult:
    """Coverage map produced by expanding from all sources simultaneously."""

    dist: dict[int, float]
    nearest_source: dict[int, int]
    parent: dict[int, int | None]


def multi_source_dijkstra(
    graph: RoadGraph,
    sources: list[int],
    max_time_seconds: float | None = None,
    reverse: bool = False,
) -> MultiSourceResult:
    """Run Dijkstra simultaneously from all source nodes.

    Args:
        graph: Directed RoadGraph.
        sources: List of hospital / ambulance station node IDs.
        max_time_seconds: Optional cutoff; nodes beyond this travel time are not expanded.
        reverse: If True, traverse incoming edges (useful when measuring time *to* hospitals).
    """
    dist: dict[int, float] = {}
    nearest_source: dict[int, int] = {}
    parent: dict[int, int | None] = {}
    pq: MinHeap[int] = MinHeap()

    for s in sources:
        if s in graph.nodes and s not in dist:
            dist[s] = 0.0
            nearest_source[s] = s
            parent[s] = None
            pq.push(0.0, s)

    while pq:
        d, u = pq.pop()
        if d > dist.get(u, math.inf):
            continue
        if max_time_seconds is not None and d > max_time_seconds:
            continue

        src_u = nearest_source[u]
        for v, weight in graph.neighbors(u, reverse=reverse):
            nd = d + weight
            if max_time_seconds is not None and nd > max_time_seconds:
                continue
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                nearest_source[v] = src_u
                parent[v] = u
                pq.push(nd, v)

    return MultiSourceResult(dist=dist, nearest_source=nearest_source, parent=parent)


def reconstruct_path(result: MultiSourceResult, target: int) -> list[int]:
    """Reconstruct shortest path from the nearest source to target."""
    if target not in result.dist:
        return []
    path: list[int] = []
    cur: int | None = target
    while cur is not None:
        path.append(cur)
        cur = result.parent.get(cur)
    path.reverse()
    return path
