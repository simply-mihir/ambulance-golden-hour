"""Lightweight directed road network graph and geospatial utilities."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

EARTH_RADIUS_M = 6_371_000.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in meters between two (lat, lon) coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi * 0.5) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda * 0.5) ** 2
    )
    return 2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


@dataclass
class RoadGraph:
    """Directed weighted road network graph.

    Nodes store (lat, lon) coordinates.
    Edges store (target_node_id, travel_time_s, length_m).
    """

    nodes: dict[int, tuple[float, float]] = field(default_factory=dict)
    adj: dict[int, list[tuple[int, float, float]]] = field(default_factory=dict)
    rev_adj: dict[int, list[tuple[int, float, float]]] = field(default_factory=dict)
    max_speed_mps: float = 33.33  # Upper bound for admissible A* heuristic
    landmarks: object | None = None  # optional ALT landmarks (see landmarks.py)

    def add_node(self, node_id: int, lat: float, lon: float) -> None:
        """Add a node with geographic coordinates."""
        self.nodes[node_id] = (lat, lon)
        self.adj.setdefault(node_id, [])
        self.rev_adj.setdefault(node_id, [])

    def add_edge(
        self,
        u: int,
        v: int,
        travel_time_s: float,
        length_m: float | None = None,
    ) -> None:
        """Add a directed edge u -> v with travel time (s) and optional length (m)."""
        if travel_time_s < 0:
            raise ValueError(f"Edge travel time must be non-negative, got {travel_time_s}")
        if length_m is None:
            if u in self.nodes and v in self.nodes:
                lat1, lon1 = self.nodes[u]
                lat2, lon2 = self.nodes[v]
                length_m = haversine_meters(lat1, lon1, lat2, lon2)
            else:
                length_m = 0.0
        self.adj.setdefault(u, []).append((v, travel_time_s, length_m))
        self.rev_adj.setdefault(v, []).append((u, travel_time_s, length_m))
        self.adj.setdefault(v, [])
        self.rev_adj.setdefault(u, [])

    def neighbors(self, u: int, reverse: bool = False) -> list[tuple[int, float, float]]:
        """Return outgoing (or incoming if reverse=True) edges (neighbor, time_s, length_m)."""
        return self.rev_adj.get(u, []) if reverse else self.adj.get(u, [])

    _GRID = 0.005  # ~550 m buckets for nearest-node lookups

    def _bucket(self, lat: float, lon: float) -> tuple[int, int]:
        return int(math.floor(lat / self._GRID)), int(math.floor(lon / self._GRID))

    def _build_index(self) -> dict[tuple[int, int], list[int]]:
        index: dict[tuple[int, int], list[int]] = {}
        for nid, (nlat, nlon) in self.nodes.items():
            index.setdefault(self._bucket(nlat, nlon), []).append(nid)
        self._index = index
        self._index_size = len(self.nodes)
        return index

    def nearest_node(self, lat: float, lon: float) -> int:
        """Find the nearest graph node to (lat, lon) using a bucket grid (exact result)."""
        if not self.nodes:
            raise ValueError("Graph has no nodes")
        index = getattr(self, "_index", None)
        if index is None or self._index_size != len(self.nodes):
            index = self._build_index()
        cos_lat = math.cos(math.radians(lat))
        bi, bj = self._bucket(lat, lon)
        best_id, best_score = -1, math.inf
        ring = 0
        while True:
            cells = (
                [(bi, bj)]
                if ring == 0
                else [
                    (i, j)
                    for i in range(bi - ring, bi + ring + 1)
                    for j in (bj - ring, bj + ring)
                ]
                + [
                    (i, j)
                    for j in range(bj - ring + 1, bj + ring)
                    for i in (bi - ring, bi + ring)
                ]
            )
            for cell in cells:
                for nid in index.get(cell, ()):
                    nlat, nlon = self.nodes[nid]
                    score = (nlat - lat) ** 2 + ((nlon - lon) * cos_lat) ** 2
                    if score < best_score:
                        best_score, best_id = score, nid
            # Anything in ring r+1 is at least r buckets away, so stop once beaten.
            if best_id != -1 and math.sqrt(best_score) <= ring * self._GRID * min(1.0, cos_lat):
                return best_id
            ring += 1
            if ring > 50:  # far outside the network: plain scan
                return min(
                    self.nodes,
                    key=lambda n: (self.nodes[n][0] - lat) ** 2
                    + ((self.nodes[n][1] - lon) * cos_lat) ** 2,
                )

    def update_max_speed(self) -> float:
        """Compute the maximum implied edge speed (m/s) to guarantee A* admissibility."""
        max_spd = 1.0
        for u, edges in self.adj.items():
            lat1, lon1 = self.nodes[u]
            for v, t, _ in edges:
                if t > 0:
                    lat2, lon2 = self.nodes[v]
                    dist = haversine_meters(lat1, lon1, lat2, lon2)
                    spd = dist / t
                    if spd > max_spd:
                        max_spd = spd
        self.max_speed_mps = max_spd * 1.01
        return self.max_speed_mps
