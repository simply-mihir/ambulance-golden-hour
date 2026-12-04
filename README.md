# GoldenHour AI — Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **ambulance response-time deserts** across Bengaluru's road network and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

## Core Algorithms (Implemented from Scratch, Zero `heapq`)
- **Indexed Binary Min-Heap** ([src/algorithms/min_heap.py](src/algorithms/min_heap.py)) — array-backed indexed heap with O(log n) `push`, `pop_min`, and `decrease_key`.
- **Dijkstra's Algorithm & A\*** ([src/algorithms/shortest_path.py](src/algorithms/shortest_path.py)) — point-to-point shortest-time routing with an admissible Haversine travel-time heuristic, edge-length tracking, and node/edge instrumentation.
- **Multi-Source Dijkstra** ([src/algorithms/multi_source.py](src/algorithms/multi_source.py)) — simultaneous wave expansion from all existing hospitals/stations to compute city-wide response times and catchments.
- **Population-Weighted Analytics** ([src/algorithms/analytics.py](src/algorithms/analytics.py)) — population-weighted mean, median, p90, 4-tier travel-time bands (`0-10`, `10-20`, `20-30`, `30+`), ward rankings, and hospital catchments.
- **Greedy Maximum-Coverage Placement** ([src/algorithms/station_placement.py](src/algorithms/station_placement.py)) — spatially spaced candidate generation (`min_candidate_spacing_m`) and submodular greedy selection with per-site marginal gains and beneficiary wards.
- **Offline Benchmark Suite** ([scripts/benchmark_algorithms.py](scripts/benchmark_algorithms.py)) — compares custom Dijkstra, custom A*, and NetworkX reference shortest paths across random OD queries.

## 7-Page Dashboard (`http://127.0.0.1:8000`)
1. **Overview**: Executive KPIs, response-time surface map, coverage bands, and clickable optimization impact chart.
2. **Coverage Map**: Interactive click-to-route map (A* vs Dijkstra), layer toggles, and threshold slider.
3. **Population Analytics**: Travel-time histogram, coverage donut, and sortable underserved wards table.
4. **Hospital Accessibility**: Hospital catchment map & comparison table (with capacity interpretation caveat).
5. **Station Optimization**: Interactive `k` & spacing controls, purple numbered station markers, marginal gains, and site explainability.
6. **Algorithm Performance**: Dijkstra vs A* latency/explored-nodes charts and NetworkX verification status.
7. **Before / After**: Synchronized side-by-side baseline vs optimized maps and ward-level improvement breakdown.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run unit, property/NetworkX reference, and API schema tests
pytest -v

# Run offline Dijkstra vs A* vs NetworkX benchmark
python -m scripts.benchmark_algorithms

# Start the FastAPI + GoldenHour AI dashboard server
uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```
