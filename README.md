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

The first start downloads OpenStreetMap data (about 5 to 30 minutes and 2 GB of RAM for the 18 km area; cached afterwards). If Overpass is unreachable, a
**synthetic** fallback mesh is built and cached; the header then says
"Fallback Mesh". Retry live data with `python -m src.data.city_loader`.

Settings (radius, speeds, curated hospital and population CSVs, traffic
multipliers) are in [config/default.toml](config/default.toml).

## Data

- Roads and hospitals: OpenStreetMap via OSMnx (18 km around central Bengaluru, 94
  facilities tagged `emergency=yes`). Speeds are OSM tags or the fallback table in the config.
- Population: [WorldPop](https://www.worldpop.org) 2020 100 m building-constrained grid for
  India (CC BY 4.0), turned into `data/population/cells.csv` by
  `python -m scripts.fetch_population`. Each 100 m cell goes to its nearest road node. The raw
  raster (531 MB) goes in `data/raw/` and is not committed.
- Wards: 541 OSM ward polygons, with village polygons where no ward exists
  (`data/population/wards.geojson`). Each road node takes the polygon it lies in. About 2.4%
  of people fall outside every polygon; they are counted in totals but not ranked.
- If OpenStreetMap cannot be reached the loader stops with an error. Set
  `roads.allow_synthetic_fallback = true` only for an offline demo with made-up roads.

## Example output (live data, 10 min target, peak scenario)

12.46M represented people, ambulance-reach mode, assumed 1.35x peak multiplier.
Reproduce with `python -m scripts.precompute --scenario peak`.

| Metric | Baseline | +1 station | +3 stations |
|---|---:|---:|---:|
| Population within 10 min | 11,023,049 | 11,366,398 | 11,724,946 |
| Coverage % | 88.48 | 91.23 | 94.11 |
| Weighted mean time (min) | 5.30 | 5.10 | 4.87 |
| p90 time (min) | 10.59 | 9.57 | 8.65 |

Hospital access (location to nearest hospital, no new stations) is 86.97% within 10
minutes in the same scenario. With free-flow speeds the baseline is 96.36% and three
stations reach 98.46%. [docs/sensitivity.md](docs/sensitivity.md) shows how these move
with the congestion multiplier and with hospitals missing from the OSM list.

Benchmark on the full graph (211k nodes): A* with ALT landmarks expands about 11.8k nodes
per query against 103k for Dijkstra, a median 5.3x speedup, with 0 cost mismatches against
Dijkstra and NetworkX.

See [docs/architecture.md](docs/architecture.md) for the model, complexity and
limitations, and [docs/demo_script.md](docs/demo_script.md) for the walkthrough.
