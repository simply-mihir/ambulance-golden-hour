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
    track_parent: bool = False,
) -> MultiSourceResult:
    """Run Dijkstra simultaneously from all source nodes.

    Args:
        graph: Directed RoadGraph.
        sources: List of hospital / ambulance station node IDs.
        max_time_seconds: Optional cutoff; nodes beyond this travel time are not expanded.
        reverse: If True, traverse incoming edges (location -> hospital travel time).
    """
    dist: dict[int, float] = {}
    nearest_source: dict[int, int] = {}
    parent: dict[int, int | None] = {}
    pq: MinHeap[int] = MinHeap()

    for s in sources:
        if s in graph.nodes and s not in dist:
            dist[s] = 0.0
            nearest_source[s] = s
            if track_parent:
                parent[s] = None
            pq.push(0.0, s)

    while pq:
        d, u = pq.pop_min()
        if max_time_seconds is not None and d > max_time_seconds:
            continue

        src_u = nearest_source[u]
        for v, weight, _ in graph.neighbors(u, reverse=reverse):
            nd = d + weight
            if max_time_seconds is not None and nd > max_time_seconds:
                continue
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                nearest_source[v] = src_u
                if track_parent:
                    parent[v] = u
                pq.push(nd, v)

    return MultiSourceResult(dist=dist, nearest_source=nearest_source, parent=parent)


def two_nearest_dijkstra(
    graph: RoadGraph,
    sources: list[int],
    reverse: bool = False,
    max_time_seconds: float | None = None,
) -> tuple[dict[int, float], dict[int, float]]:
    """Travel time from each node to its nearest and to its second-nearest *distinct* source.

    Each node is settled at most twice, once per source, so this costs about twice a single
    multi-source search. The second-nearest time is what a call gets when the nearest base's
    ambulances are all busy.
    """
    labels: dict[int, list[tuple[float, int]]] = {}
    pq: MinHeap[tuple[int, int]] = MinHeap()
    for src in dict.fromkeys(sources):
        if src in graph.nodes:
            pq.push(0.0, (src, src))

    while pq:
        d, (u, src) = pq.pop_min()
        lab = labels.setdefault(u, [])
        if len(lab) >= 2 or any(x[1] == src for x in lab):
            continue
        lab.append((d, src))
        for v, weight, _ in graph.neighbors(u, reverse=reverse):
            nd = d + weight
            if max_time_seconds is not None and nd > max_time_seconds:
                continue
            vl = labels.get(v)
            if vl and (len(vl) >= 2 or any(x[1] == src for x in vl)):
                continue
            pq.push(nd, (v, src))

    first = {n: lab[0][0] for n, lab in labels.items() if lab}
    second = {n: lab[1][0] for n, lab in labels.items() if len(lab) > 1}
    return first, second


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
