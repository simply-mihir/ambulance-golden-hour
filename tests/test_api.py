"""Integration and schema tests for the FastAPI GoldenHour AI v1 and legacy endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

import src.api.app as app_module
from src.algorithms.graph import RoadGraph
from src.api.app import CityService, app
from src.data.city_loader import CityDataset, Hospital
from src.data.wards import Ward


def _make_mock_dataset() -> CityDataset:
    g = RoadGraph()
    g.add_node(1, 12.9716, 77.5946)
    g.add_node(2, 12.9750, 77.5980)
    g.add_node(3, 13.0200, 77.6500)
    g.add_node(4, 13.0250, 77.6550)
    g.add_edge(1, 2, 180.0)
    g.add_edge(2, 1, 180.0)
    g.add_edge(2, 3, 1200.0)
    g.add_edge(3, 2, 1200.0)
    g.add_edge(3, 4, 150.0)
    g.add_edge(4, 3, 150.0)
    g.update_max_speed()

    w1 = Ward("W1", "Central", "East", 12.972, 77.595, 100_000)
    w2 = Ward("W2", "Outer North", "East", 13.022, 77.652, 200_000)

    return CityDataset(
        city_name="TestCity",
        center=(12.9716, 77.5946),
        radius_m=5000,
        graph=g,
        hospitals=[Hospital("H001", "Central General", 12.9716, 77.5946, 1)],
        wards=[w1, w2],
        node_pop={1: 50_000.0, 2: 50_000.0, 3: 100_000.0, 4: 100_000.0},
        node_ward={1: w1, 2: w1, 3: w2, 4: w2},
        total_population=300_000.0,
        data_source="fallback",
    )


def test_v1_api_contracts_and_legacy_endpoints(monkeypatch) -> None:
    svc = CityService(dataset=_make_mock_dataset())
    monkeypatch.setattr(app_module, "_service", svc)
    client = TestClient(app)

    # Meta
    meta = client.get("/api/v1/meta")
    assert meta.status_code == 200
    assert meta.json()["city"] == "TestCity"

    # Overview v1
    ov = client.get("/api/v1/overview?threshold_min=10&k=1")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["population_total"] == 300_000
    assert ov_data["population_covered"] == 300_000
    assert ov_data["population_covered_pct"] == 100.0
    assert sum(b["population"] for b in ov_data["bands"]) == 300_000

    # Optimize v1 matching OptimizationResponse schema
    opt = client.post("/api/v1/optimize", json={"threshold_min": 10, "k": 1})
    assert opt.status_code == 200
    opt_data = opt.json()
    for field in (
        "baseline_covered_population",
        "final_covered_population",
        "newly_covered_population",
        "coverage_pct_before",
        "coverage_pct_after",
        "sites",
    ):
        assert field in opt_data
    assert opt_data["newly_covered_population"] == 200_000
    assert opt_data["sites"][0]["candidate_id"] == "C_0001"

    # Route v1 matching RouteResponse schema
    rt = client.post(
        "/api/v1/route",
        json={"lat": 13.025, "lon": 77.655, "algorithm": "astar", "k": 1, "threshold_min": 10},
    )
    assert rt.status_code == 200
    rt_data = rt.json()
    assert rt_data["geometry"]["type"] == "LineString"
    assert len(rt_data["geometry"]["coordinates"]) >= 1
    assert rt_data["distance_m"] >= 0
    assert rt_data["travel_time_s"] >= 0
    assert rt_data["nodes_expanded"] >= 1

    # Wards, Hospitals, Curve, Cells
    assert client.get("/api/v1/wards?threshold_min=10").status_code == 200
    assert client.get("/api/v1/hospitals?threshold_min=10").status_code == 200
    assert client.get("/api/v1/optimization/curve?threshold_min=10&max_k=5").status_code == 200
    assert client.get("/api/v1/coverage/cells?threshold_min=10&k=1").status_code == 200

    # Invalid threshold returns structured 400 error contract
    bad = client.get("/api/v1/overview?threshold_min=99")
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_THRESHOLD"

    # Legacy route still works
    leg = client.get("/api/route?lat=13.025&lon=77.655&k=1&threshold=10&algo=astar")
    assert leg.status_code == 200
    assert leg.json()["source"]["type"] == "new_station"
