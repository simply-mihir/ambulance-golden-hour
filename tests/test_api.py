"""Integration tests for the FastAPI dashboard endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.algorithms.graph import RoadGraph
from src.api.app import CityService, app
from src.data.city_loader import CityDataset, Hospital
from src.data.wards import Ward
import src.api.app as app_module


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
        radius_m=12000,
        graph=g,
        hospitals=[Hospital("H001", "Central General", 12.9716, 77.5946, 1)],
        wards=[w1, w2],
        node_pop={1: 50_000.0, 2: 50_000.0, 3: 100_000.0, 4: 100_000.0},
        node_ward={1: w1, 2: w1, 3: w2, 4: w2},
        total_population=300_000.0,
    )


def test_overview_and_route_endpoints(monkeypatch) -> None:
    svc = CityService(dataset=_make_mock_dataset())
    monkeypatch.setattr(app_module, "_service", svc)

    client = TestClient(app)

    r0 = client.get("/api/overview?k=0&threshold=10")
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["metrics"]["baseline_covered_pop"] == 100_000
    assert d0["k"] == 0

    r1 = client.get("/api/overview?k=1&threshold=10")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["metrics"]["newly_covered_pop"] == 200_000
    assert d1["metrics"]["total_coverage_pct"] == 100.0
    assert "Adding 1 station brings 2.00 lakh people" in d1["wow_headline"]

    route = client.get("/api/route?lat=13.025&lon=77.655&k=1&threshold=10&algo=astar")
    assert route.status_code == 200
    rd = route.json()
    assert rd["source"]["type"] == "new_station"
    assert rd["travel_time_min"] <= 10.0
    assert rd["time_saved_min"] > 0
    assert len(rd["path_coords"]) >= 1
