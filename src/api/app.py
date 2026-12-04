"""FastAPI server exposing coverage heatmaps, click-to-route A*/Dijkstra, and greedy station placement."""

from __future__ import annotations

import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from src.algorithms.multi_source import MultiSourceResult, multi_source_dijkstra
from src.algorithms.shortest_path import astar, dijkstra
from src.algorithms.station_placement import PlacementPlan, greedy_max_coverage
from src.data.city_loader import CityDataset, load_bengaluru_dataset

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _format_indian_population(pop: float) -> str:
    """Format population in lakh/crore for impactful presentation."""
    if pop >= 10_000_000:
        return f"{pop / 10_000_000:.2f} crore"
    if pop >= 100_000:
        return f"{pop / 100_000:.2f} lakh"
    if pop >= 1_000:
        return f"{pop / 1_000:.1f}k"
    return f"{int(round(pop))}"


class CityService:
    """Holds loaded city graph, cached multi-source coverage maps, and greedy placement plans."""

    def __init__(self, dataset: CityDataset | None = None) -> None:
        self.dataset = dataset or load_bengaluru_dataset()
        self.hospital_nodes = [h.node_id for h in self.dataset.hospitals]
        self.hospital_by_node = {h.node_id: h for h in self.dataset.hospitals}
        self.node_ward_name = {nid: w.name for nid, w in self.dataset.node_ward.items()}

        # Baseline multi-source Dijkstra from all existing hospitals
        self.baseline_coverage = multi_source_dijkstra(self.dataset.graph, self.hospital_nodes)

        # Sample ~2,500 spatially distributed nodes for crisp, fast heatmap rendering
        self.heatmap_nodes = self._sample_heatmap_nodes(max_points=2600)

        # Caches keyed by (threshold_min) and (threshold_min, k)
        self._plans: dict[int, PlacementPlan] = {}
        self._coverage_cache: dict[tuple[int, int], MultiSourceResult] = {}

    def _sample_heatmap_nodes(self, max_points: int = 2600) -> list[int]:
        nids = list(self.dataset.graph.nodes.keys())
        if len(nids) <= max_points:
            return nids
        step = max(1, len(nids) // max_points)
        return nids[::step][:max_points]

    def get_plan(self, threshold_min: int, max_k: int = 8) -> PlacementPlan:
        if threshold_min not in self._plans:
            self._plans[threshold_min] = greedy_max_coverage(
                graph=self.dataset.graph,
                existing_sources=self.hospital_nodes,
                node_pop=self.dataset.node_pop,
                node_ward_name=self.node_ward_name,
                threshold_seconds=float(threshold_min * 60),
                max_k=max_k,
                baseline=self.baseline_coverage,
            )
        return self._plans[threshold_min]

    def get_coverage(self, threshold_min: int, k: int) -> MultiSourceResult:
        if k <= 0:
            return self.baseline_coverage
        key = (threshold_min, k)
        if key not in self._coverage_cache:
            plan = self.get_plan(threshold_min)
            extra_nodes = [s.node_id for s in plan.stations[:k]]
            self._coverage_cache[key] = multi_source_dijkstra(
                self.dataset.graph,
                self.hospital_nodes + extra_nodes,
            )
        return self._coverage_cache[key]

    def overview(self, k: int = 0, threshold_min: int = 10) -> dict[str, Any]:
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)
        threshold_s = float(threshold_min * 60)

        active_stations = plan.stations[:k_clamped]
        newly_covered = active_stations[-1].cumulative_newly_covered if active_stations else 0.0
        covered_pop = plan.baseline_covered_population + newly_covered
        covered_pct = (
            covered_pop / plan.total_population * 100.0 if plan.total_population > 0 else 0.0
        )

        # Heatmap points: [lat, lon, travel_time_minutes]
        heatmap_points: list[list[float]] = []
        for nid in self.heatmap_nodes:
            lat, lon = self.dataset.graph.nodes[nid]
            t_sec = cov.dist.get(nid, 3600.0)
            t_min = min(35.0, round(t_sec / 60.0, 2))
            heatmap_points.append([round(lat, 5), round(lon, 5), t_min])

        # Compute underserved ward summary
        ward_stats: dict[str, dict[str, float]] = {}
        for nid, pop in self.dataset.node_pop.items():
            w = self.dataset.node_ward[nid]
            st = ward_stats.setdefault(
                w.name, {"total_pop": 0.0, "covered_pop": 0.0, "sum_time": 0.0, "count": 0.0}
            )
            st["total_pop"] += pop
            t_sec = cov.dist.get(nid, 3600.0)
            if t_sec <= threshold_s:
                st["covered_pop"] += pop
            st["sum_time"] += t_sec
            st["count"] += 1.0

        underserved_wards = []
        for wname, st in ward_stats.items():
            tot = st["total_pop"]
            uncovered = tot - st["covered_pop"]
            avg_min = (st["sum_time"] / st["count"]) / 60.0 if st["count"] > 0 else 0.0
            cov_w_pct = (st["covered_pop"] / tot * 100.0) if tot > 0 else 0.0
            underserved_wards.append(
                {
                    "ward": wname,
                    "total_population": round(tot),
                    "uncovered_population": round(uncovered),
                    "coverage_pct": round(cov_w_pct, 1),
                    "avg_response_min": round(avg_min, 1),
                }
            )
        underserved_wards.sort(key=lambda x: x["uncovered_population"], reverse=True)

        if k_clamped > 0:
            wow_headline = (
                f"Adding {k_clamped} station{'s' if k_clamped > 1 else ''} brings "
                f"{_format_indian_population(newly_covered)} people inside the "
                f"{threshold_min}-minute golden window"
            )
        else:
            uncovered_total = plan.total_population - plan.baseline_covered_population
            wow_headline = (
                f"{_format_indian_population(uncovered_total)} people are currently outside "
                f"the {threshold_min}-minute ambulance window — slide to add stations"
            )

        return {
            "city": self.dataset.city_name,
            "data_source": getattr(self.dataset, "data_source", "osmnx"),
            "center": list(self.dataset.center),
            "graph_stats": {
                "nodes": len(self.dataset.graph.nodes),
                "edges": sum(len(e) for e in self.dataset.graph.adj.values()),
                "hospitals": len(self.dataset.hospitals),
            },
            "threshold_min": threshold_min,
            "k": k_clamped,
            "max_k": len(plan.stations),
            "wow_headline": wow_headline,
            "metrics": {
                "total_population": round(plan.total_population),
                "baseline_covered_pop": round(plan.baseline_covered_population),
                "baseline_coverage_pct": round(plan.baseline_coverage_pct, 1),
                "newly_covered_pop": round(newly_covered),
                "newly_covered_formatted": _format_indian_population(newly_covered),
                "total_covered_pop": round(covered_pop),
                "total_coverage_pct": round(covered_pct, 1),
            },
            "hospitals": [
                {
                    "id": h.id,
                    "name": h.name,
                    "lat": h.lat,
                    "lon": h.lon,
                }
                for h in self.dataset.hospitals
            ],
            "placed_stations": [
                {
                    "rank": s.rank,
                    "lat": s.lat,
                    "lon": s.lon,
                    "ward": s.ward_name,
                    "newly_covered_pop": round(s.newly_covered_population),
                    "newly_covered_formatted": _format_indian_population(
                        s.newly_covered_population
                    ),
                    "cumulative_covered_formatted": _format_indian_population(
                        s.cumulative_newly_covered
                    ),
                    "coverage_pct_after": round(s.coverage_pct_after, 1),
                }
                for s in active_stations
            ],
            "underserved_wards": underserved_wards[:8],
            "heatmap": heatmap_points,
        }

    def route(
        self,
        lat: float,
        lon: float,
        k: int = 0,
        threshold_min: int = 10,
        algo: Literal["astar", "dijkstra"] = "astar",
    ) -> dict[str, Any]:
        target_node = self.dataset.graph.nearest_node(lat, lon)
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)

        if target_node not in cov.nearest_source:
            raise HTTPException(status_code=404, detail="No reachable hospital or station found")

        source_node = cov.nearest_source[target_node]
        base_time_s = self.baseline_coverage.dist.get(target_node, math.inf)

        # Run explicit A* and Dijkstra to report exact path and explored-node comparison
        res_astar = astar(self.dataset.graph, source_node, target_node)
        res_dijk = dijkstra(self.dataset.graph, source_node, target_node)
        chosen = res_astar if algo == "astar" else res_dijk

        if source_node in self.hospital_by_node:
            src_name = self.hospital_by_node[source_node].name
            src_type = "hospital"
        else:
            matched = next((s for s in plan.stations[:k_clamped] if s.node_id == source_node), None)
            src_name = f"New Station #{matched.rank} ({matched.ward_name})" if matched else "New Station"
            src_type = "new_station"

        t_lat, t_lon = self.dataset.graph.nodes[target_node]
        path_coords = [
            [round(self.dataset.graph.nodes[n][0], 6), round(self.dataset.graph.nodes[n][1], 6)]
            for n in chosen.path
        ]

        travel_min = round(chosen.cost_seconds / 60.0, 2)
        baseline_min = round(base_time_s / 60.0, 2) if not math.isinf(base_time_s) else None
        saved_min = (
            round(max(0.0, (base_time_s - chosen.cost_seconds) / 60.0), 2)
            if baseline_min is not None
            else 0.0
        )

        return {
            "clicked": {"lat": lat, "lon": lon},
            "snapped": {"lat": t_lat, "lon": t_lon, "node_id": target_node},
            "ward": self.node_ward_name.get(target_node, "Unknown"),
            "source": {"name": src_name, "type": src_type, "node_id": source_node},
            "algorithm": algo,
            "travel_time_min": travel_min,
            "baseline_time_min": baseline_min,
            "time_saved_min": saved_min,
            "astar_nodes_explored": res_astar.nodes_explored,
            "dijkstra_nodes_explored": res_dijk.nodes_explored,
            "path_coords": path_coords,
        }


_service: CityService | None = None


def get_service() -> CityService:
    global _service
    if _service is None:
        _service = CityService()
    return _service


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_service()
    yield


app = FastAPI(
    title="Golden Hour — Ambulance Coverage & Station Placement",
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = WEB_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Dashboard HTML not found")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/overview")
def api_overview(
    k: int = Query(0, ge=0, le=10),
    threshold: int = Query(10, ge=5, le=30),
) -> dict[str, Any]:
    return get_service().overview(k=k, threshold_min=threshold)


@app.get("/api/route")
def api_route(
    lat: float = Query(...),
    lon: float = Query(...),
    k: int = Query(0, ge=0, le=10),
    threshold: int = Query(10, ge=5, le=30),
    algo: Literal["astar", "dijkstra"] = Query("astar"),
) -> dict[str, Any]:
    return get_service().route(lat=lat, lon=lon, k=k, threshold_min=threshold, algo=algo)
