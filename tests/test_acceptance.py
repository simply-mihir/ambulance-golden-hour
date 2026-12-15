"""Acceptance checks from the handoff spec: direction, modes, reconciliation, error contract."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import src.api.app as app_module
from src.algorithms.graph import RoadGraph
from src.api.app import CityService, app
from src.data.city_loader import CityDataset, Hospital, load_hospital_csv
from src.data.wards import Ward, assign_ward_populations_to_nodes
from scripts.precompute import precompute


def _one_way_city() -> CityDataset:
    """Hospital at node 1. Patient->hospital is slow (1500s); hospital->patient is fast (300s)."""
    g = RoadGraph()
    g.add_node(1, 12.970, 77.590)
    g.add_node(2, 12.975, 77.595)
    g.add_node(3, 12.980, 77.600)  # no roads at all
    g.add_edge(1, 2, 300.0, 900.0)
    g.add_edge(2, 1, 1500.0, 4000.0)
    g.update_max_speed()
    ward = Ward("W1", "Ward One", "Z", 12.975, 77.595, 300)
    return CityDataset(
        city_name="T", center=(12.97, 77.59), radius_m=1000, graph=g,
        hospitals=[Hospital("H1", "H", 12.970, 77.590, 1)], wards=[ward],
        node_pop={1: 100.0, 2: 100.0, 3: 100.0},
        node_ward={1: ward, 2: ward, 3: ward}, total_population=300.0,
    )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(app_module, "_service", CityService(dataset=_one_way_city()))
    return TestClient(app)


def _route(client, mode, **extra):
    return client.post(
        "/api/v1/route", json={"lat": 12.975, "lon": 77.595, "mode": mode, **extra}
    ).json()


def test_hospital_access_and_ambulance_reach_use_opposite_directions(client) -> None:
    access = _route(client, "hospital_access")
    reach = _route(client, "ambulance_reach")
    assert (access["travel_time_s"], access["path_node_ids"], access["distance_m"]) == (1500, [2, 1], 4000)
    assert (reach["travel_time_s"], reach["path_node_ids"], reach["distance_m"]) == (300, [1, 2], 900)
    assert _route(client, "hospital_access", scenario="peak")["travel_time_s"] == pytest.approx(2025)

    assert client.get("/api/v1/overview?threshold_min=20").json()["population_covered"] == 100
    reach_ov = client.get("/api/v1/overview?threshold_min=20&mode=ambulance_reach").json()
    assert reach_ov["population_covered"] == 200


def test_totals_reconcile_and_unreachable_is_explicit(client) -> None:
    ov = client.get("/api/v1/overview?threshold_min=30").json()
    wards = client.get("/api/v1/wards?threshold_min=30").json()["wards"]
    assert ov["population_total"] == 300 == sum(b["population"] for b in ov["bands"])
    assert ov["population_total"] == sum(w["total_population"] for w in wards)
    assert ov["population_unreachable"] == 100
    assert ov["weighted_p90_time_min"] == 25.0  # unreachable people do not become a fake time
    cells = client.get("/api/v1/coverage/cells").json()["cells"]
    assert [c["reachable"] for c in cells] == [True, True, False]


def test_error_contract_and_health(client) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    for response, status, code in (
        (client.get("/api/v1/meta?city=atlantis"), 404, "CITY_NOT_FOUND"),
        (client.get("/api/v1/overview?k=99"), 422, "INVALID_REQUEST"),
        (client.post("/api/v1/optimize", json={"candidate_strategy": "nope"}), 422, "INVALID_REQUEST"),
        (client.post("/api/v1/route", json={"lat": 0, "lon": 0}), 404, "OUTSIDE_NETWORK"),
        (client.get("/api/v1/overview?threshold_min=0"), 400, "INVALID_THRESHOLD"),
    ):
        assert response.status_code == status
        assert response.json()["error"]["code"] == code


def test_optimize_k0_and_max_k(client) -> None:
    zero = client.post("/api/v1/optimize", json={"k": 0}).json()
    assert zero["sites"] == [] and zero["newly_covered_population"] == 0
    most = client.post("/api/v1/optimize", json={"k": 10}).json()
    assert most["final_covered_population"] >= zero["final_covered_population"]
    assert sum(s["marginal_population_gain"] for s in most["sites"]) == most["newly_covered_population"]
    assert len({(s["lat"], s["lon"]) for s in most["sites"]}) == len(most["sites"])


def test_far_ward_population_is_not_piled_onto_network_edge() -> None:
    g = _one_way_city().graph
    near = Ward("A", "Near", "Z", 12.975, 77.595, 500)
    far = Ward("B", "Far", "Z", 13.500, 78.000, 900)
    node_pop, _ = assign_ward_populations_to_nodes(g, [near, far], max_snap_distance_m=2000)
    assert sum(node_pop.values()) == pytest.approx(500)


def test_curated_hospital_csv_skips_non_emergency(tmp_path) -> None:
    path = tmp_path / "h.csv"
    path.write_text(
        "hospital_id,name,lat,lon,emergency_department,beds\n"
        "A,General,12.97,77.59,yes,50\nB,Clinic,12.975,77.595,no,2\n"
    )
    loaded = load_hospital_csv(path, _one_way_city().graph)
    assert [(h.id, h.node_id, h.beds) for h in loaded] == [("A", 1, "50")]


def test_precompute_artifacts_reconcile(tmp_path) -> None:
    summary = precompute(CityService(dataset=_one_way_city()), tmp_path)
    assert (tmp_path / "ward_stats.csv").exists()
    assert (tmp_path / "coverage_cells.geojson").exists()
    assert summary["overview"]["population_total"] == 300


def test_grid_population_is_conserved_and_spread_over_cell_nodes() -> None:
    from src.data.wards import assign_grid_population_to_nodes

    g = RoadGraph()
    g.add_node(1, 12.9710, 77.5910)
    g.add_node(2, 12.9712, 77.5912)  # same ~1 km cell as node 1
    g.add_node(3, 12.9900, 77.6200)
    cells = [
        ("a", 12.9714, 77.5914, 1000.0, "W1", "One"),
        ("b", 12.9901, 77.6202, 500.0, "W2", "Two"),
        ("c", 13.5, 78.0, 700.0, "W3", "Far"),  # outside the network
    ]
    pop, ward, wards = assign_grid_population_to_nodes(g, cells)
    assert pop[1] == pop[2] == 500.0 and pop[3] == 500.0
    assert ward[1].name == "One" and sum(pop.values()) == 1500.0
    assert {w.id for w in wards} == {"W1", "W2", "W3"}


def test_nearest_node_matches_brute_force() -> None:
    import random

    rng = random.Random(7)
    g = RoadGraph()
    for i in range(400):
        g.add_node(i, 12.9 + rng.random() * 0.2, 77.5 + rng.random() * 0.2)
    for _ in range(60):
        lat, lon = 12.85 + rng.random() * 0.3, 77.45 + rng.random() * 0.3
        brute = min(g.nodes, key=lambda n: (g.nodes[n][0] - lat) ** 2 + ((g.nodes[n][1] - lon) * 0.975) ** 2)
        assert g.nearest_node(lat, lon) == brute


def test_grid_nodes_take_the_ward_polygon_they_lie_in() -> None:
    from shapely.geometry import box

    from src.data.wards import assign_grid_population_to_nodes

    g = RoadGraph()
    g.add_node(1, 12.9710, 77.5910)
    g.add_node(2, 12.9712, 77.5990)  # same cell, different ward polygon
    cells = [("a", 12.9711, 77.5950, 1000.0, "CELLW", "Cell ward")]
    polys = [("P1", "West", box(77.590, 12.970, 77.595, 12.972), 0), ("P2", "East", box(77.595, 12.970, 77.600, 12.972), 0)]
    pop, ward, wards = assign_grid_population_to_nodes(g, cells, cell_deg=0.05, polygons=polys)
    assert (ward[1].name, ward[2].name) == ("West", "East")
    assert sum(w.population for w in wards) == 1000


def test_ward_polygon_beats_village_polygon_and_nearest_allocation() -> None:
    from shapely.geometry import box

    from src.data.wards import assign_grid_population_to_nodes

    g = RoadGraph()
    g.add_node(1, 12.9710, 77.5910)
    g.add_node(2, 12.9800, 77.6000)
    cells = [("a", 12.9711, 77.5911, 100.0, "X", "x"), ("b", 12.9799, 77.5999, 50.0, "X", "x")]
    polys = [
        ("village", "Village", box(77.5905, 12.9705, 77.5915, 12.9715), 1),  # smaller but lower priority
        ("ward", "Ward", box(77.590, 12.970, 77.601, 12.981), 0),
    ]
    pop, ward, _ = assign_grid_population_to_nodes(g, cells, polygons=polys, allocation="nearest")
    assert pop == {1: 100.0, 2: 50.0}
    assert ward[1].name == ward[2].name == "Ward"


def test_snapshot_round_trip_preserves_graph_and_hospitals(tmp_path) -> None:
    from src.data.snapshot import load_snapshot, save_snapshot

    ds = _one_way_city()
    save_snapshot(ds, tmp_path, explicit_speed_edge_pct=42.0)
    g, hospitals, meta = load_snapshot(tmp_path)
    assert set(g.nodes) == set(ds.graph.nodes) and meta["explicit_speed_edge_pct"] == 42.0
    assert {u: sorted((v, round(t, 1), round(m, 1)) for v, t, m in e) for u, e in g.adj.items()} == {
        u: sorted((v, round(t, 1), round(m, 1)) for v, t, m in e) for u, e in ds.graph.adj.items()
    }
    assert [(h.id, h.node_id) for h in hospitals] == [("H1", 1)]
    assert g.max_speed_mps == pytest.approx(ds.graph.max_speed_mps)


def test_optimize_reports_optimality_and_equity_blocks(monkeypatch) -> None:
    ds = _one_way_city()
    ds.graph.adj[1] = [(2, 900.0, 900.0)]  # node 2 now needs a station of its own
    ds.graph.rev_adj[2] = [(1, 900.0, 900.0)]
    monkeypatch.setattr(app_module, "_service", CityService(dataset=ds))
    client = TestClient(app)
    body = client.post("/api/v1/optimize", json={"threshold_min": 10, "k": 1, "scenario": "normal"}).json()
    opt = body["optimality"]
    assert 0.0 < opt["certified_fraction_of_optimum"] <= 1.0
    assert opt["refined_newly_covered_population"] >= opt["greedy_newly_covered_population"] > 0
    assert {"before", "after"} <= set(body["equity"])
    eq = client.post("/api/v1/optimize", json={"threshold_min": 10, "k": 1, "scenario": "normal",
                                               "candidate_strategy": "equity_weighted"})
    assert eq.status_code == 200 and eq.json()["optimality"]["objective"] == "equity"


def test_docs_endpoint_serves_studies_and_rejects_unknown_names(client) -> None:
    ok = client.get("/api/v1/docs/robustness")
    assert ok.status_code == 200 and ok.json()["markdown"].startswith("# ")
    assert client.get("/api/v1/docs/passwords").status_code == 422


@pytest.mark.parametrize("body", ['{"lat": NaN, "lon": 77.5}', '{"lat": 12.9, "lon": Infinity}', '{"lat": 123, "lon": 77.5}'])
def test_route_rejects_non_finite_and_out_of_range_coordinates(client, body) -> None:
    r = client.post("/api/v1/route", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_REQUEST"


def test_unexpected_errors_use_the_error_contract(client, monkeypatch) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("secret internals")

    monkeypatch.setattr(CityService, "meta", boom)
    quiet = TestClient(app, raise_server_exceptions=False)
    r = quiet.get("/api/v1/meta")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR" and "secret" not in r.text


def test_benchmark_falls_back_to_shipped_reference(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(app_module, "BENCHMARK_FILE", tmp_path / "x" / "y" / "missing.json")
    body = client.get("/api/v1/benchmarks/latest")
    # No local run and (in this temp layout) no reference file: a clear 404, not a crash.
    assert body.status_code == 404 and body.json()["error"]["code"] == "NO_BENCHMARK"


def test_overview_reports_core_area_coverage(client) -> None:
    o = client.get("/api/v1/overview", params={"threshold_min": 10, "k": 1}).json()
    assert 0.0 <= o["core"]["baseline_covered_pct"] <= o["core"]["covered_pct"] <= 100.0
    assert o["core"]["radius_km"] > 0


def test_core_strategy_and_dispatch_options_are_exposed(client) -> None:
    meta = client.get("/api/v1/meta").json()
    assert meta["dispatch_delay_options_min"] == [0, 1, 2, 3] and meta["core_radius_m"] > 0
    r = client.post("/api/v1/optimize", json={"threshold_min": 10, "k": 1, "candidate_strategy": "core_underserved"})
    assert r.status_code == 200 and "core radius" in r.json()["strategy_note"]


def test_busy_ambulances_lower_expected_coverage_and_capacity_is_reported(client) -> None:
    free = client.get("/api/v1/overview", params={"threshold_min": 10, "k": 1, "mode": "ambulance_reach"}).json()
    busy = client.get("/api/v1/overview", params={"threshold_min": 10, "k": 1, "mode": "ambulance_reach", "busy_pct": 30}).json()
    assert free["availability"]["busy_pct"] == 0 and busy["availability"]["busy_pct"] == 30
    assert busy["availability"]["expected_covered_pct"] <= free["availability"]["expected_covered_pct"]
    assert client.get("/api/v1/overview", params={"threshold_min": 10, "busy_pct": 90}).status_code == 422
    meta = client.get("/api/v1/meta").json()
    assert "capacity_known" in meta and meta["busy_options_pct"][0] == 0
    h = client.get("/api/v1/hospitals", params={"threshold_min": 10}).json()
    assert "capacity_known" in h and "people_per_bed" in h["hospitals"][0]


def test_measured_scenario_is_labelled_and_serves(client) -> None:
    meta = client.get("/api/v1/meta").json()
    cal = meta["traffic_calibration"]
    assert cal and cal["trips_used"] > 500 and "slower than an ambulance" in cal["note"]
    assert meta["traffic_scenarios"]["measured"] == cal["multiplier"]
    r = client.get("/api/v1/overview", params={"threshold_min": 10, "scenario": "measured"})
    assert r.status_code == 200


def test_calibration_refuses_to_invent_data() -> None:
    import pytest
    from src.data.calibration import calibrate
    with pytest.raises(ValueError):
        calibrate(None, [], "none")   # no trips, no calibration


def test_capability_endpoints_answer_who_can_treat_what(client) -> None:
    cov = client.get("/api/v1/capability/coverage", params={"threshold_min": 10}).json()
    kinds = {r["emergency"]: r for r in cov["emergencies"]}
    assert set(kinds) == {"general", "trauma", "cardiac", "stroke", "obstetric", "paediatric", "neonatal", "burns"}
    for r in kinds.values():
        lv = r["by_evidence_pct"]
        assert lv["confirmed"] <= lv["tagged"] <= lv["name"] <= lv["probable"] <= 100.0   # weaker evidence never lowers coverage
    assert kinds["general"]["covered_pct"] >= kinds["cardiac"]["covered_pct"]
    hosp = client.get("/api/v1/capability/hospitals", params={"emergency": "cardiac"}).json()
    assert hosp["count"] == sum(h["capable"] for h in hosp["hospitals"])
    assert client.get("/api/v1/capability/coverage", params={"min_evidence": "guess"}).status_code == 422


def test_capability_check_names_a_reason_and_rejects_bad_points(client) -> None:
    meta = client.get("/api/v1/meta").json()
    lat, lon = meta["center"]
    ok = client.post("/api/v1/capability/check", json={"lat": lat, "lon": lon, "emergency": "general"})
    assert ok.status_code in (200, 404)
    bad = client.post("/api/v1/capability/check", json={"lat": 0, "lon": 0, "emergency": "cardiac"})
    assert bad.status_code == 404 and bad.json()["error"]["code"] == "OUTSIDE_NETWORK"
    assert client.post("/api/v1/capability/check", content='{"lat": NaN, "lon": 77.5}', headers={"Content-Type": "application/json"}).status_code == 422


def test_compact_graph_matches_dict_graph():
    """The array-backed graph returns exactly the same edges, in the same order, as the dict graph."""
    from src.algorithms.graph import CompactRoadGraph, RoadGraph
    import numpy as np

    ref = RoadGraph()
    ids = [101, 205, 7, 999]
    for i, n in enumerate(ids):
        ref.add_node(n, 12.9 + i * 0.01, 77.5 + i * 0.01)
    edges = [(101, 205, 10.0, 90.0), (101, 7, 5.0, 40.0), (101, 205, 8.0, 70.0), (7, 999, 3.0, 20.0), (999, 101, 4.0, 30.0)]
    for u, v, t, m in edges:
        ref.add_edge(u, v, t, m)
    idx = {n: i for i, n in enumerate(ids)}
    cg = CompactRoadGraph.from_arrays(
        np.array(ids), [ref.nodes[n][0] for n in ids], [ref.nodes[n][1] for n in ids],
        [idx[u] for u, *_ in edges], [idx[v] for _, v, *_ in edges], [t for *_, t, _ in edges], [m for *_, m in edges])
    for n in ids:
        assert cg.nodes[n] == ref.nodes[n]
        assert cg.neighbors(n) == ref.neighbors(n) and cg.neighbors(n, reverse=True) == ref.neighbors(n, reverse=True)
    assert cg.neighbors(12345) == [] and 12345 not in cg.nodes and len(cg.nodes) == 4
    assert abs(cg.update_max_speed() - ref.update_max_speed()) < 1e-6
    assert cg.nearest_node(12.9, 77.5) == ref.nearest_node(12.9, 77.5)
