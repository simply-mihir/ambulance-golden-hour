"""FastAPI backend implementing GoldenHour AI v1 API contracts and dashboard serving."""

from __future__ import annotations

import asyncio
import gzip
import json
import os
import math
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from scripts.benchmark_algorithms import BENCHMARK_FILE, run_benchmark
from src.algorithms.analytics import (
    expected_covered_fraction,
    compute_hospital_catchments,
    compute_population_stats,
    compute_ward_metrics,
    travel_time_band,
)
from src.algorithms.graph import haversine_meters
from src.algorithms.multi_source import MultiSourceResult, multi_source_dijkstra, two_nearest_dijkstra
from src.algorithms.shortest_path import astar, dijkstra
from src.algorithms.station_placement import PlacementPlan, coverage_value, greedy_max_coverage
from src.config import ROOT, load_config
from src.data.calibration import load_measured
from src.data.capability import (
    CAPABILITY_LABELS, EMERGENCIES, EVIDENCE, NON_EMERGENCY, Profile, build_profiles,
)
from src.data.city_loader import CityDataset, load_bengaluru_dataset
from src.api import precomputed

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

Mode = Literal["hospital_access", "ambulance_reach"]
Scenario = Literal["free_flow", "normal", "peak", "measured"]
Emergency = Literal["general", "trauma", "cardiac", "stroke", "obstetric", "paediatric"]
EvidenceLevel = Literal["confirmed", "tagged", "name", "probable"]
# "equity_weighted" picks sites from underserved clusters but up-weights people in wards that
# start with low coverage. It travels in the same field as the candidate strategy.
Strategy = Literal["underserved_population", "top_population_nodes", "equity_weighted", "core_underserved"]
STRATEGY_NOTES = {
    "underserved_population": "Maximise people newly covered; candidates from the biggest underserved clusters.",
    "top_population_nodes": "Maximise people newly covered; candidates are the most populous underserved nodes.",
    "equity_weighted": "Maximise equity-weighted coverage: people in low-coverage wards count more.",
    "core_underserved": "Maximise people newly covered, but only site stations inside the core radius (avoids edge-of-map artefacts).",
}
MODE_NOTES = {
    "hospital_access": "Estimated road time from each location to its nearest hospital.",
    "ambulance_reach": (
        "Estimated road time from the nearest ambulance start point (hospitals assumed as "
        "existing bases, plus proposed stations) to each location. Not a measured response time."
    ),
}


def _resolve_mode(mode: Mode | None, k: int) -> Mode:
    """Proposed stations are not hospitals, so any k > 0 view defaults to ambulance reach."""
    return mode or ("ambulance_reach" if k > 0 else "hospital_access")


def _scenarios() -> dict[str, float]:
    """Configured scenarios plus a 'measured' one when observed trips have been calibrated."""
    out = {k: float(v) for k, v in load_config()["traffic_scenarios"].items()}
    measured = load_measured(ROOT)
    if measured:
        out["measured"] = float(measured["multiplier"])
    return out


def _time_scale(scenario: str) -> float:
    scales = _scenarios()
    if scenario not in scales:
        raise APIError(
            404, "NO_CALIBRATION",
            "No measured traffic yet. Run: python -m scripts.calibrate_traffic your_trips.csv",
        )
    return scales[scenario]


def _beds(h: Any) -> int | None:
    """Bed count from the curated hospital list, or None when unknown."""
    try:
        n = int(float(str(h.beds).strip()))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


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
    lat: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False)
    lon: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False)
    algorithm: Literal["astar", "dijkstra"] = "astar"
    k: int = Field(0, ge=0, le=10)
    threshold_min: int = 20
    mode: Mode | None = None
    scenario: Scenario = "normal"
    compare: bool = False  # also run the other algorithm (slow on large graphs)


class OptimizeRequest(BaseModel):
    threshold_min: int = 20
    k: int = Field(3, ge=0, le=10)
    candidate_strategy: Strategy = "underserved_population"
    scenario: Scenario = "normal"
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


# Small hosts (512 MB) cannot keep every result in memory: GOLDENHOUR_LOW_MEMORY=1 caps the caches.
LOW_MEMORY = os.environ.get("GOLDENHOUR_LOW_MEMORY", "") not in ("", "0")


def _cap(normal: int, low: int) -> int:
    return low if LOW_MEMORY else normal


def _memo(fn):
    """Cache a read-only service method per argument set (the dataset never changes)."""
    def wrapper(self, *args, **kwargs):
        cache = self.__dict__.setdefault("_memo_cache", {})
        key = (fn.__name__, args, tuple(sorted(kwargs.items())))
        if key not in cache:
            if len(cache) >= _cap(128, 24):
                cache.pop(next(iter(cache)))
            cache[key] = fn(self, *args, **kwargs)
        return cache[key]

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


