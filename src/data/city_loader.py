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
DEFAULT_RADIUS_M = 8000  # 8 km radius (~200 sq km dense metro core)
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


def _extract_hospital_coords(row: Any) -> tuple[float, float] | None:
    geom = row.geometry
    if geom is None:
        return None
    centroid = geom.centroid
    if math.isnan(centroid.y) or math.isnan(centroid.x):
        return None
    return float(centroid.y), float(centroid.x)


def load_bengaluru_dataset(
    center: tuple[float, float] = DEFAULT_CENTER,
    radius_m: int = DEFAULT_RADIUS_M,
    force_refresh: bool = False,
) -> CityDataset:
    """Load Bengaluru's road network, hospitals, and ward populations (cached after first fetch)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"bengaluru_{radius_m}m.pkl"

    if cache_file.exists() and not force_refresh:
        with cache_file.open("rb") as f:
            return pickle.load(f)

    # 1. Download drivable road network from OpenStreetMap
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

    for idx, (_, row) in enumerate(gdf_hospitals.iterrows()):
        name = row.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        coords = _extract_hospital_coords(row)
        if coords is None:
            continue
        lat, lon = coords
        # Deduplicate hospitals within 350m of an already-added hospital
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
    )

    with cache_file.open("wb") as f:
        pickle.dump(dataset, f)

    return dataset


if __name__ == "__main__":
    ds = load_bengaluru_dataset()
    summary = {
        "city": ds.city_name,
        "nodes": len(ds.graph.nodes),
        "edges": sum(len(e) for e in ds.graph.adj.values()),
        "hospitals": len(ds.hospitals),
        "wards_represented": len({w.id for w in ds.node_ward.values()}),
        "total_population": round(ds.total_population),
    }
    print(json.dumps(summary, indent=2))
