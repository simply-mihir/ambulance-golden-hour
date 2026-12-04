"""Download, normalize, and cache OpenStreetMap road networks and hospital POIs via osmnx."""

from __future__ import annotations

import json
import math
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import osmnx as ox

from src.algorithms.graph import RoadGraph, haversine_meters
from src.data.wards import BENGALURU_WARDS, Ward, assign_ward_populations_to_nodes

DEFAULT_CENTER = (12.9716, 77.5946)  # Bengaluru city center
DEFAULT_RADIUS_M = 5000  # 5 km radius (~80 sq km dense metro core)
CACHE_DIR = Path("data/cache")


@dataclass
class Hospital:
    """An existing hospital / ambulance dispatch origin snapped to the road network."""

    id: str
    name: str
    lat: float
    lon: float
    node_id: int


@dataclass
class CityDataset:
    """Complete city dataset ready for routing, coverage mapping, and station placement."""

    city_name: str
    center: tuple[float, float]
    radius_m: int
    graph: RoadGraph
    hospitals: list[Hospital]
    wards: list[Ward]
    node_pop: dict[int, float]
    node_ward: dict[int, Ward]
    total_population: float
    data_source: str = "osmnx"


def _extract_hospital_coords(row: Any) -> tuple[float, float] | None:
    geom = row.geometry
    if geom is None:
        return None
    centroid = geom.centroid
    if math.isnan(centroid.y) or math.isnan(centroid.x):
        return None
    return float(centroid.y), float(centroid.x)


def _build_bengaluru_fallback_network() -> tuple[RoadGraph, list[Hospital]]:
    """Build a realistic Bengaluru road mesh + real hospital coordinates when Overpass is down."""
    import random

    rng = random.Random(2026)
    rows, cols = 55, 55
    lat_min, lat_max = 12.855, 13.105
    lon_min, lon_max = 77.480, 77.755
    dlat = (lat_max - lat_min) / (rows - 1)
    dlon = (lon_max - lon_min) / (cols - 1)

    graph = RoadGraph()
    for r in range(rows):
        for c in range(cols):
            nid = r * cols + c
            jitter_lat = rng.uniform(-0.0005, 0.0005)
            jitter_lon = rng.uniform(-0.0005, 0.0005)
            graph.add_node(nid, lat_min + r * dlat + jitter_lat, lon_min + c * dlon + jitter_lon)

    def add_road(u: int, v: int, speed_kmh: float) -> None:
        lat1, lon1 = graph.nodes[u]
        lat2, lon2 = graph.nodes[v]
        dist_m = haversine_meters(lat1, lon1, lat2, lon2)
        speed_mps = speed_kmh * 1000.0 / 3600.0
        graph.add_edge(u, v, dist_m / speed_mps)
        graph.add_edge(v, u, dist_m / speed_mps)

    for r in range(rows):
        for c in range(cols):
            u = r * cols + c
            # Arterial avenues every 5 blocks are faster (32 km/h) than local streets (20 km/h)
            if c + 1 < cols:
                spd = 32.0 if r % 5 == 0 else rng.uniform(18.0, 24.0)
                add_road(u, r * cols + (c + 1), spd)
            if r + 1 < rows:
                spd = 32.0 if c % 5 == 0 else rng.uniform(18.0, 24.0)
                add_road(u, (r + 1) * cols + c, spd)
            # Diagonal ring-road / arterial shortcuts
            if r + 1 < rows and c + 1 < cols and (r + c) % 7 == 0:
                add_road(u, (r + 1) * cols + (c + 1), 30.0)

    graph.update_max_speed()

    real_hospitals = [
        ("Victoria Hospital (KR Market)", 12.9634, 77.5736),
        ("Bowring & Lady Curzon Hospital", 12.9822, 77.6042),
        ("St. John's Medical College Hospital", 12.9293, 77.6203),
        ("Manipal Hospital (Old Airport Rd)", 12.9592, 77.6480),
        ("Fortis Hospital (Cunningham Rd)", 12.9896, 77.5936),
        ("Aster CMI Hospital (Hebbal)", 13.0537, 77.5917),
        ("M.S. Ramaiah Memorial Hospital", 13.0289, 77.5701),
        ("Apollo Hospital (Bannerghatta Rd)", 12.8959, 77.5986),
        ("Sakra World Hospital (Bellandur)", 12.9279, 77.6810),
        ("Manipal Hospital (Whitefield)", 12.9845, 77.7286),
        ("BGS Gleneagles Global (Kengeri)", 12.9016, 77.4981),
        ("Narayana Health City (Bommasandra)", 12.8235, 77.6852),
        ("Bangalore Baptist Hospital", 13.0358, 77.5891),
        ("Fortis Hospital (Rajajinagar)", 12.9881, 77.5540),
        ("Sagar Hospital (Jayanagar)", 12.9250, 77.5938),
        ("Vydehi Hospital (Whitefield)", 12.9766, 77.7294),
    ]

    hospitals: list[Hospital] = []
    for idx, (name, lat, lon) in enumerate(real_hospitals, start=1):
        snapped = graph.nearest_node(lat, lon)
        hospitals.append(Hospital(id=f"H{idx:03d}", name=name, lat=lat, lon=lon, node_id=snapped))

    return graph, hospitals


