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

    def nearest_node(self, lat: float, lon: float) -> int:
        """Find the nearest graph node to (lat, lon)."""
        if not self.nodes:
            raise ValueError("Graph has no nodes")
        cos_lat = math.cos(math.radians(lat))
        best_id = -1
        best_score = math.inf
        for nid, (nlat, nlon) in self.nodes.items():
            dlat = nlat - lat
            dlon = (nlon - lon) * cos_lat
            score = dlat * dlat + dlon * dlon
            if score < best_score:
                best_score = score
                best_id = nid
        return best_id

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
