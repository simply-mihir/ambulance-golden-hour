"""Download, normalize, and cache OpenStreetMap road networks and hospital POIs via osmnx."""

from __future__ import annotations

import csv
import gzip
import hashlib
import os
import json
import math
import pickle
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.algorithms.graph import RoadGraph, haversine_meters
from src.config import ROOT, load_config
from src.data.wards import (
    BENGALURU_WARDS,
    Ward,
    assign_grid_population_to_nodes,
    assign_ward_populations_to_nodes,
)

CACHE_DIR = ROOT / "data" / "cache"
# Compressed copy of the processed dataset that ships with the repository (see scripts/build_prebuilt.py).
# Building it from the road snapshot takes minutes on a small host; reading it takes seconds.
PREBUILT_DIR = ROOT / "data" / "prebuilt"


@dataclass
class Hospital:
    """An existing hospital / ambulance dispatch origin snapped to the road network."""

    id: str
    name: str
    lat: float
    lon: float
    node_id: int
    snap_distance_m: float = 0.0
    emergency_department: str | None = None
    trauma_level: str | None = None
    beds: str | None = None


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
    quality: dict[str, Any] = field(default_factory=dict)


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def load_extra_hospitals(path: Path, graph: RoadGraph, start: int) -> list[Hospital]:
    """Hospitals the OpenStreetMap extract lacks (each row names its source), appended after the extract.

    Ids continue the extract's numbering (H097, H098, ...), so existing ids and curated rows keep their meaning.
    """
    out: list[Hospital] = []
    with path.open(newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            lat, lon = float(row["lat"]), float(row["lon"])
            node = graph.nearest_node(lat, lon)
            out.append(Hospital(
                id=f"H{start + i:03d}", name=row["name"].strip(), lat=lat, lon=lon, node_id=node,
                snap_distance_m=haversine_meters(lat, lon, *graph.nodes[node]),
                emergency_department=(row.get("emergency_department") or "").strip() or "yes",
            ))
    return out


def load_hospital_csv(path: Path, graph: RoadGraph) -> list[Hospital]:
    """Load a curated emergency-hospital list. Rows marked emergency_department=no are skipped."""
    hospitals: list[Hospital] = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ed = (row.get("emergency_department") or "").strip() or None
            if ed and ed.lower() in {"no", "false", "0"}:
                continue
            lat, lon = float(row["lat"]), float(row["lon"])
            node = graph.nearest_node(lat, lon)
            hospitals.append(
                Hospital(
                    id=row["hospital_id"],
                    name=row["name"],
                    lat=lat,
                    lon=lon,
                    node_id=node,
                    snap_distance_m=haversine_meters(lat, lon, *graph.nodes[node]),
                    emergency_department=ed,
                    trauma_level=row.get("trauma_level") or None,
                    beds=row.get("beds") or None,
                )
            )
    return hospitals


def load_population_csv(path: Path) -> list[Ward]:
    with path.open(newline="", encoding="utf-8") as f:
        return [
            Ward(r["ward_id"], r["name"], r.get("zone") or "", float(r["lat"]), float(r["lon"]), int(float(r["population"])))
            for r in csv.DictReader(f)
        ]


def build_quality_report(
    graph: RoadGraph,
    hospitals: list[Hospital],
    wards: list[Ward],
    node_pop: dict[int, float],
    node_ward: dict[int, Ward],
    max_hospital_snap_m: float,
) -> dict[str, Any]:
    represented = {node_ward[n].id for n, p in node_pop.items() if p > 0}
    snaps = sorted(h.snap_distance_m for h in hospitals)
    return {
        "road_nodes": len(graph.nodes),
        "road_edges": sum(len(e) for e in graph.adj.values()),
        "hospitals": len(hospitals),
        "hospital_snap_m_median": round(snaps[len(snaps) // 2], 1) if snaps else None,
        "hospital_snap_m_max": round(snaps[-1], 1) if snaps else None,
        "suspicious_hospital_snaps": [h.name for h in hospitals if h.snap_distance_m > max_hospital_snap_m],
        "population_input": sum(w.population for w in wards),
        "population_represented": round(sum(node_pop.values())),
        "wards_input": len(wards),
        "wards_represented": len(represented),
        "wards_not_represented": [w.name for w in wards if w.id not in represented],
    }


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
        graph.add_edge(u, v, dist_m / speed_mps, dist_m)
        graph.add_edge(v, u, dist_m / speed_mps, dist_m)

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
        hospitals.append(
            Hospital(
                id=f"H{idx:03d}", name=name, lat=lat, lon=lon, node_id=snapped,
                snap_distance_m=haversine_meters(lat, lon, *graph.nodes[snapped]),
            )
        )

    return graph, hospitals


def load_bengaluru_dataset(force_refresh: bool = False) -> CityDataset:
    """Load Bengaluru's road network, hospitals, and ward populations (cached after first fetch)."""
    cfg = load_config()
    city, roads = cfg["city"], cfg["roads"]
    hosp_cfg, pop_cfg = cfg["hospitals"], cfg["population"]
    center = (float(city["center"][0]), float(city["center"][1]))
    radius_m = int(city["radius_m"])

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # Cache key covers every setting (and input CSV) that changes the processed data.
    inputs = [city, roads, hosp_cfg, pop_cfg]
    for csv_path in (hosp_cfg["curated_csv"], pop_cfg["source_csv"], pop_cfg.get("ward_geojson", "")):
        if csv_path:
            inputs.append(_resolve(csv_path).read_text(encoding="utf-8"))
    if roads.get("snapshot"):
        snap = _resolve(roads["snapshot"])
        for name in ("meta.json", "hospitals.csv"):   # the snapshot's hospital list feeds the dataset too
            if (snap / name).exists():
                inputs.append((snap / name).read_text(encoding="utf-8"))
    extra_path = _resolve(hosp_cfg["extra_csv"]) if hosp_cfg.get("extra_csv") else None
    if extra_path and extra_path.exists():
        inputs.append(extra_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:10]
    cache_file = CACHE_DIR / f"{city['id']}_v4_{digest}.pkl"

    if cache_file.exists() and not force_refresh:
        with cache_file.open("rb") as f:
            return pickle.load(f)
    prebuilt = PREBUILT_DIR / (cache_file.name + ".gz")
    if prebuilt.exists() and not force_refresh:
        try:
            with gzip.open(prebuilt, "rb") as f:
                return pickle.load(f)
        except Exception:  # unreadable or from an older code layout: rebuild below
            pass

    snap_dir = _resolve(roads["snapshot"]) if roads.get("snapshot") else None
    if snap_dir and (snap_dir / "graph.npz").exists() and not os.environ.get("GOLDENHOUR_NO_SNAPSHOT"):
        from src.data.snapshot import load_snapshot

        road_graph, hospitals, snap_meta = load_snapshot(snap_dir)
        explicit_pct = snap_meta.get("explicit_speed_edge_pct", 0.0)
        data_source = "osmnx"
        used_snapshot = True
    else:
        used_snapshot = False
        # 1. Download drivable road network from OpenStreetMap
        import osmnx as ox  # heavy, and only needed when rebuilding from OpenStreetMap

        ox.settings.overpass_rate_limit = False
        ox.settings.requests_timeout = roads.get("overpass_timeout_s", 20)
        try:
            ox_graph = ox.graph_from_point(center, dist=radius_m, network_type=roads["network_type"], simplify=True)
            # Keep only the largest strongly connected component so all nodes are mutually reachable
            ox_graph = ox.truncate.largest_component(ox_graph, strongly=True)
            explicit_speed = sum(1 for *_, d in ox_graph.edges(data=True) if d.get("maxspeed"))
            explicit_pct = round(100.0 * explicit_speed / max(1, ox_graph.number_of_edges()), 1)
            ox_graph = ox.add_edge_speeds(
                ox_graph,
                hwy_speeds=roads["fallback_speed_kph"],
                fallback=roads["default_speed_kph"],
            )
            ox_graph = ox.add_edge_travel_times(ox_graph)

            road_graph = RoadGraph()
            for nid, data in ox_graph.nodes(data=True):
                road_graph.add_node(int(nid), float(data["y"]), float(data["x"]))

            for u, v, data in ox_graph.edges(data=True):
                travel_time = float(data.get("travel_time", 0.0))
                length_m = float(data.get("length", 50.0))
                if travel_time <= 0.0:
                    travel_time = length_m / (roads["default_speed_kph"] / 3.6)
                road_graph.add_edge(int(u), int(v), travel_time, length_m)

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
                tag = row.get("emergency")
                if tag == "no" or (hosp_cfg["osm_require_emergency_yes"] and tag != "yes"):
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
                        snap_distance_m=haversine_meters(lat, lon, *road_graph.nodes[snapped]),
                        emergency_department=row.get("emergency") if isinstance(row.get("emergency"), str) else None,
                    )
                )
            data_source = "osmnx"
        except Exception as exc:
            if not cfg["roads"].get("allow_synthetic_fallback", False):
                raise RuntimeError(
                    f"OpenStreetMap download failed ({exc}). Retry later or raise roads.overpass_timeout_s. "
                    "Set roads.allow_synthetic_fallback = true only for offline demos."
                ) from exc
            print(f"[city_loader] Overpass unavailable ({exc}); building SYNTHETIC fallback network.")
            road_graph, hospitals = _build_bengaluru_fallback_network()
            data_source = "fallback"
            explicit_pct = 0.0


    if extra_path and extra_path.exists() and not hosp_cfg["curated_csv"]:
        hospitals = hospitals + load_extra_hospitals(extra_path, road_graph, start=len(hospitals) + 1)
    if hosp_cfg["curated_csv"]:
        hospitals = load_hospital_csv(_resolve(hosp_cfg["curated_csv"]), road_graph)
    if not hospitals:
        raise RuntimeError("No hospitals available; set hospitals.curated_csv in the config.")

    # 3. Assign ward populations to road nodes
    if pop_cfg["source_csv"] and pop_cfg["format"] == "grid":
        with _resolve(pop_cfg["source_csv"]).open(newline="", encoding="utf-8") as f:
            cells = [
                (r["cell_id"], float(r["lat"]), float(r["lon"]), float(r["population"]),
                 r["ward_id"], r["ward_name"])
                for r in csv.DictReader(f)
            ]
        polygons = None
        if pop_cfg.get("ward_geojson") and _resolve(pop_cfg["ward_geojson"]).exists():
            from shapely.geometry import shape

            gj = json.loads(_resolve(pop_cfg["ward_geojson"]).read_text(encoding="utf-8"))
            polygons = [
                (f["properties"]["ward_id"], f["properties"]["name"], shape(f["geometry"]), f["properties"].get("prio", 0))
                for f in gj["features"]
            ]
        node_pop, node_ward, wards = assign_grid_population_to_nodes(
            road_graph, cells, max_snap_distance_m=pop_cfg["max_snap_distance_m"], polygons=polygons,
            allocation=pop_cfg.get("allocation", "spread"),
        )
        # Report against the population in the cell file, not the ward totals.
        quality_input = round(sum(c[3] for c in cells))
    else:
        wards = (
            load_population_csv(_resolve(pop_cfg["source_csv"]))
            if pop_cfg["source_csv"] else BENGALURU_WARDS
        )
        node_pop, node_ward = assign_ward_populations_to_nodes(
            road_graph, wards, max_snap_distance_m=pop_cfg["max_snap_distance_m"]
        )
        quality_input = None
    quality = build_quality_report(
        road_graph, hospitals, wards, node_pop, node_ward, hosp_cfg["max_snap_distance_m"]
    )
    if quality_input is not None:
        quality["population_input"] = quality_input
        quality["population_not_in_network"] = quality_input - quality["population_represented"]
        quality["wards_not_represented"] = quality["wards_not_represented"][:10]
    quality["explicit_speed_edge_pct"] = explicit_pct
    quality["road_source"] = "snapshot" if used_snapshot else data_source
    if roads.get("alt_landmarks", 6) > 0 and getattr(road_graph, "landmarks", None) is None:
        from src.algorithms.landmarks import build_landmarks

        road_graph.landmarks = build_landmarks(road_graph, k=roads.get("alt_landmarks", 6))
    quality["population_source"] = pop_cfg["source_csv"] or "built-in ward estimates (not census data)"
    quality["built_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    dataset = CityDataset(
        city_name=city["name"],
        center=center,
        radius_m=radius_m,
        graph=road_graph,
        hospitals=hospitals,
        wards=wards,
        node_pop=node_pop,
        node_ward=node_ward,
        total_population=sum(node_pop.values()),
        data_source=data_source,
        quality=quality,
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
