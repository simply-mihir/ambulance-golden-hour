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


# ---------------------------------------------------------------------------------------------
# Compact, read-only graph. A dict of lists of tuples costs ~280 bytes per edge in CPython; the
# same network in flat arrays (CSR) costs ~32. Same interface, same edge order, same results.
# ---------------------------------------------------------------------------------------------
from array import array  # noqa: E402
from collections.abc import Mapping  # noqa: E402


class _NodeMap(Mapping):
    """nodes[id] -> (lat, lon), backed by arrays."""

    def __init__(self, ids: array, lat: array, lon: array, idx: dict[int, int]):
        self._ids, self._lat, self._lon, self._idx = ids, lat, lon, idx

    def __getitem__(self, nid):
        i = self._idx[nid]
        return (self._lat[i], self._lon[i])

    def __contains__(self, nid):
        return nid in self._idx

    def __iter__(self):
        return iter(self._ids)

    def __len__(self):
        return len(self._ids)

    def items(self):
        return zip(self._ids, zip(self._lat, self._lon))


class _EdgeMap(Mapping):
    """adj[id] -> [(neighbour, seconds, metres), ...], backed by CSR arrays."""

    def __init__(self, ids: array, idx: dict[int, int], ptr: array, tgt: array, sec: array, met: array):
        self._ids, self._idx, self._ptr, self._tgt, self._sec, self._met = ids, idx, ptr, tgt, sec, met

    def get(self, nid, default=None):
        i = self._idx.get(nid)
        if i is None:
            return default
        a, b = self._ptr[i], self._ptr[i + 1]
        return list(zip(self._tgt[a:b], self._sec[a:b], self._met[a:b]))

    def __getitem__(self, nid):
        out = self.get(nid)
        if out is None:
            raise KeyError(nid)
        return out

    def __contains__(self, nid):
        return nid in self._idx

    def __iter__(self):
        return iter(self._ids)

    def __len__(self):
        return len(self._ids)

    def edge_count(self) -> int:
        return len(self._tgt)


class CompactRoadGraph(RoadGraph):
    """Read-only RoadGraph built straight from arrays (see `from_arrays`)."""

    @classmethod
    def from_arrays(cls, node_ids, lat, lon, src, dst, seconds, meters) -> "CompactRoadGraph":
        import numpy as np

        n = len(node_ids)
        ids = _to_array("q", node_ids)
        idx = dict(zip(ids.tolist(), range(n)))
        g = cls()
        g._idx = idx
        g.nodes = _NodeMap(ids, _to_array("d", lat), _to_array("d", lon), idx)

        def csr(key, other):
            # Stable sort keeps the original edge order inside each node, so tie-breaking is unchanged.
            order = np.argsort(key, kind="stable")
            counts = np.bincount(key, minlength=n)
            ptr = np.zeros(n + 1, dtype=np.int64)
            np.cumsum(counts, out=ptr[1:])
            ids_np = np.asarray(node_ids, dtype=np.int64)
            return (_to_array("q", ptr), _to_array("q", ids_np[other[order]]),
                    _to_array("f", np.asarray(seconds, dtype=np.float32)[order]),
                    _to_array("f", np.asarray(meters, dtype=np.float32)[order]))

        src = np.asarray(src, dtype=np.int64)
        dst = np.asarray(dst, dtype=np.int64)
        g.adj = _EdgeMap(ids, idx, *csr(src, dst))
        g.rev_adj = _EdgeMap(ids, idx, *csr(dst, src))
        g._compact_lat, g._compact_lon = np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64)
        g._compact_edges = (src, dst, np.asarray(seconds, dtype=np.float32))
        return g

    def neighbors(self, u: int, reverse: bool = False):
        e = self.rev_adj if reverse else self.adj
        i = e._idx.get(u)
        if i is None:
            return []
        a, b = e._ptr[i], e._ptr[i + 1]
        return list(zip(e._tgt[a:b], e._sec[a:b], e._met[a:b]))

    def add_node(self, *a, **k):
        raise TypeError("CompactRoadGraph is read-only")

    add_edge = add_node

    def update_max_speed(self) -> float:
        import numpy as np

        src, dst, sec = self._compact_edges
        lat, lon = self._compact_lat, self._compact_lon
        p1, p2 = np.radians(lat[src]), np.radians(lat[dst])
        dphi, dlam = p2 - p1, np.radians(lon[dst] - lon[src])
        a = np.sin(dphi * 0.5) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlam * 0.5) ** 2
        dist = 2.0 * EARTH_RADIUS_M * np.arctan2(np.sqrt(a), np.sqrt(np.maximum(0.0, 1.0 - a)))
        ok = sec > 0
        best = float((dist[ok] / sec[ok]).max()) if ok.any() else 1.0
        self.max_speed_mps = max(1.0, best) * 1.01
        # The arrays used only for this computation are not needed afterwards.
        del self._compact_edges, self._compact_lat, self._compact_lon
        return self.max_speed_mps


def _to_array(code: str, values) -> array:
    import numpy as np

    dtype = {"q": np.int64, "d": np.float64, "f": np.float32}[code]
    out = array(code)
    out.frombytes(np.ascontiguousarray(values, dtype=dtype).tobytes())
    return out