def _equity_metrics(rows: Any) -> dict[str, Any]:
    """Spread of coverage across wards of at least 5,000 people (tiny wards are too noisy)."""
    wards = sorted(
        (r for r in rows if not r.get("unassigned") and r["total_population"] >= 5000),
        key=lambda r: r["coverage_pct"],
    )
    if not wards:
        return {}
    below = [w for w in wards if w["coverage_pct"] < 80.0]
    return {
        "wards_considered": len(wards),
        "worst_ward": wards[0]["ward"],
        "worst_ward_coverage_pct": wards[0]["coverage_pct"],
        "p10_ward_coverage_pct": wards[len(wards) // 10]["coverage_pct"],
        "median_ward_coverage_pct": wards[len(wards) // 2]["coverage_pct"],
        "wards_below_80_pct": len(below),
        "people_in_wards_below_80_pct": sum(w["total_population"] for w in below),
    }


class CityService:
    """Holds loaded city graph, cached multi-source coverage maps, and greedy placement plans."""

    def __init__(self, dataset: CityDataset | None = None) -> None:
        self.dataset = dataset or load_bengaluru_dataset()
        # Optional capacity filter: hospitals with a known bed count below the minimum are not
        # treated as emergency destinations or ambulance bases. Unknown counts are kept.
        cap_cfg = load_config()["capability"]
        curated = cap_cfg.get("curated_csv") or ""
        self.profiles: dict[str, Profile] = build_profiles(
            self.dataset.hospitals, ROOT / cap_cfg["osm_tags_csv"] if cap_cfg.get("osm_tags_csv") else None,
            ROOT / curated if curated else None,
        )
        self.excluded_facilities: list[Any] = []
        if cap_cfg.get("exclude_non_emergency", True):
            # Labs, dental, eye and similar clinics cannot receive an emergency patient: not ambulance bases or destinations.
            self.excluded_facilities = [h for h in self.dataset.hospitals if self.profiles[h.id].facility_class in NON_EMERGENCY]
            self.dataset.hospitals = [h for h in self.dataset.hospitals if self.profiles[h.id].facility_class not in NON_EMERGENCY]
        min_beds = int(load_config()["hospitals"].get("min_beds", 0))
        if min_beds > 0:
            self.dataset.hospitals = [h for h in self.dataset.hospitals if (_beds(h) or min_beds) >= min_beds]
        self.hospital_nodes = [h.node_id for h in self.dataset.hospitals]
        self.hospital_by_node = {h.node_id: h for h in self.dataset.hospitals}
        self.node_ward_name = {nid: w.name for nid, w in self.dataset.node_ward.items()}

        # location -> hospital runs on the reversed graph; base -> location runs forward.
        self.access_coverage = multi_source_dijkstra(
            self.dataset.graph, self.hospital_nodes, reverse=True
        )
        self.reach_coverage = multi_source_dijkstra(self.dataset.graph, self.hospital_nodes)
        self.heatmap_nodes = self._sample_heatmap_nodes(max_points=2600)

        self._lock = threading.RLock()
        self._plans: dict[tuple[int, str, float, str], PlacementPlan] = {}
        self._coverage_cache: dict[tuple[int, ...], MultiSourceResult] = {}

    def _sample_heatmap_nodes(self, max_points: int = 2600) -> list[int]:
        nids = [n for n in self.dataset.graph.nodes if self.dataset.node_pop.get(n, 0.0) > 0]
        if len(nids) <= max_points:
            return nids
        return nids[:: math.ceil(len(nids) / max_points)]

    def get_plan(
        self,
        threshold_min: int,
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
        scenario: str = "normal",
    ) -> PlacementPlan:
        key = (threshold_min, candidate_strategy, min_candidate_spacing_m, scenario)
        equity = candidate_strategy == "equity_weighted"
        core = candidate_strategy == "core_underserved"
        generation = "underserved_population" if (equity or core) else candidate_strategy
        with self._lock:  # concurrent requests wait for one build instead of repeating it
            if key not in self._plans:
                if len(self._plans) >= 64:
                    self._plans.pop(next(iter(self._plans)))
                self._plans[key] = greedy_max_coverage(
                    graph=self.dataset.graph,
                    existing_sources=self.hospital_nodes,
                    node_pop=self.dataset.node_pop,
                    node_ward_name=self.node_ward_name,
                    # A slower scenario is equivalent to a proportionally shorter free-flow budget.
                    threshold_seconds=threshold_min * 60.0 / _time_scale(scenario),
                    max_k=10,
                    baseline=self.reach_coverage,
                    min_candidate_spacing_m=min_candidate_spacing_m,
                    candidate_strategy=generation,
                    max_candidates=load_config()["optimization"]["max_candidates"],
                    node_multiplier=self._equity_multiplier(threshold_min, scenario) if equity else None,
                    objective="equity" if equity else "population",
                    candidate_region=self._core_nodes() if core else None,
                )
        return self._plans[key]

    def _two_nearest(self, extra: tuple[int, ...], limit_seconds: float) -> tuple[dict[int, float], dict[int, float]]:
        """Nearest and second-nearest base times, searched only out to the travel limit.

        Coverage only asks "within the limit?", so stopping there is exact. The hospital-only
        search is the slow part and is cached per limit (and warmed at startup). New stations are
        merged in afterwards: each station's own bounded reach ball is small, and the two smallest of
        (hospital nearest, hospital second, station times) are the two nearest of the union.
        """
        cache = self.__dict__.setdefault("_two_cache", {})
        limit = math.ceil(limit_seconds)
        base_key = ("base", limit)
        with self._lock:
            if base_key not in cache:
                if LOW_MEMORY:  # each base entry is two large dicts; keep only the latest
                    for k in [k for k in cache if k[0] == "base"]:
                        cache.pop(k)
                cache[base_key] = two_nearest_dijkstra(
                    self.dataset.graph, self.hospital_nodes, max_time_seconds=float(limit)
                )
        first, second = cache[base_key]
        stations = [n for n in dict.fromkeys(extra) if n not in set(self.hospital_nodes)]
        if not stations:
            return first, second
        first, second = dict(first), dict(second)
        for n in stations:
            ball_key = ("ball", n, limit)
            if ball_key not in cache:
                if len(cache) >= 400:
                    cache.pop(next(k for k in cache if k[0] == "ball"))
                cache[ball_key] = multi_source_dijkstra(self.dataset.graph, [n], max_time_seconds=float(limit)).dist
            for v, d in cache[ball_key].items():
                cur = first.get(v, math.inf)
                if d < cur:
                    if cur < math.inf:
                        second[v] = cur
                    first[v] = d
                elif d < second.get(v, math.inf):
                    second[v] = d
        return first, second

    def _core_population(self) -> dict[int, float]:
        if not hasattr(self, "_core_pop"):
            core = self._core_nodes()
            self._core_pop = {n: p for n, p in self.dataset.node_pop.items() if n in core}
        return self._core_pop

    def _core_nodes(self) -> set[int]:
        """Road nodes within optimization.core_radius_m of the city centre."""
        if not hasattr(self, "_core"):
            radius = float(load_config()["optimization"]["core_radius_m"])
            lat0, lon0 = self.dataset.center
            self._core = {
                n for n, (la, lo) in self.dataset.graph.nodes.items() if haversine_meters(lat0, lon0, la, lo) <= radius
            }
        return self._core

    def _equity_multiplier(self, threshold_min: int, scenario: str) -> dict[int, float]:
        """1 + lambda * (1 - baseline ward coverage): people in poorly covered wards weigh more."""
        lam = float(load_config()["optimization"]["equity_lambda"])
        rows = compute_ward_metrics(
            self.dataset, self.reach_coverage, float(threshold_min), _time_scale(scenario)
        )
        cov = {r["ward_id"]: r["coverage_pct"] / 100.0 for r in rows}
        return {
            nid: 1.0 + lam * (1.0 - cov.get(w.id, 1.0)) for nid, w in self.dataset.node_ward.items()
        }

    @staticmethod
    def _sites(plan: PlacementPlan, k: int) -> list[Any]:
        """The k recommended stations (greedy plus swap refinement), best contribution first."""
        return plan.select(k).stations if k > 0 else []

    def get_coverage(self, stations: list[Any], mode: Mode) -> MultiSourceResult:
        if mode == "hospital_access":
            return self.access_coverage
        if not stations:
            return self.reach_coverage
        extra = tuple(s.node_id for s in stations)
        if extra not in self._coverage_cache:
            if len(self._coverage_cache) >= _cap(64, 2):
                self._coverage_cache.pop(next(iter(self._coverage_cache)))
            self._coverage_cache[extra] = multi_source_dijkstra(
                self.dataset.graph, self.hospital_nodes + list(extra)
            )
        return self._coverage_cache[extra]

    def _select(
        self,
        threshold_min: int,
        k: int,
        mode: Mode | None,
        scenario: str,
        candidate_strategy: str,
        spacing: float,
    ) -> tuple[PlacementPlan, int, Mode, MultiSourceResult]:
        """Resolve one consistent (plan, k, mode, coverage) view for a request."""
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min, candidate_strategy, spacing, scenario)
        k = max(0, min(k, len(plan.stations)))
        mode = _resolve_mode(mode, k)
        if mode == "hospital_access":
            k = 0  # proposed ambulance stations never count as hospitals
        return plan, k, mode, self.get_coverage(self._sites(plan, k), mode)

    # --- Emergency capability: can this hospital treat this emergency? ---

    def _check_evidence(self, level: str) -> str:
        if level not in EVIDENCE:
            raise APIError(422, "INVALID_EVIDENCE", f"min_evidence must be one of {list(EVIDENCE)}")
        return level

    def _capable_nodes(self, emergency: str, level: str) -> list[int]:
        return sorted({h.node_id for h in self.dataset.hospitals if self.profiles[h.id].can_treat(emergency, level)})

    def _capable_dist(self, nodes: tuple[int, ...], limit: int) -> dict[int, float]:
        cache = self.__dict__.setdefault("_cap_cache", {})
        key = (nodes, limit)
        if key not in cache:
            if len(cache) >= _cap(64, 3):
                cache.pop(next(iter(cache)))
            cache[key] = (
                multi_source_dijkstra(self.dataset.graph, list(nodes), max_time_seconds=float(limit), reverse=True).dist
                if nodes else {}
            )
        return cache[key]

    @_memo
    def capability_coverage(self, threshold_min: int = 10, scenario: str = "normal", min_evidence: str = "probable") -> dict[str, Any]:
        """Share of people within the target of a hospital that can treat each emergency type."""
        _validate_threshold(threshold_min)
        level = self._check_evidence(min_evidence)
        limit = math.ceil(threshold_min * 60.0 / _time_scale(scenario))
        pop, total = self.dataset.node_pop, max(1.0, self.dataset.total_population)
        core_pop = self._core_population()
        core_total = max(1.0, sum(core_pop.values()))

        def pct(nodes: list[int]) -> tuple[float, float, float]:
            dist = self._capable_dist(tuple(nodes), limit)
            got = sum(p for n, p in pop.items() if n in dist)
            core = sum(p for n, p in core_pop.items() if n in dist)
            return got / total * 100.0, core / core_total * 100.0, got

        rows = []
        general_pct = None
        for key, spec in EMERGENCIES.items():
            nodes = self._capable_nodes(key, level)
            covered, core, got = pct(nodes)
            if key == "general":
                general_pct = covered
            by_level = {lv: round(pct(self._capable_nodes(key, lv))[0], 2) for lv in EVIDENCE}
            rows.append({
                "emergency": key, "label": spec["label"], "why": spec["why"],
                "capable_hospitals": sum(1 for h in self.dataset.hospitals if self.profiles[h.id].can_treat(key, level)),
                "covered_pct": round(covered, 2), "core_covered_pct": round(core, 2),
                "people_beyond": round(total - got), "by_evidence_pct": by_level,
            })
        for r in rows:
            r["gap_vs_general_pp"] = round((general_pct or 0.0) - r["covered_pct"], 2)
        return {
            "threshold_min": threshold_min, "scenario": scenario, "min_evidence": level,
            "hospitals_in_network": len(self.dataset.hospitals),
            "excluded_facilities": [{"id": h.id, "name": h.name, "class": self.profiles[h.id].facility_class} for h in self.excluded_facilities],
            "evidence_levels": list(EVIDENCE), "emergencies": rows,
            "note": (
                "Coverage = people within the target time of a hospital that can treat this emergency. Capability comes from a "
                "curated file where supplied, else OSM speciality tags, else the facility name, else a large-hospital assumption. "
                "The by-evidence column shows how the answer changes when weaker evidence is dropped."
            ),
        }

    @_memo
    def capability_hospitals(self, emergency: str = "general", min_evidence: str = "probable") -> dict[str, Any]:
        level = self._check_evidence(min_evidence)
        rows = []
        for h in self.dataset.hospitals:
            pr = self.profiles[h.id]
            rows.append({
                "id": h.id, "name": h.name, "lat": h.lat, "lon": h.lon, "facility_class": pr.facility_class,
                "capable": pr.can_treat(emergency, level), "missing": pr.missing(emergency, level),
                "capabilities": {CAPABILITY_LABELS[c]: ev for c, ev in pr.capabilities.items()},
                "treats": {k: pr.can_treat(k, level) for k in EMERGENCIES}, "reasons": pr.reasons,
                "verified": pr.is_verified(), "notice": pr.notice(),
            })
        rows.sort(key=lambda r: (not r["capable"], r["name"]))
        return {"emergency": emergency, "min_evidence": level, "hospitals": rows, "count": sum(r["capable"] for r in rows)}

    def capability_check(self, lat: float, lon: float, emergency: str = "cardiac", scenario: str = "normal",
                         min_evidence: str = "probable") -> dict[str, Any]:
        """For a patient location: nearest hospital that can treat the emergency, against the nearest of any kind."""
        level = self._check_evidence(min_evidence)
        scale = _time_scale(scenario)
        g = self.dataset.graph
        node = g.nearest_node(lat, lon)
        snap_m = haversine_meters(lat, lon, *g.nodes[node])
        if snap_m > load_config()["population"]["max_snap_distance_m"]:
            raise APIError(404, "OUTSIDE_NETWORK", "Selected point is outside the modelled road network",
                           {"lat": lat, "lon": lon, "snap_distance_m": round(snap_m)})
        reach = multi_source_dijkstra(g, [node], max_time_seconds=3600.0 / scale).dist     # patient -> hospital

        def minutes(h: Any) -> float | None:
            d = reach.get(h.node_id)
            return None if d is None else round(d * scale / 60.0, 1)

        timed = [(minutes(h), h) for h in self.dataset.hospitals if minutes(h) is not None]
        timed.sort(key=lambda t: t[0])
        capable = [(m, h) for m, h in timed if self.profiles[h.id].can_treat(emergency, level)]

        def row(m: float, h: Any) -> dict[str, Any]:
            return {"id": h.id, "name": h.name, "lat": h.lat, "lon": h.lon, "minutes": m,
                    "facility_class": self.profiles[h.id].facility_class,
                    "verified": self.profiles[h.id].is_verified(), "notice": self.profiles[h.id].notice()}

        nearest_any = row(*timed[0]) if timed else None
        nearest_capable = row(*capable[0]) if capable else None
        detour = round(capable[0][0] - timed[0][0], 1) if capable and timed else None
        nearest_ok = bool(timed) and self.profiles[timed[0][1].id].can_treat(emergency, level)
        if not capable:
            verdict = f"No hospital that can treat {EMERGENCIES[emergency]['label'].lower()} is within 60 minutes of this point."
        elif nearest_ok:
            verdict = "The nearest hospital can treat this emergency."
        else:
            verdict = (f"The nearest hospital ({nearest_any['name']}) cannot be assumed to treat this; "
                       f"the nearest that can is {capable[0][1].name}, {detour} minutes further.")
        return {
            "emergency": emergency, "label": EMERGENCIES[emergency]["label"], "scenario": scenario, "min_evidence": level,
            "verdict": verdict, "nearest_any": nearest_any, "nearest_capable": nearest_capable, "extra_minutes": detour,
            "alternatives": [row(m, h) for m, h in capable[:3]],
            "missing_at_nearest": self.profiles[timed[0][1].id].missing(emergency, level) if timed else [],
        }

    def meta(self) -> dict[str, Any]:
        return {
            "city": self.dataset.city_name,
            "data_source": getattr(self.dataset, "data_source", "osmnx"),
            "center": list(self.dataset.center),
            "city_id": load_config()["city"]["id"],
            "thresholds_min": load_config()["coverage"]["thresholds_min"],
            "default_threshold_min": load_config()["coverage"]["default_threshold_min"],
            "default_scenario": load_config()["coverage"]["default_scenario"],
            "max_k": load_config()["optimization"]["max_k"],
            "dispatch_delay_options_min": load_config()["coverage"]["dispatch_delay_options_min"],
            "core_radius_m": load_config()["optimization"]["core_radius_m"],
            "traffic_scenarios": _scenarios(),
            "traffic_calibration": load_measured(ROOT),
            "capacity_known": any(_beds(h) is not None for h in self.dataset.hospitals),
            "busy_options_pct": [0, 10, 20, 30],
            "emergencies": {k: v["label"] for k, v in EMERGENCIES.items()},
            "evidence_levels": list(EVIDENCE),
            "default_evidence": load_config()["capability"]["min_evidence"],
            "modes": MODE_NOTES,
            "data_quality": self.dataset.quality,
            "graph_stats": {
                "nodes": len(self.dataset.graph.nodes),
                "edges": sum(len(e) for e in self.dataset.graph.adj.values()),
                "hospitals": len(self.dataset.hospitals),
                "wards": len({w.id for w in self.dataset.node_ward.values()}),
            },
        }

    @_memo
    def overview_v1(
        self,
        threshold_min: int = 20,
        k: int = 0,
        mode: Mode | None = None,
        scenario: str = "normal",
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
        busy_pct: int = 0,
    ) -> dict[str, Any]:
        plan, k_clamped, mode, cov = self._select(
            threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
        )
        scale = _time_scale(scenario)
        stats = compute_population_stats(self.dataset.node_pop, cov, float(threshold_min), scale)
        base_stats = compute_population_stats(
            self.dataset.node_pop, self.get_coverage([], mode), float(threshold_min), scale
        )
        curve = self.optimization_curve(
            threshold_min, 8, scenario, candidate_strategy, min_candidate_spacing_m
        )

        active = self._sites(plan, k_clamped)
        newly_covered = active[-1].cumulative_newly_covered if active else 0.0
        if k_clamped > 0:
            wow_headline = (
                f"Adding {k_clamped} station{'s' if k_clamped > 1 else ''} brings "
                f"{_format_indian_population(newly_covered)} people inside the "
                f"{threshold_min}-minute golden window"
            )
        elif base_stats["population_uncovered"] == 0:
            wow_headline = f"All represented people are within {threshold_min} minutes in this model"
        else:
            wow_headline = (
                f"{_format_indian_population(base_stats['population_uncovered'])} people are currently "
                f"outside the {threshold_min}-minute window — slide k to site new stations"
            )

        # Same measure for people inside the core radius: the study-area edge is under-covered
        # because hospitals just outside it are not modelled.
        core_pop = self._core_population()
        core_stats = compute_population_stats(core_pop, cov, float(threshold_min), scale)
        core_base = compute_population_stats(core_pop, self.get_coverage([], mode), float(threshold_min), scale)

        availability = None
        if mode == "ambulance_reach":
            limit = threshold_min * 60.0 / scale
            q = max(0, min(50, busy_pct)) / 100.0
            if q == 0.0:
                # Nothing is ever busy, so this is plain coverage: skip the slower two-nearest search.
                exp_after, exp_before = stats["population_covered_pct"], base_stats["population_covered_pct"]
            else:
                f1, s1 = self._two_nearest((), limit)
                f2, s2 = self._two_nearest(tuple(x.node_id for x in active), limit)
                exp_after = round(expected_covered_fraction(self.dataset.node_pop, f2, s2, limit, q) * 100, 2)
                exp_before = round(expected_covered_fraction(self.dataset.node_pop, f1, s1, limit, q) * 100, 2)
            availability = {
                "busy_pct": round(q * 100),
                "expected_covered_pct": exp_after,
                "baseline_expected_covered_pct": exp_before,
                "note": (
                    "Each base is busy with the given probability; a call then goes to the next-nearest base. "
                    "Set from your own call-volume data (Erlang-B helper: src/algorithms/analytics.erlang_b)."
                ),
            }

        return {
            "availability": availability,
            "core": {
                "radius_km": float(load_config()["optimization"]["core_radius_m"]) / 1000.0,
                "population": core_stats["population_total"],
                "covered_pct": core_stats["population_covered_pct"],
                "baseline_covered_pct": core_base["population_covered_pct"],
            },
            "city": self.dataset.city_name,
            "data_source": getattr(self.dataset, "data_source", "osmnx"),
            "threshold_min": threshold_min,
            "k": k_clamped,
            "mode": mode,
            "mode_note": MODE_NOTES[mode],
            "scenario": scenario,
            "population_unreachable": stats["population_unreachable"],
            "cdf": stats["cdf"],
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

    @_memo
    def coverage_cells(
        self,
        threshold_min: int = 20,
        k: int = 0,
        mode: Mode | None = None,
        scenario: str = "normal",
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> dict[str, Any]:
        plan, k_clamped, mode, cov = self._select(
            threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
        )
        scale = _time_scale(scenario)

        cells: list[dict[str, Any]] = []
        for nid in self.heatmap_nodes:
            lat, lon = self.dataset.graph.nodes[nid]
            reachable = nid in cov.dist
            t_min = round(cov.dist[nid] * scale / 60.0, 2) if reachable else None
            src_node = cov.nearest_source.get(nid)
            hosp = self.hospital_by_node.get(src_node) if src_node is not None else None
            cells.append(
                {
                    "node_id": nid,
                    "lat": round(lat, 5),
                    "lon": round(lon, 5),
                    "travel_time_min": t_min,
                    "band": travel_time_band(t_min) if reachable else "unreachable",
                    "reachable": reachable,
                    "population": round(self.dataset.node_pop.get(nid, 0.0)),
                    "ward": self.node_ward_name.get(nid, "Unknown"),
                    "nearest_hospital_id": hosp.id if hosp else (f"STATION_{src_node}" if reachable else None),
                }
            )

        return {
            "threshold_min": threshold_min,
            "k": k_clamped,
            "mode": mode,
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
                for s in self._sites(plan, k_clamped)
            ],
        }

    @_memo
    def wards(
        self,
        threshold_min: int = 20,
        k: int = 0,
        mode: Mode | None = None,
        scenario: str = "normal",
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> dict[str, Any]:
        _, k_clamped, mode, cov = self._select(
            threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
        )
        rows = compute_ward_metrics(self.dataset, cov, float(threshold_min), _time_scale(scenario))
        centroids = {w.id: (w.lat, w.lon) for w in self.dataset.wards}
        for r in rows:
            r["lat"], r["lon"] = centroids[r["ward_id"]]
        return {"threshold_min": threshold_min, "k": k_clamped, "mode": mode, "wards": rows}

    @_memo
    def ward_boundaries(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Ward polygons (OSM) joined with the same metrics as wards()."""
        from src.config import ROOT

        rel = load_config()["population"].get("ward_geojson", "")
        path = ROOT / rel if rel else None
        if not path or not path.exists():
            raise APIError(404, "NO_WARD_BOUNDARIES", "No ward boundary file configured")
        if not hasattr(self, "_ward_geo"):
            self._ward_geo = json.loads(path.read_text(encoding="utf-8"))
        stats = {w["ward_id"]: w for w in self.wards(*args, **kwargs)["wards"]}
        features = []
        for f in self._ward_geo["features"]:
            m = stats.get(f["properties"]["ward_id"])
            if m:  # wards with no represented population are not drawn
                features.append({**f, "properties": {**f["properties"], **{
                    k: m[k] for k in ("total_population", "coverage_pct", "pct_beyond_target",
                                      "avg_response_min", "p90_response_min", "uncovered_population")}}})
        return {"type": "FeatureCollection", "features": features}

    @_memo
    def hospitals(self, threshold_min: int = 20, scenario: str = "normal") -> dict[str, Any]:
        _validate_threshold(threshold_min)
        rows = compute_hospital_catchments(
            self.dataset, self.access_coverage, float(threshold_min), _time_scale(scenario)
        )
        by_id = {h.id: h for h in self.dataset.hospitals}
        known = False
        for r in rows:
            h = by_id.get(r["id"])
            beds = _beds(h) if h else None
            known = known or beds is not None
            r["beds"] = beds
            r["trauma_level"] = getattr(h, "trauma_level", None) if h else None
            # People whose nearest hospital this is, per bed. A load indicator, not occupancy.
            r["people_per_bed"] = round(r["catchment_population"] / beds) if beds and r.get("catchment_population") else None
        return {
            "threshold_min": threshold_min,
            "capacity_known": known,
            "note": (
                "People per bed compares catchment with beds from the curated hospital list; it is a load indicator, "
                "not live occupancy."
                if known else
                "Catchment represents population whose fastest road route leads to each hospital. No bed counts "
                "are loaded, so capacity and overload cannot be assessed: supply hospitals.curated_csv with a beds column."
            ),
            "hospitals": rows,
        }

    @_memo
    def roads(self, max_segments: int = 4000) -> dict[str, Any]:
        """Sampled road segments with modelled speed, for the road-speed map layer."""
        g = self.dataset.graph
        edges = [(u, v, t, length) for u, out in g.adj.items() for v, t, length in out if t > 0 and u < v]
        step = max(1, math.ceil(len(edges) / max_segments))
        return {
            "segments": [
                {"from": list(g.nodes[u]), "to": list(g.nodes[v]), "speed_kph": round(length / t * 3.6, 1)}
                for u, v, t, length in edges[::step]
            ]
        }

    @_memo
    def optimize(
        self,
        threshold_min: int = 20,
        k: int = 3,
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
        scenario: str = "normal",
    ) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min, candidate_strategy, min_candidate_spacing_m, scenario)
        k_clamped = max(0, min(k, len(plan.stations)))
        active = self._sites(plan, k_clamped)
        scale = _time_scale(scenario)
        newly_covered = round(active[-1].cumulative_newly_covered) if active else 0
        baseline_cov_pop = round(plan.baseline_covered_population)
        final_cov_pop = baseline_cov_pop + newly_covered
        total_pop = max(1.0, plan.total_population)
        pct_after = round(final_cov_pop / total_pop * 100.0, 2)

        # Before and after are both ambulance reach, so the difference is only the new sites.
        before_cov = self.reach_coverage
        after_cov = self.get_coverage(active, "ambulance_reach")
        base_stats = compute_population_stats(
            self.dataset.node_pop, before_cov, float(threshold_min), scale
        )
        after_stats = compute_population_stats(
            self.dataset.node_pop, after_cov, float(threshold_min), scale
        )

        # Compute before/after ward improvement for top-improved wards
        wards_before = {
            w["ward"]: w
            for w in compute_ward_metrics(self.dataset, before_cov, float(threshold_min), scale)
        }
        wards_after = {
            w["ward"]: w
            for w in compute_ward_metrics(self.dataset, after_cov, float(threshold_min), scale)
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

        sel = plan.select(k_clamped) if k_clamped > 0 else None
        optimality = None
        if sel is not None:
            greedy_people = round(coverage_value(plan.reach_sets, plan.node_pop, sel.greedy_sites))
            optimality = {
                "method": "lazy greedy + 1-swap local search",
                "objective": plan.objective,
                "swaps_applied": sel.swaps,
                "greedy_newly_covered_population": greedy_people,
                "refined_newly_covered_population": newly_covered,
                "improvement_over_greedy_pct": round(sel.improvement_over_greedy_pct, 2),
                "certified_fraction_of_optimum": round(sel.certified_ratio, 4),
                "candidates_considered": len(plan.reach_sets),
                "note": (
                    "Fraction is a proven lower bound on achieved / best possible over the same "
                    "candidate sites (submodular marginal-gain bound)."
                ),
            }
        equity = {
            "before": _equity_metrics(wards_before.values()),
            "after": _equity_metrics(wards_after.values()),
        }
        return {
            "strategy_note": STRATEGY_NOTES[candidate_strategy],
            "optimality": optimality,
            "equity": equity,
            "threshold_min": threshold_min,
            "k": k_clamped,
            "mode": "ambulance_reach",
            "mode_note": MODE_NOTES["ambulance_reach"],
            "scenario": scenario,
            "candidate_strategy": candidate_strategy,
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
                    "newly_covered_cells": s.newly_covered_cells,
                    "candidate_source": candidate_strategy,
                }
                for s in active
            ],
        }

    @_memo
    def optimization_curve(
        self,
        threshold_min: int = 20,
        max_k: int = 10,
        scenario: str = "normal",
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
    ) -> dict[str, Any]:
        _validate_threshold(threshold_min)
        plan = self.get_plan(threshold_min, candidate_strategy, min_candidate_spacing_m, scenario)
        points = [
            {
                "k": 0,
                "covered_population": round(plan.baseline_covered_population),
                "newly_covered_population": 0,
                "coverage_pct": round(plan.baseline_coverage_pct, 2),
            }
        ]
        for k in range(1, min(max_k, len(plan.stations)) + 1):
            last = plan.select(k).stations[-1]  # each k is refined on its own, so not nested
            points.append(
                {
                    "k": k,
                    "covered_population": round(
                        plan.baseline_covered_population + last.cumulative_newly_covered
                    ),
                    "newly_covered_population": round(last.cumulative_newly_covered),
                    "coverage_pct": round(last.coverage_pct_after, 2),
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
        mode: Mode | None = None,
        scenario: str = "normal",
        candidate_strategy: str = "underserved_population",
        min_candidate_spacing_m: float = 1000.0,
        compare: bool = False,
    ) -> dict[str, Any]:
        plan, k_clamped, mode, cov = self._select(
            threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
        )
        scale = _time_scale(scenario)
        target_node = self.dataset.graph.nearest_node(lat, lon)
        snap_m = haversine_meters(lat, lon, *self.dataset.graph.nodes[target_node])
        if snap_m > load_config()["population"]["max_snap_distance_m"]:
            raise APIError(
                404, "OUTSIDE_NETWORK", "Selected point is outside the modelled road network",
                {"lat": lat, "lon": lon, "snap_distance_m": round(snap_m)},
            )

        if target_node not in cov.nearest_source:
            raise APIError(
                status_code=404,
                code="NO_ROUTE",
                message="No reachable hospital or station found from the selected coordinate",
                details={"lat": lat, "lon": lon},
            )

        source_node = cov.nearest_source[target_node]
        base_time_s = self.get_coverage([], mode).dist.get(target_node, math.inf) * scale

        # Direction of travel: patient -> hospital, or ambulance base -> patient.
        origin, dest = (
            (target_node, source_node) if mode == "hospital_access" else (source_node, target_node)
        )
        res_astar = astar(self.dataset.graph, origin, dest) if (compare or algorithm == "astar") else None
        res_dijk = dijkstra(self.dataset.graph, origin, dest) if (compare or algorithm == "dijkstra") else None
        chosen = res_astar if algorithm == "astar" else res_dijk
        cost_s = chosen.cost_seconds * scale

        if source_node in self.hospital_by_node:
            hosp = self.hospital_by_node[source_node]
            src_id = hosp.id
            src_name = hosp.name
            src_type = "hospital"
        else:
            matched = next((s for s in self._sites(plan, k_clamped) if s.node_id == source_node), None)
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

        travel_min = round(cost_s / 60.0, 2)
        baseline_min = round(base_time_s / 60.0, 2) if not math.isinf(base_time_s) else None
        saved_min = (
            round(max(0.0, (base_time_s - cost_s) / 60.0), 2)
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
            "travel_time_s": round(cost_s, 2),
            "mode": mode,
            "scenario": scenario,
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
                name: val
                for name, val in {
                    "astar_nodes": res_astar and res_astar.nodes_explored,
                    "dijkstra_nodes": res_dijk and res_dijk.nodes_explored,
                    "astar_edges": res_astar and res_astar.edges_relaxed,
                    "dijkstra_edges": res_dijk and res_dijk.edges_relaxed,
                    "astar_ms": res_astar and round(res_astar.runtime_ms, 3),
                    "dijkstra_ms": res_dijk and round(res_dijk.runtime_ms, 3),
                }.items()
                if val is not None
            },
        }

    def latest_benchmark(self) -> dict[str, Any]:
        """Return the stored summary only; benchmarks are run offline or on explicit request."""
        # A fresh clone has no local run yet; fall back to the reference result shipped in the repo.
        reference = BENCHMARK_FILE.parents[2] / "data" / "benchmark_reference.json"
        source = BENCHMARK_FILE if BENCHMARK_FILE.exists() else reference
        if not source.exists():
            raise APIError(
                404, "NO_BENCHMARK",
                "No stored benchmark. Run: python -m scripts.benchmark_algorithms",
            )
        summary = json.loads(source.read_text(encoding="utf-8"))
        edges = sum(len(e) for e in self.dataset.graph.adj.values())
        summary["stale"] = (
            summary.get("graph_nodes") != len(self.dataset.graph.nodes)
            or summary.get("graph_edges") != edges
        )
        return summary

    def run_benchmark_now(self, num_queries: int, seed: int) -> dict[str, Any]:
        summary = run_benchmark(self.dataset.graph, num_queries=num_queries, seed=seed)
        BENCHMARK_FILE.parent.mkdir(parents=True, exist_ok=True)
        BENCHMARK_FILE.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return {**summary, "stale": False}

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
        rv1 = self.route_v1(
            lat=lat, lon=lon, algorithm=algo, k=k, threshold_min=threshold_min, compare=True
        )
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


def _warm_landing_views(d_t: int, d_s: str, evidence: str) -> None:
    """Fetch the default views of every dashboard page over loopback (low-memory hosts only)."""
    import time
    import urllib.request

    base = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}/api/v1"
    q = f"threshold_min={d_t}&k=3&mode=ambulance_reach&scenario={d_s}&candidate_strategy=underserved_population"
    urls = [
        f"/overview?{q}&busy_pct=0", f"/coverage/cells?{q}&busy_pct=0", f"/wards?{q}&busy_pct=0",
        f"/hospitals?threshold_min={d_t}&scenario={d_s}",
        f"/capability/coverage?threshold_min={d_t}&scenario={d_s}&min_evidence={evidence}",
        f"/capability/hospitals?emergency=cardiac&min_evidence={evidence}",
    ]
    for _ in range(60):  # wait for the server to accept connections
        try:
            urllib.request.urlopen(base.replace("/api/v1", "/health"), timeout=5).read()
            break
        except Exception:
            time.sleep(2)
    for path in urls:
        try:
            urllib.request.urlopen(base + path, timeout=600).read()
        except Exception:
            pass  # warming is best effort


@asynccontextmanager
async def lifespan(_: FastAPI):
    service = get_service()
    # Build the default station plan off the request path so the first page load is fast.
    cfg = load_config()
    def warm() -> None:
        service.dataset.graph.nearest_node(*cfg["city"]["center"])  # builds the spatial index
        if _STORE.enabled_for(service.dataset) and not os.environ.get("GOLDENHOUR_WARM_ANYWAY"):
            return  # the default views are precomputed: nothing to warm, memory stays low
        d_t, d_s = cfg["coverage"]["default_threshold_min"], cfg["coverage"]["default_scenario"]
        service.overview_v1(d_t, 3, None, d_s, "underserved_population", 1000.0)
        if LOW_MEMORY:
            # Small host: stay within memory. Request the pages a visitor opens first, one at a time and in
            # the same form the dashboard does, so each lands in the result cache before anyone asks.
            _warm_landing_views(d_t, d_s, cfg["capability"]["min_evidence"])
            return
        # Warm the busy-ambulance estimate too, so the first use of the Busy control is instant.
        for busy in (10, 20, 30):
            service.overview_v1(d_t, 3, "ambulance_reach", d_s, "underserved_population", 1000.0, busy)
        service.capability_coverage(d_t, d_s, cfg["capability"]["min_evidence"])
        if cfg["optimization"].get("warm_all", False) and not os.environ.get("GOLDENHOUR_NO_WARM"):
            # Pre-build the other targets and scenarios so switching a control never waits on a cold plan.
            combos = [(t, d_s) for t in cfg["coverage"]["thresholds_min"]] + [(d_t, s) for s in _scenarios()]
            for t, s in dict.fromkeys(combos):
                service.overview_v1(t, 3, None, s, "underserved_population", 1000.0)

    threading.Thread(target=warm, daemon=True).start()
    yield


app = FastAPI(
    title="GoldenHour AI — Ambulance Coverage & Station Placement",
    lifespan=lifespan,
)
app.add_middleware(GZipMiddleware, minimum_size=2000)


def _check_city(city: str | None) -> None:
    known = load_config()["city"]["id"]
    if city is not None and city != known:
        raise APIError(404, "CITY_NOT_FOUND", f"Unknown city '{city}'", {"available": [known]})


_STORE = precomputed.Store()
_query_names: dict[str, set[str]] = {}
# Slow endpoints: on a small host they run one at a time so two of them never hold their working memory together.
_HEAVY = ("/api/v1/overview", "/api/v1/coverage/cells", "/api/v1/wards", "/api/v1/optimize",
          "/api/v1/optimization/curve", "/api/v1/capability/coverage", "/api/v1/route")
_heavy_gate = asyncio.Semaphore(1)


def _declared_query_names(path: str) -> set[str] | None:
    """Query parameters the route for this path reads (anything else cannot change the answer)."""
    if path not in _query_names:
        names: set[str] | None = None
        for r in app.routes:
            if getattr(r, "path", None) == path and "GET" in getattr(r, "methods", ()):
                names = {p.alias for p in r.dependant.query_params}
        _query_names[path] = names
    return _query_names[path]


def _stored_response(request: Request) -> Response | None:
    """The precomputed answer for this exact request, if one was stored for the current code and data."""
    if request.method != "GET" or os.environ.get("GOLDENHOUR_NO_PRECOMPUTED"):
        return None
    path = request.url.path
    names = _declared_query_names(path)
    if names is None:
        return None
    if not _STORE.enabled_for(get_service().dataset):
        return None
    body = _STORE.get(precomputed.canonical_key(path, dict(request.query_params), names))
    if body is None:
        return None
    headers = {"X-Precomputed": "1", "Cache-Control": "public, max-age=300"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(body, media_type="application/json", headers={**headers, "Content-Encoding": "gzip"})
    return Response(gzip.decompress(body), media_type="application/json", headers=headers)


@app.middleware("http")
async def city_guard(request: Request, call_next):
    if request.url.path.startswith("/api/v1/"):
        try:
            _check_city(request.query_params.get("city"))
        except APIError as exc:
            return await api_error_handler(request, exc)
        stored = _stored_response(request)
        if stored is not None:
            return stored
        if LOW_MEMORY and request.url.path in _HEAVY:
            async with _heavy_gate:
                return await call_next(request)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "INVALID_REQUEST", "message": "Request validation failed",
                           "details": {"errors": errors}}},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception) -> JSONResponse:
    """Anything unforeseen still answers in the documented error shape (details stay in the server log)."""
    import logging

    logging.getLogger("goldenhour").exception("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "INTERNAL_ERROR", "message": "Unexpected server error", "details": {}}},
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

@app.get("/api/v1/capability/coverage")
def v1_capability_coverage(
    threshold_min: int = Query(10), scenario: Scenario = "normal", min_evidence: EvidenceLevel | None = None,
) -> dict[str, Any]:
    return get_service().capability_coverage(threshold_min, scenario, min_evidence or load_config()["capability"]["min_evidence"])


@app.get("/api/v1/capability/hospitals")
def v1_capability_hospitals(emergency: Emergency = "general", min_evidence: EvidenceLevel | None = None) -> dict[str, Any]:
    return get_service().capability_hospitals(emergency, min_evidence or load_config()["capability"]["min_evidence"])


class CapabilityCheck(BaseModel):
    lat: float = Field(..., ge=-90.0, le=90.0, allow_inf_nan=False)
    lon: float = Field(..., ge=-180.0, le=180.0, allow_inf_nan=False)
    emergency: Emergency = "cardiac"
    scenario: Scenario = "normal"
    min_evidence: EvidenceLevel | None = None


@app.post("/api/v1/capability/check")
def v1_capability_check(req: CapabilityCheck) -> dict[str, Any]:
    return get_service().capability_check(
        req.lat, req.lon, req.emergency, req.scenario, req.min_evidence or load_config()["capability"]["min_evidence"]
    )


@app.get("/api/v1/meta")
def v1_meta() -> dict[str, Any]:
    return get_service().meta()


@app.get("/api/v1/overview")
def v1_overview(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
    mode: Mode | None = None,
    scenario: Scenario = "normal",
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
    busy_pct: int = Query(0, ge=0, le=50),
) -> dict[str, Any]:
    return get_service().overview_v1(
        threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m, busy_pct
    )


@app.post("/api/v1/route")
def v1_route(
    payload: RouteRequest,
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
) -> dict[str, Any]:
    return get_service().route_v1(
        **payload.model_dump(),
        candidate_strategy=candidate_strategy,
        min_candidate_spacing_m=min_candidate_spacing_m,
    )


@app.get("/api/v1/coverage/cells")
def v1_coverage_cells(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
    mode: Mode | None = None,
    scenario: Scenario = "normal",
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
) -> dict[str, Any]:
    return get_service().coverage_cells(
        threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
    )


@app.get("/api/v1/wards")
def v1_wards(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
    mode: Mode | None = None,
    scenario: Scenario = "normal",
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
) -> dict[str, Any]:
    return get_service().wards(
        threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
    )


@app.get("/api/v1/wards/boundaries")
def v1_ward_boundaries(
    threshold_min: int = Query(20),
    k: int = Query(0, ge=0, le=10),
    mode: Mode | None = None,
    scenario: Scenario = "normal",
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
) -> dict[str, Any]:
    return get_service().ward_boundaries(
        threshold_min, k, mode, scenario, candidate_strategy, min_candidate_spacing_m
    )


@app.get("/api/v1/hospitals")
def v1_hospitals(threshold_min: int = Query(20), scenario: Scenario = "normal") -> dict[str, Any]:
    return get_service().hospitals(threshold_min, scenario)


@app.get("/api/v1/roads")
def v1_roads() -> dict[str, Any]:
    return get_service().roads()


@app.post("/api/v1/optimize")
def v1_optimize(payload: OptimizeRequest) -> dict[str, Any]:
    return get_service().optimize(**payload.model_dump())


@app.get("/api/v1/optimization/curve")
def v1_optimization_curve(
    threshold_min: int = Query(20),
    max_k: int = Query(10, ge=0, le=10),
    scenario: Scenario = "normal",
    candidate_strategy: Strategy = "underserved_population",
    min_candidate_spacing_m: float = Query(1000.0, ge=0, le=10000),
) -> dict[str, Any]:
    return get_service().optimization_curve(
        threshold_min, max_k, scenario, candidate_strategy, min_candidate_spacing_m
    )


@app.get("/api/v1/benchmarks/latest")
def v1_benchmarks_latest() -> dict[str, Any]:
    return get_service().latest_benchmark()


@app.post("/api/v1/benchmarks/run")
def v1_benchmarks_run(
    num_queries: int = Query(30, ge=5, le=100),
    seed: int = Query(42),
) -> dict[str, Any]:
    return get_service().run_benchmark_now(num_queries, seed)


@app.get("/api/v1/docs/{name}")
def v1_docs(name: Literal["sensitivity", "robustness"]) -> dict[str, str]:
    """Study write-ups shown on the dashboards' Assumptions pages."""
    from src.config import ROOT

    path = ROOT / "docs" / f"{name}.md"
    if not path.exists():
        raise APIError(404, "NO_DOC", f"Run: python -m scripts.{name}")
    return {"markdown": path.read_text(encoding="utf-8")}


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


# React dashboard (web-app/): build with `npm run build`, served at /app/. The original HTML
# dashboard at / is unchanged.
_REACT_DIST = Path(__file__).resolve().parents[2] / "web-app" / "dist"
if _REACT_DIST.exists():
    from fastapi.staticfiles import StaticFiles

    app.mount("/app", StaticFiles(directory=_REACT_DIST, html=True), name="react-dashboard")
