"""ALT landmarks (A*, Landmarks, Triangle inequality) for tighter admissible A* heuristics.

For landmark L and nodes v, t the triangle inequality gives
    d(v, t) >= d(L, t) - d(L, v)   and   d(v, t) >= d(v, L) - d(t, L)
so the larger of these bounds never overestimates travel time, and is consistent.
"""

from __future__ import annotations

import math
import random
from array import array
from dataclasses import dataclass
from typing import Callable

from .graph import RoadGraph
from .multi_source import multi_source_dijkstra

INF = math.inf


@dataclass
class Landmarks:
    index: dict[int, int]
    from_lm: list[array]  # d(L, v)
    to_lm: list[array]  # d(v, L)

    def heuristic_to(self, target: int) -> Callable[[int], float]:
        """Return h(v) <= d(v, target) built from the landmark distances."""
        t = self.index[target]
        terms = [
            (f, tl, f[t], tt[t])
            for f, tl, tt in zip(self.from_lm, self.to_lm, self.to_lm)
            if f[t] < INF or tt[t] < INF
        ]
        index = self.index

        def h(v: int) -> float:
            i = index.get(v)
            if i is None:
                return 0.0
            best = 0.0
            for from_l, to_l, d_l_t, d_t_l in terms:
                a = from_l[i]
                if d_l_t < INF and a < INF and d_l_t - a > best:
                    best = d_l_t - a
                b = to_l[i]
                if d_t_l < INF and b < INF and b - d_t_l > best:
                    best = b - d_t_l
            return best

        return h


def build_landmarks(graph: RoadGraph, k: int = 6, seed: int = 0) -> Landmarks:
    """Pick k spread-out landmarks (farthest-point) and precompute distances to and from each."""
    nids = list(graph.nodes)
    index = getattr(graph, "_idx", None) or {n: i for i, n in enumerate(nids)}

    def dense(dist: dict[int, float]) -> array:
        out = array("d", [INF]) * len(nids)
        for n, d in dist.items():
            out[index[n]] = d
        return out

    rng = random.Random(seed)
    start = rng.choice(nids)
    first = multi_source_dijkstra(graph, [start]).dist
    current = max(first, key=first.get)  # farthest reachable node from a random start
    from_lm: list[array] = []
    to_lm: list[array] = []
    closest = [INF] * len(nids)  # distance to the nearest chosen landmark
    for _ in range(k):
        f = dense(multi_source_dijkstra(graph, [current]).dist)
        t = dense(multi_source_dijkstra(graph, [current], reverse=True).dist)
        from_lm.append(f)
        to_lm.append(t)
        for i in range(len(nids)):
            d = f[i] + t[i]
            if d < closest[i]:
                closest[i] = d
        # Next landmark: the node farthest (round trip) from all chosen ones.
        current = nids[max((i for i in range(len(nids)) if closest[i] < INF), key=closest.__getitem__)]
    return Landmarks(index, from_lm, to_lm)