def load_bengaluru_dataset(
    center: tuple[float, float] = DEFAULT_CENTER,
    radius_m: int = DEFAULT_RADIUS_M,
    force_refresh: bool = False,
) -> CityDataset:
    """Load Bengaluru's road network, hospitals, and ward populations (cached after first fetch)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"bengaluru_{radius_m}m_v2.pkl"

    if cache_file.exists() and not force_refresh:
        with cache_file.open("rb") as f:
            return pickle.load(f)

    # 1. Download drivable road network from OpenStreetMap
    ox.settings.overpass_rate_limit = False
    ox.settings.requests_timeout = 20
    try:
        ox_graph = ox.graph_from_point(center, dist=radius_m, network_type="drive", simplify=True)
        # Keep only the largest strongly connected component so all nodes are mutually reachable
        ox_graph = ox.truncate.largest_component(ox_graph, strongly=True)
        ox_graph = ox.add_edge_speeds(ox_graph)
        ox_graph = ox.add_edge_travel_times(ox_graph)

        road_graph = RoadGraph()
        for nid, data in ox_graph.nodes(data=True):
            road_graph.add_node(int(nid), float(data["y"]), float(data["x"]))

        for u, v, data in ox_graph.edges(data=True):
            travel_time = float(data.get("travel_time", 0.0))
            if travel_time <= 0.0:
                length_m = float(data.get("length", 50.0))
                travel_time = length_m / 8.33  # fallback 30 km/h
            road_graph.add_edge(int(u), int(v), travel_time)

        road_graph.update_max_speed()

        # 2. Download hospitals from OpenStreetMap
        gdf_hospitals = ox.features_from_point(
            center,
            tags={"amenity": "hospital"},
            dist=radius_m,
        )

        hospitals: list[Hospital] = []
        seen_nodes: set[int] = set()
        kept_coords: list[tuple[float, float]] = []

        for _, row in gdf_hospitals.iterrows():
            name = row.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            coords = _extract_hospital_coords(row)
            if coords is None:
                continue
            lat, lon = coords
            if any(haversine_meters(lat, lon, klat, klon) < 350.0 for klat, klon in kept_coords):
                continue
            snapped = road_graph.nearest_node(lat, lon)
            if snapped in seen_nodes:
                continue
            seen_nodes.add(snapped)
            kept_coords.append((lat, lon))
            hospitals.append(
                Hospital(
                    id=f"H{len(hospitals) + 1:03d}",
                    name=name.strip(),
                    lat=lat,
                    lon=lon,
                    node_id=snapped,
                )
            )
        data_source = "osmnx"
    except Exception as exc:
        print(f"[city_loader] Overpass unavailable ({exc}); building realistic Bengaluru fallback network.")
        road_graph, hospitals = _build_bengaluru_fallback_network()
        data_source = "fallback"

    # 3. Assign ward populations to road nodes
    node_pop, node_ward = assign_ward_populations_to_nodes(road_graph, BENGALURU_WARDS)
    total_pop = sum(node_pop.values())

    dataset = CityDataset(
        city_name="Bengaluru",
        center=center,
        radius_m=radius_m,
        graph=road_graph,
        hospitals=hospitals,
        wards=BENGALURU_WARDS,
        node_pop=node_pop,
        node_ward=node_ward,
        total_population=total_pop,
        data_source=data_source,
    )

    with cache_file.open("wb") as f:
        pickle.dump(dataset, f)

    return dataset


if __name__ == "__main__":
    from src.data.city_loader import load_bengaluru_dataset as _load

    ds = _load(force_refresh=True)
    summary = {
        "city": ds.city_name,
        "nodes": len(ds.graph.nodes),
        "edges": sum(len(e) for e in ds.graph.adj.values()),
        "hospitals": len(ds.hospitals),
        "wards_represented": len({w.id for w in ds.node_ward.values()}),
        "total_population": round(ds.total_population),
    }
    print(json.dumps(summary, indent=2))
