# GoldenHour AI — Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **emergency road-access gaps** across Bengaluru's road network and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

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

## Quickstart (Python 3.11+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

pytest                                  # correctness, acceptance and API tests
python -m scripts.benchmark_algorithms  # stored results shown on the Algorithms page
python -m scripts.precompute            # headline metrics + data/processed artifacts
uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

The first start downloads OpenStreetMap data. If Overpass is unreachable, a
**synthetic** fallback mesh is built and cached; the header then says
"Fallback Mesh". Retry live data with `python -m src.data.city_loader`.

Settings (radius, speeds, curated hospital and population CSVs, traffic
multipliers) are in [config/default.toml](config/default.toml).

## Example output (live OpenStreetMap, 10 km around central Bengaluru)

72 hospitals tagged `emergency=yes`, 9.285M people (built-in ward estimates, not
census data), 10-minute target, **peak scenario** (assumed 1.35x travel-time
multiplier), ambulance-reach mode. Reproduce with
`python -m scripts.precompute --scenario peak`.

| Metric | Baseline | +1 station | +3 stations |
|---|---:|---:|---:|
| Population within 10 min | 8,979,265 | 9,110,695 | 9,251,462 |
| Coverage % | 96.71 | 98.12 | 99.64 |
| Weighted mean time (min) | 4.58 | 4.45 | 4.34 |
| p90 time (min) | 7.96 | 7.64 | 7.40 |

Under the free-flow `normal` scenario this area is already ~99.7% covered at 10
minutes and 100% at 20, so there is little to optimise. That is a property of the
model and data (OSM speed limits, dense hospital tagging), not a bug.

See [docs/architecture.md](docs/architecture.md) for the model, complexity and
limitations, and [docs/demo_script.md](docs/demo_script.md) for the walkthrough.
