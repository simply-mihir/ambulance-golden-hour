"""Bengaluru ward/zone population dataset and node-level population allocation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from src.algorithms.graph import RoadGraph, haversine_meters


@dataclass(frozen=True)
class Ward:
    """A city ward with geographic centroid and population."""

    id: str
    name: str
    zone: str
    lat: float
    lon: float
    population: int


# Representative Bengaluru (BBMP) wards & major urban clusters across all 8 zones
# with realistic 2025/2026 population distribution (~98 lakh across the metro core).
BENGALURU_WARDS: list[Ward] = [
    # East / Mahadevapura / Whitefield
    Ward("W01", "Whitefield", "Mahadevapura", 12.9698, 77.7500, 310000),
    Ward("W02", "Marathahalli", "Mahadevapura", 12.9591, 77.6974, 285000),
    Ward("W03", "KR Puram", "Mahadevapura", 13.0012, 77.6962, 295000),
    Ward("W04", "Mahadevapura", "Mahadevapura", 12.9915, 77.6870, 240000),
    Ward("W05", "Bellandur", "Mahadevapura", 12.9255, 77.6762, 305000),
    Ward("W06", "Varthur", "Mahadevapura", 12.9406, 77.7469, 210000),
    Ward("W07", "Indiranagar", "East", 12.9784, 77.6408, 225000),
    Ward("W08", "CV Raman Nagar", "East", 12.9855, 77.6639, 215000),
    Ward("W09", "Banaswadi", "East", 13.0124, 77.6518, 235000),
    Ward("W10", "Halasuru", "East", 12.9817, 77.6286, 185000),
    Ward("W11", "Shivajinagar", "East", 12.9857, 77.6057, 195000),
    # Central / South
    Ward("W12", "MG Road / Shanthala Nagar", "East", 12.9756, 77.6066, 155000),
    Ward("W13", "Koramangala", "South", 12.9352, 77.6245, 265000),
    Ward("W14", "BTM Layout", "South", 12.9166, 77.6101, 290000),
    Ward("W15", "Jayanagar", "South", 12.9308, 77.5838, 255000),
    Ward("W16", "JP Nagar", "South", 12.9063, 77.5857, 295000),
    Ward("W17", "Basavanagudi", "South", 12.9406, 77.5738, 210000),
    Ward("W18", "Banashankari", "South", 12.9255, 77.5468, 315000),
    Ward("W19", "Padmanabhanagar", "South", 12.9182, 77.5562, 235000),
    Ward("W20", "Chickpet / Majestic", "West", 12.9702, 77.5762, 220000),
    # Bommanahalli / Outer South-East
    Ward("W21", "HSR Layout", "Bommanahalli", 12.9121, 77.6446, 275000),
    Ward("W22", "Bommanahalli", "Bommanahalli", 12.9030, 77.6245, 265000),
    Ward("W23", "Begur", "Bommanahalli", 12.8794, 77.6298, 225000),
    Ward("W24", "Hulimavu", "Bommanahalli", 12.8788, 77.6033, 215000),
    Ward("W25", "Gottigere", "Bommanahalli", 12.8568, 77.5889, 195000),
    Ward("W26", "Electronic City North", "Bommanahalli", 12.8588, 77.6602, 250000),
    # West / RR Nagar
    Ward("W27", "Rajajinagar", "West", 12.9982, 77.5530, 265000),
    Ward("W28", "Malleshwaram", "West", 13.0055, 77.5692, 235000),
    Ward("W29", "Vijayanagar", "West", 12.9719, 77.5327, 285000),
    Ward("W30", "Basaveshwaranagar", "West", 12.9912, 77.5396, 240000),
    Ward("W31", "Nagarabhavi", "RR Nagar", 12.9592, 77.5105, 235000),
    Ward("W32", "Rajarajeshwari Nagar", "RR Nagar", 12.9188, 77.5194, 260000),
    Ward("W33", "Kengeri", "RR Nagar", 12.9077, 77.4820, 225000),
    Ward("W34", "Uttarahalli", "RR Nagar", 12.9056, 77.5453, 215000),
    Ward("W35", "Peenya / Dasarahalli", "Dasarahalli", 13.0285, 77.5190, 310000),
    Ward("W36", "Yeshwanthpur", "West", 13.0250, 77.5500, 245000),
    # North / Yelahanka
    Ward("W37", "Hebbal", "Yelahanka", 13.0358, 77.5970, 255000),
    Ward("W38", "RT Nagar", "East", 13.0218, 77.5950, 220000),
    Ward("W39", "Mathikere", "West", 13.0334, 77.5639, 210000),
    Ward("W40", "Yelahanka", "Yelahanka", 13.1007, 77.5963, 275000),
    Ward("W41", "Jakkur", "Yelahanka", 13.0785, 77.6062, 195000),
    Ward("W42", "Hennur / Horamavu", "East", 13.0359, 77.6431, 270000),
    Ward("W43", "Vidyaranyapura", "Yelahanka", 13.0764, 77.5594, 230000),
    Ward("W44", "Jalahalli", "Dasarahalli", 13.0457, 77.5478, 215000),
]


def assign_ward_populations_to_nodes(
    graph: RoadGraph,
    wards: list[Ward] = BENGALURU_WARDS,
    max_snap_distance_m: float = 2000.0,
) -> tuple[dict[int, float], dict[int, Ward]]:
    """Assign each road node to its nearest ward (Voronoi partition) and distribute ward population.

    Returns:
        node_pop: Mapping from node_id -> population allocated to that node.
        node_ward: Mapping from node_id -> assigned Ward.
    """
    if not graph.nodes or not wards:
        return {}, {}

    ward_nodes: dict[str, list[int]] = {w.id: [] for w in wards}
    node_ward: dict[int, Ward] = {}

    for nid, (nlat, nlon) in graph.nodes.items():
        cos_lat = math.cos(math.radians(nlat))
        best_ward = wards[0]
        best_score = math.inf
        for w in wards:
            dlat = w.lat - nlat
            dlon = (w.lon - nlon) * cos_lat
            score = dlat * dlat + dlon * dlon
            if score < best_score:
                best_score = score
                best_ward = w
        ward_nodes[best_ward.id].append(nid)
        node_ward[nid] = best_ward

    node_pop: dict[int, float] = {}
    for w in wards:
        nids = ward_nodes[w.id]
        if not nids:
            continue
        # A ward whose centroid is far from every road node lies outside the modelled area.
        # Its population is left out instead of being piled onto the network edge.
        if min(haversine_meters(w.lat, w.lon, *graph.nodes[n]) for n in nids) > max_snap_distance_m:
            continue
        per_node = w.population / len(nids)
        for nid in nids:
            node_pop[nid] = per_node

    return node_pop, node_ward


def assign_grid_population_to_nodes(
    graph: RoadGraph,
    cells: list[tuple[str, float, float, float, str, str]],
    cell_deg: float = 1.0 / 120.0,
    max_snap_distance_m: float = 2000.0,
    polygons: list[tuple[str, str, Any, int]] | None = None,
    allocation: str = "spread",
) -> tuple[dict[int, float], dict[int, Ward], list[Ward]]:
    """Spread each population cell over the road nodes inside it.

    allocation="spread" shares a cell over the nodes inside it (right for coarse cells);
    "nearest" gives it to the closest node (right when cells are about road-spacing wide).
    A cell with no node inside is snapped to the nearest node within max_snap_distance_m;
    otherwise it lies outside the modelled network and its people are not counted.
    cells: (cell_id, lat, lon, population, ward_id, ward_name).
    """
    def key(lat: float, lon: float) -> tuple[int, int]:
        return int(math.floor(lat / cell_deg)), int(math.floor(lon / cell_deg))

    by_cell: dict[tuple[int, int], list[int]] = {}
    for nid, (nlat, nlon) in graph.nodes.items():
        by_cell.setdefault(key(nlat, nlon), []).append(nid)

    ward_pop: dict[str, float] = {}
    ward_names: dict[str, str] = {}
    ward_pts: dict[str, list[tuple[float, float]]] = {}
    for _, lat, lon, pop, wid, wname in cells:
        ward_pop[wid] = ward_pop.get(wid, 0.0) + pop
        ward_names[wid] = wname
        ward_pts.setdefault(wid, []).append((lat, lon))
    wards = {
        wid: Ward(
            wid, ward_names[wid], "",
            sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts),
            round(ward_pop[wid]),
        )
        for wid, pts in ward_pts.items()
    }

    node_pop: dict[int, float] = {}
    cell_ward: dict[int, str] = {}
    for _, lat, lon, pop, wid, _name in cells:
        nodes = by_cell.get(key(lat, lon)) if allocation == "spread" else None
        if not nodes:
            nearest = graph.nearest_node(lat, lon)
            if haversine_meters(lat, lon, *graph.nodes[nearest]) > max_snap_distance_m:
                continue
            nodes = [nearest]
        share = pop / len(nodes)
        for nid in nodes:
            node_pop[nid] = node_pop.get(nid, 0.0) + share
            cell_ward[nid] = wid  # fallback when no polygon contains the node

    if polygons:
        # Finer than the 1 km cells: each node takes the ward polygon it lies in.
        from shapely.geometry import Point
        from shapely.strtree import STRtree

        geoms = [g for _, _, g, _ in polygons]
        tree = STRtree(geoms)
        poly_wards: dict[str, Ward] = {}
        node_ward = {}
        for nid in node_pop:
            lat, lon = graph.nodes[nid]
            hits = tree.query(Point(lon, lat), predicate="within")
            if len(hits):
                pid, pname, _, _ = polygons[
                    int(min(hits, key=lambda i: (polygons[i][3], geoms[i].area)))
                ]
                node_ward[nid] = poly_wards.setdefault(pid, Ward(pid, pname, "", 0.0, 0.0, 0))
            else:
                node_ward[nid] = wards.get(cell_ward[nid]) or poly_wards.setdefault(
                    "W_UNASSIGNED", Ward("W_UNASSIGNED", "Outside ward boundaries", "", lat, lon, 0)
                )
        # Recompute each ward's centroid and population from its nodes.
        members: dict[str, list[int]] = {}
        for nid, w in node_ward.items():
            members.setdefault(w.id, []).append(nid)
        final: dict[str, Ward] = {}
        for wid, nids in members.items():
            w = node_ward[nids[0]]
            final[wid] = Ward(
                wid, w.name, "",
                sum(graph.nodes[n][0] for n in nids) / len(nids),
                sum(graph.nodes[n][1] for n in nids) / len(nids),
                round(sum(node_pop[n] for n in nids)),
            )
        node_ward = {n: final[w.id] for n, w in node_ward.items()}
        return node_pop, node_ward, list(final.values())

    node_ward = {nid: wards[wid] for nid, wid in cell_ward.items()}
    return node_pop, node_ward, list(wards.values())
