"""FastAPI backend implementing GoldenHour AI v1 API contracts and dashboard serving."""

from __future__ import annotations

import json
import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from scripts.benchmark_algorithms import BENCHMARK_FILE, run_benchmark
from src.algorithms.analytics import (
    compute_hospital_catchments,
    compute_population_stats,
    compute_ward_metrics,
    travel_time_band,
)
from src.algorithms.multi_source import MultiSourceResult, multi_source_dijkstra
from src.algorithms.shortest_path import astar, dijkstra
from src.algorithms.station_placement import PlacementPlan, greedy_max_coverage
from src.data.city_loader import CACHE_DIR, CityDataset, load_bengaluru_dataset

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


class APIError(Exception):
    """Structured API error matching docs/06_api_contracts.md."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class RouteRequest(BaseModel):
    lat: float
    lon: float
    algorithm: Literal["astar", "dijkstra"] = "astar"
    k: int = Field(0, ge=0, le=10)
    threshold_min: int = 20


class OptimizeRequest(BaseModel):
    threshold_min: int = 20
    k: int = Field(3, ge=0, le=10)
    candidate_strategy: str = "underserved_population"
    min_candidate_spacing_m: float = Field(1000.0, ge=0.0, le=10000.0)


def _format_indian_population(pop: float) -> str:
    if pop >= 10_000_000:
        return f"{pop / 10_000_000:.2f} crore"
    if pop >= 100_000:
        return f"{pop / 100_000:.2f} lakh"
    if pop >= 1_000:
        return f"{pop / 1_000:.1f}k"
    return f"{int(round(pop))}"


def _validate_threshold(threshold_min: int) -> None:
    if threshold_min < 1 or threshold_min > 60:
        raise APIError(
            status_code=400,
            code="INVALID_THRESHOLD",
            message="threshold_min must be between 1 and 60",
            details={"threshold_min": threshold_min},
        )


class CityService:
    """Holds loaded city graph, cached multi-source coverage maps, and greedy placement plans."""

    def __init__(self, dataset: CityDataset | None = None) -> None:
        self.dataset = dataset or load_bengaluru_dataset()
        self.hospital_nodes = [h.node_id for h in self.dataset.hospitals]
        self.hospital_by_node = {h.node_id: h for h in self.dataset.hospitals}
        self.node_ward_name = {nid: w.name for nid, w in self.dataset.node_ward.items()}

        # Baseline multi-source Dijkstra from all existing hospitals
        self.baseline_coverage = multi_source_dijkstra(self.dataset.graph, self.hospital_nodes)
        self.heatmap_nodes = self._sample_heatmap_nodes(max_points=2600)

        self._plans: dict[tuple[int, str, float], PlacementPlan] = {}
        self._coverage_cache: dict[tuple[int, int, str, float], MultiSourceResult] = {}

    def _sample_heatmap_nodes(self, max_points: int = 2600) -> list[int]:
        nids = list(self.dataset.graph.nodes.keys())
        if len(nids) <= max_points:
            return nids
        step = max(1, len(nids) // max_points)
        return nids[::step][:max_points]

    def get_plan(
        self,
        threshold_min: int,
        max_k: int = 10,
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> PlacementPlan:
        key = (threshold_min, candidate_strategy, min_candidate_spacing_m)
        cached = self._plans.get(key)
        if cached is None or len(cached.stations) < max_k:
            self._plans[key] = greedy_max_coverage(
                graph=self.dataset.graph,
                existing_sources=self.hospital_nodes,
                node_pop=self.dataset.node_pop,
                node_ward_name=self.node_ward_name,
                threshold_seconds=float(threshold_min * 60),
                max_k=max(max_k, 10),
                baseline=self.baseline_coverage,
                min_candidate_spacing_m=min_candidate_spacing_m,
                candidate_strategy=candidate_strategy,
            )
        return self._plans[key]

    def get_coverage(
        self,
        threshold_min: int,
        k: int,
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> MultiSourceResult:
        if k <= 0:
            return self.baseline_coverage
        key = (threshold_min, k, candidate_strategy, min_candidate_spacing_m)
        if key not in self._coverage_cache:
            plan = self.get_plan(
                threshold_min=threshold_min,
                max_k=max(k, 10),
                candidate_strategy=candidate_strategy,
                min_candidate_spacing_m=min_candidate_spacing_m,
            )
            extra_nodes = [s.node_id for s in plan.stations[:k]]
            self._coverage_cache[key] = multi_source_dijkstra(
                self.dataset.graph,
                self.hospital_nodes + extra_nodes,
            )
        return self._coverage_cache[key]

    def meta(self) -> dict[str, Any]:
        return {
            "city": self.dataset.city_name,
            "data_source": getattr(self.dataset, "data_source", "osmnx"),
            "center": list(self.dataset.center),
            "thresholds_min": [10, 15, 20, 30],
            "default_threshold_min": 20,
            "max_k": 8,
            "graph_stats": {
                "nodes": len(self.dataset.graph.nodes),
                "edges": sum(len(e) for e in self.dataset.graph.adj.values()),
                "hospitals": len(self.dataset.hospitals),
                "wards": len({w.id for w in self.dataset.node_ward.values()}),
            },
        }

    def overview_v1(self, threshold_min: int = 20, k: int = 0) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)
        stats = compute_population_stats(self.dataset.node_pop, cov, float(threshold_min))
        base_stats = compute_population_stats(
            self.dataset.node_pop, self.baseline_coverage, float(threshold_min)
        )
        curve = self.optimization_curve(threshold_min=threshold_min, max_k=8)

        active = plan.stations[:k_clamped]
        newly_covered = active[-1].cumulative_newly_covered if active else 0.0
        if k_clamped > 0:
            wow_headline = (
                f"Adding {k_clamped} station{'s' if k_clamped > 1 else ''} brings "
                f"{_format_indian_population(newly_covered)} people inside the "
                f"{threshold_min}-minute golden window"
            )
        else:
            wow_headline = (
                f"{_format_indian_population(base_stats['population_uncovered'])} people are currently "
                f"outside the {threshold_min}-minute window — slide k to site new stations"
            )

        return {
            "city": self.dataset.city_name,
            "data_source": getattr(self.dataset, "data_source", "osmnx"),
            "threshold_min": threshold_min,
            "k": k_clamped,
            "max_k": min(8, len(plan.stations)),
            "population_total": stats["population_total"],
            "population_covered": stats["population_covered"],
            "population_covered_pct": stats["population_covered_pct"],
            "population_uncovered": stats["population_uncovered"],
            "weighted_mean_time_min": stats["weighted_mean_time_min"],
            "weighted_median_time_min": stats["weighted_median_time_min"],
            "weighted_p90_time_min": stats["weighted_p90_time_min"],
            "baseline_covered_pct": base_stats["population_covered_pct"],
            "newly_covered_population": round(newly_covered),
            "newly_covered_formatted": _format_indian_population(newly_covered),
            "wow_headline": wow_headline,
            "bands": stats["bands"],
            "histogram": stats["histogram"],
            "optimization_curve": curve["points"],
        }

    def coverage_cells(self, threshold_min: int = 20, k: int = 0) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)

        cells: list[dict[str, Any]] = []
        for nid in self.heatmap_nodes:
            lat, lon = self.dataset.graph.nodes[nid]
            t_sec = cov.dist.get(nid, 3600.0)
            t_min = round(min(45.0, t_sec / 60.0), 2)
            src_node = cov.nearest_source.get(nid)
            hosp = self.hospital_by_node.get(src_node) if src_node is not None else None
            cells.append(
                {
                    "node_id": nid,
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "travel_time_min": t_min,
                    "band": travel_time_band(t_min),
                    "population": round(self.dataset.node_pop.get(nid, 0.0)),
                    "ward": self.node_ward_name.get(nid, "Unknown"),
                    "nearest_hospital_id": hosp.id if hosp else f"STATION_{src_node}",
                }
            )

        return {
            "threshold_min": threshold_min,
            "k": k_clamped,
            "cells": cells,
            "hospitals": [
                {"id": h.id, "name": h.name, "lat": h.lat, "lon": h.lon}
                for h in self.dataset.hospitals
            ],
            "placed_stations": [
                {
                    "rank": s.rank,
                    "candidate_id": s.candidate_id,
                    "lat": s.lat,
                    "lon": s.lon,
                    "ward": s.ward_name,
                    "marginal_population_gain": round(s.newly_covered_population),
                    "beneficiary_wards": s.beneficiary_wards,
                }
                for s in plan.stations[:k_clamped]
            ],
        }

    def wards(self, threshold_min: int = 20, k: int = 0) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)
        rows = compute_ward_metrics(self.dataset, cov, float(threshold_min))
        return {"threshold_min": threshold_min, "k": k_clamped, "wards": rows}

    def hospitals(self, threshold_min: int = 20) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        rows = compute_hospital_catchments(self.dataset, self.baseline_coverage, float(threshold_min))
        return {
            "threshold_min": threshold_min,
            "note": (
                "Catchment represents population whose fastest road route leads to each hospital. "
                "Do not infer hospital capacity or overload without bed/ED occupancy data."
            ),
            "hospitals": rows,
        }

    def optimize(
        self,
        threshold_min: int = 20,
        k: int = 3,
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(
            threshold_min=threshold_min,
            max_k=max(k, 8),
            candidate_strategy=candidate_strategy,
            min_candidate_spacing_m=min_candidate_spacing_m,
        )
        k_clamped = max(0, min(k, len(plan.stations)))
        active = plan.stations[:k_clamped]
        newly_covered = round(active[-1].cumulative_newly_covered) if active else 0
        baseline_cov_pop = round(plan.baseline_covered_population)
        final_cov_pop = baseline_cov_pop + newly_covered
        total_pop = max(1.0, plan.total_population)
        pct_after = round(final_cov_pop / total_pop * 100.0, 2)

        base_stats = compute_population_stats(
            self.dataset.node_pop, self.baseline_coverage, float(threshold_min)
        )
        after_cov = self.get_coverage(
            threshold_min, k_clamped, candidate_strategy, min_candidate_spacing_m
        )
        after_stats = compute_population_stats(
            self.dataset.node_pop, after_cov, float(threshold_min)
        )

        # Compute before/after ward improvement for top-improved wards
        wards_before = {
            w["ward"]: w for w in compute_ward_metrics(self.dataset, self.baseline_coverage, float(threshold_min))
        }
        wards_after = {
            w["ward"]: w for w in compute_ward_metrics(self.dataset, after_cov, float(threshold_min))
        }
        ward_improvements = []
        for wname, wa in wards_after.items():
            wb = wards_before.get(wname)
            if wb:
                gain_pp = round(wa["coverage_pct"] - wb["coverage_pct"], 1)
                time_drop = round(wb["avg_response_min"] - wa["avg_response_min"], 1)
                ward_improvements.append(
                    {
                        "ward": wname,
                        "coverage_before_pct": wb["coverage_pct"],
                        "coverage_after_pct": wa["coverage_pct"],
                        "gain_pp": gain_pp,
                        "mean_before_min": wb["avg_response_min"],
                        "mean_after_min": wa["avg_response_min"],
                        "time_saved_min": time_drop,
                    }
                )
        ward_improvements.sort(key=lambda x: x["gain_pp"], reverse=True)

        if k_clamped > 0:
            wow_headline = (
                f"Adding {k_clamped} station{'s' if k_clamped > 1 else ''} brings "
                f"{_format_indian_population(newly_covered)} people inside the "
                f"{threshold_min}-minute golden window"
            )
        else:
            wow_headline = f"Baseline coverage at {threshold_min} min is {round(plan.baseline_coverage_pct, 2)}%"

        return {
            "threshold_min": threshold_min,
            "k": k_clamped,
            "baseline_covered_population": baseline_cov_pop,
            "final_covered_population": final_cov_pop,
            "newly_covered_population": newly_covered,
            "newly_covered_formatted": _format_indian_population(newly_covered),
            "coverage_pct_before": round(plan.baseline_coverage_pct, 2),
            "coverage_pct_after": pct_after,
            "mean_time_before_min": base_stats["weighted_mean_time_min"],
            "mean_time_after_min": after_stats["weighted_mean_time_min"],
            "p90_time_before_min": base_stats["weighted_p90_time_min"],
            "p90_time_after_min": after_stats["weighted_p90_time_min"],
            "wow_headline": wow_headline,
            "top_improved_wards": ward_improvements[:6],
            "sites": [
                {
                    "rank": s.rank,
                    "candidate_id": s.candidate_id,
                    "lat": round(s.lat, 5),
                    "lon": round(s.lon, 5),
                    "ward": s.ward_name,
                    "marginal_population_gain": round(s.newly_covered_population),
                    "marginal_formatted": _format_indian_population(s.newly_covered_population),
                    "cumulative_population_gain": round(s.cumulative_newly_covered),
                    "coverage_pct_after": round(s.coverage_pct_after, 2),
                    "beneficiary_wards": s.beneficiary_wards,
                }
                for s in active
            ],
        }

    def optimization_curve(self, threshold_min: int = 20, max_k: int = 10) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min, max_k=max_k)
        points = [
            {
                "k": 0,
                "covered_population": round(plan.baseline_covered_population),
                "newly_covered_population": 0,
                "coverage_pct": round(plan.baseline_coverage_pct, 2),
            }
        ]
        for s in plan.stations[:max_k]:
            points.append(
                {
                    "k": s.rank,
                    "covered_population": round(
                        plan.baseline_covered_population + s.cumulative_newly_covered
                    ),
                    "newly_covered_population": round(s.cumulative_newly_covered),
                    "coverage_pct": round(s.coverage_pct_after, 2),
                }
            )
        return {"threshold_min": threshold_min, "points": points}

    def route_v1(
        self,
        lat: float,
        lon: float,
        algorithm: Literal["astar", "dijkstra"] = "astar",
        k: int = 0,
        threshold_min: int = 20,
    ) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        target_node = self.dataset.graph.nearest_node(lat, lon)
        plan = self.get_plan(threshold_min)
        k_clamped = max(0, min(k, len(plan.stations)))
        cov = self.get_coverage(threshold_min, k_clamped)

        if target_node not in cov.nearest_source:
            raise APIError(
                status_code=404,
                code="NO_ROUTE",
                message="No reachable hospital or station found from the selected coordinate",
                details={"lat": lat, "lon": lon},
            )

        source_node = cov.nearest_source[target_node]
        base_time_s = self.baseline_coverage.dist.get(target_node, math.inf)

        res_astar = astar(self.dataset.graph, source_node, target_node)
        res_dijk = dijkstra(self.dataset.graph, source_node, target_node)
        chosen = res_astar if algorithm == "astar" else res_dijk

        if source_node in self.hospital_by_node:
            hosp = self.hospital_by_node[source_node]
            src_id = hosp.id
            src_name = hosp.name
            src_type = "hospital"
        else:
            matched = next((s for s in plan.stations[:k_clamped] if s.node_id == source_node), None)
            src_id = matched.candidate_id if matched else f"C_{source_node}"
            src_name = f"New Station #{matched.rank} ({matched.ward_name})" if matched else "New Station"
            src_type = "new_station"

        t_lat, t_lon = self.dataset.graph.nodes[target_node]
        # GeoJSON LineString uses [lon, lat], plus return path_coords [lat, lon] for Leaflet convenience
        geojson_coords = [
            [round(self.dataset.graph.nodes[n][1], 6), round(self.dataset.graph.nodes[n][0], 6)]
            for n in chosen.path
        ]
        leaflet_coords = [[c[1], c[0]] for c in geojson_coords]

        travel_min = round(chosen.cost_seconds / 60.0, 2)
        baseline_min = round(base_time_s / 60.0, 2) if not math.isinf(base_time_s) else None
        saved_min = (
            round(max(0.0, (base_time_s - chosen.cost_seconds) / 60.0), 2)
            if baseline_min is not None
            else 0.0
        )

        return {
            "snapped_node": target_node,
            "snapped_lat": round(t_lat, 6),
            "snapped_lon": round(t_lon, 6),
            "ward": self.node_ward_name.get(target_node, "Unknown"),
            "cell_population": round(self.dataset.node_pop.get(target_node, 0.0)),
            "nearest_hospital_id": src_id,
            "nearest_hospital_name": src_name,
            "source_type": src_type,
            "algorithm": algorithm,
            "distance_m": round(chosen.distance_m, 1),
            "travel_time_s": round(chosen.cost_seconds, 2),
            "travel_time_min": travel_min,
            "baseline_time_min": baseline_min,
            "time_saved_min": saved_min,
            "path_node_ids": chosen.path,
            "geometry": {"type": "LineString", "coordinates": geojson_coords},
            "path_coords": leaflet_coords,
            "nodes_expanded": chosen.nodes_explored,
            "edges_relaxed": chosen.edges_relaxed,
            "runtime_ms": round(chosen.runtime_ms, 3),
            "comparison": {
                "astar_nodes": res_astar.nodes_explored,
                "dijkstra_nodes": res_dijk.nodes_explored,
                "astar_edges": res_astar.edges_relaxed,
                "dijkstra_edges": res_dijk.edges_relaxed,
                "astar_ms": round(res_astar.runtime_ms, 3),
                "dijkstra_ms": round(res_dijk.runtime_ms, 3),
            },
        }

    def latest_benchmark(self, force_run: bool = False) -> dict[str, Any]:
        if not force_run and BENCHMARK_FILE.exists():
            return json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))
        summary = run_benchmark(self.dataset.graph, num_queries=30, seed=42)
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        BENCHMARK_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary

    # Legacy helpers for backward compatibility
    def overview(self, k: int = 0, threshold_min: int = 10) -> dict[str, Any]:
        ov = self.overview_v1(threshold_min=threshold_min, k=k)
        opt = self.optimize(threshold_min=threshold_min, k=k)
        cells = self.coverage_cells(threshold_min=threshold_min, k=k)
        wards = self.wards(threshold_min=threshold_min, k=k)["wards"]
        return {
            "city": ov["city"],
            "data_source": ov["data_source"],
            "center": list(self.dataset.center),
            "graph_stats": self.meta()["graph_stats"],
            "threshold_min": threshold_min,
            "k": ov["k"],
            "max_k": ov["max_k"],
            "wow_headline": ov["wow_headline"],
            "metrics": {
                "total_population": ov["population_total"],
                "baseline_covered_pop": opt["baseline_covered_population"],
                "baseline_coverage_pct": opt["coverage_pct_before"],
                "newly_covered_pop": opt["newly_covered_population"],
                "newly_covered_formatted": opt["newly_covered_formatted"],
                "total_covered_pop": opt["final_covered_population"],
                "total_coverage_pct": opt["coverage_pct_after"],
            },
            "hospitals": cells["hospitals"],
            "placed_stations": opt["sites"],
            "underserved_wards": wards[:8],
            "heatmap": [[c["lat"], c["lon"], c["travel_time_min"]] for c in cells["cells"]],
        }

    def route(
        self,
        lat: float,
        lon: float,
        k: int = 0,
        threshold_min: int = 10,
        algo: Literal["astar", "dijkstra"] = "astar",
    ) -> dict[str, Any]:
        rv1 = self.route_v1(lat=lat, lon=lon, algorithm=algo, k=k, threshold_min=threshold_min)
        return {
            "clicked": {"lat": lat, "lon": lon},
            "snapped": {"lat": rv1["snapped_lat"], "lon": rv1["snapped_lon"], "node_id": rv1["snapped_node"]},
            "ward": rv1["ward"],
            "source": {
                "name": rv1["nearest_hospital_name"],
                "type": rv1["source_type"],
                "node_id": rv1["path_node_ids"][0] if rv1["path_node_ids"] else None,
            },
            "algorithm": algo,
            "travel_time_min": rv1["travel_time_min"],
            "baseline_time_min": rv1["baseline_time_min"],
            "time_saved_min": rv1["time_saved_min"],
            "astar_nodes_explored": rv1["comparison"]["astar_nodes"],
            "dijkstra_nodes_explored": rv1["comparison"]["dijkstra_nodes"],
            "path_coords": rv1["path_coords"],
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
    title="GoldenHour AI — Ambulance Coverage & Station Placement",
    lifespan=lifespan,
)


@app.exception_handler(APIError)
async def api_error_handler(_: Request, exc: APIError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = WEB_DIR / "index.html"
    if not html_path.exists():
        raise APIError(404, "NOT_FOUND", "Dashboard HTML not found")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


# --- Versioned v1 API Endpoints (docs/06_api_contracts.md) ---

@app.get("/api/v1/meta")
def v1_meta() -> dict[str, Any]:
    return get_service().meta()


@app.get("/api/v1/overview")
def v1_overview(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
) -> dict[str, Any]:
    return get_service().overview_v1(threshold_min=threshold_min, k=k)


@app.post("/api/v1/route")
def v1_route(payload: RouteRequest) -> dict[str, Any]:
    return get_service().route_v1(
        lat=payload.lat,
        lon=payload.lon,
        algorithm=payload.algorithm,
        k=payload.k,
        threshold_min=payload.threshold_min,
    )


@app.get("/api/v1/coverage/cells")
def v1_coverage_cells(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
) -> dict[str, Any]:
    return get_service().coverage_cells(threshold_min=threshold_min, k=k)


@app.get("/api/v1/wards")
def v1_wards(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
) -> dict[str, Any]:
    return get_service().wards(threshold_min=threshold_min, k=k)


@app.get("/api/v1/hospitals")
def v1_hospitals(threshold_min: int = Query(20)) -> dict[str, Any]:
    return get_service().hospitals(threshold_min=threshold_min)


@app.post("/api/v1/optimize")
def v1_optimize(payload: OptimizeRequest) -> dict[str, Any]:
    return get_service().optimize(
        threshold_min=payload.threshold_min,
        k=payload.k,
        candidate_strategy=payload.candidate_strategy,
        min_candidate_spacing_m=payload.min_candidate_spacing_m,
    )


@app.get("/api/v1/optimization/curve")
def v1_optimization_curve(
    threshold_min: int = Query(20),
    max_k: int = Query(10, ge=1, le=15),
) -> dict[str, Any]:
    return get_service().optimization_curve(threshold_min=threshold_min, max_k=max_k)


@app.get("/api/v1/benchmarks/latest")
def v1_benchmarks_latest() -> dict[str, Any]:
    return get_service().latest_benchmark(force_run=False)


@app.post("/api/v1/benchmarks/run")
def v1_benchmarks_run() -> dict[str, Any]:
    return get_service().latest_benchmark(force_run=True)


# --- Legacy endpoints retained for backwards compatibility ---

@app.get("/api/overview")
def api_overview(
    k: int = Query(0, ge=0, le=10),
    threshold: int = Query(10, ge=1, le=60),
) -> dict[str, Any]:
    return get_service().overview(k=k, threshold_min=threshold)


@app.get("/api/route")
def api_route(
    lat: float = Query(...),
    lon: float = Query(...),
    k: int = Query(0, ge=0, le=10),
    threshold: int = Query(10, ge=1, le=60),
    algo: Literal["astar", "dijkstra"] = Query("astar"),
) -> dict[str, Any]:
    return get_service().route(lat=lat, lon=lon, k=k, threshold_min=threshold, algo=algo)
