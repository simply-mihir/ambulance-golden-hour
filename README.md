# GoldenHour AI — Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **emergency road-access gaps** across Bengaluru's road network and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

## Core Algorithms (Implemented from Scratch, Zero `heapq`)
- **Indexed Binary Min-Heap** ([src/algorithms/min_heap.py](src/algorithms/min_heap.py)) — array-backed indexed heap with O(log n) `push`, `pop_min`, and `decrease_key`.
- **Dijkstra's Algorithm & A\*** ([src/algorithms/shortest_path.py](src/algorithms/shortest_path.py)) — point-to-point shortest-time routing with an admissible Haversine travel-time heuristic, edge-length tracking, and node/edge instrumentation.
- **Multi-Source Dijkstra** ([src/algorithms/multi_source.py](src/algorithms/multi_source.py)) — simultaneous wave expansion from all existing hospitals/stations to compute city-wide response times and catchments.
- **Population-Weighted Analytics** ([src/algorithms/analytics.py](src/algorithms/analytics.py)) — population-weighted mean, median, p90, 4-tier travel-time bands (`0-10`, `10-20`, `20-30`, `30+`), ward rankings, and hospital catchments.
- **Station siting** ([src/algorithms/station_placement.py](src/algorithms/station_placement.py)) — lazy-greedy (CELF) maximum coverage, then a 1-swap local search that escapes greedy's classic traps, and a **certified upper bound** on the best possible coverage over the same candidates (so every plan reports "at least X% of optimal"). An optional **equity-weighted** objective up-weights people in poorly covered wards. Gains are always reported in real people.
- **Offline Benchmark Suite** ([scripts/benchmark_algorithms.py](scripts/benchmark_algorithms.py)) — compares custom Dijkstra, custom A*, and NetworkX reference shortest paths across random OD queries.

## 7-Page Dashboard (`http://127.0.0.1:8000`)
1. **Overview**: Executive KPIs, response-time surface map, coverage bands, and clickable optimization impact chart.
2. **Coverage Map**: Interactive click-to-route map (A* vs Dijkstra), layer toggles, and threshold slider.
3. **Population Analytics**: Travel-time histogram, coverage donut, and sortable underserved wards table.
4. **Hospital Accessibility**: Hospital catchment map & comparison table (with capacity interpretation caveat).
5. **Station Optimization**: Interactive `k` & spacing controls, purple numbered station markers, marginal gains, and site explainability.
6. **Algorithm Performance**: Dijkstra vs A* latency/explored-nodes charts and NetworkX verification status.
7. **Before / After**: Synchronized side-by-side baseline vs optimized maps and ward-level improvement breakdown.

## Three front ends, one engine

- **HTML dashboard** (`uvicorn`, port 8000): the original 7-page Leaflet interface, unchanged.
- **React dashboard** ([web-app/](web-app), served at `http://127.0.0.1:8000/app/` once the API is running): a
  dark-and-light analytics layout (Vite, React, TypeScript, Tailwind v4, Framer Motion, Phosphor icons,
  Leaflet; Geist fonts). A grey map with red demand blobs sits behind frosted stat cards, with a ward table,
  travel-time chart, station siting with the optimality certificate, hospital catchments, a live route finder
  and the study write-ups. The built bundle is committed in `web-app/dist`; to change it run
  `cd web-app && npm install && npm run build` (`npm run dev` proxies `/api` to port 8000).
- **Streamlit dashboard** (`streamlit run dashboard/streamlit_app.py`): a second front end over the same
  `CityService`, so every figure matches. Pages: overview, coverage map, station siting (with optimality
  certificate and fairness table), wards and equity, hospitals, algorithms with a live route finder, and an
  assumptions page that embeds the sensitivity and robustness studies.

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

The repository ships a compact road-network snapshot ([data/snapshot](data/snapshot), 7.6 MB,
OpenStreetMap extract) and the population and ward files, so a fresh clone needs **no downloads**. The
first start builds the processed dataset in about 45 seconds and peaks near 0.7 GB of RAM; later starts load a
cache. To refresh from live OpenStreetMap run `python -m scripts.build_snapshot` (about 3 minutes once OSM
responses are cached, 30+ minutes cold). If the snapshot is deleted and Overpass is unreachable the loader stops
with an error; it never silently substitutes made-up roads.

```bash
pip install -r requirements.txt
streamlit run dashboard/streamlit_app.py      # Streamlit dashboard on :8501
```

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
| Population within 10 min | 11,021,872 | 11,365,221 | 11,724,583 |
| Coverage % | 88.47 | 91.22 | 94.11 |
| Weighted mean time (min) | 5.30 | 5.11 | 4.87 |
| p90 time (min) | 10.60 | 9.57 | 8.65 |

Hospital access (location to nearest hospital, no new stations) is 86.97% within 10
minutes in the same scenario. With free-flow speeds the baseline is 96.36% and three
stations reach 98.46%. [docs/sensitivity.md](docs/sensitivity.md) shows how these move
with the congestion multiplier and with hospitals missing from the OSM list.

### How far to trust these numbers

- **Siting quality is certified.** For three stations the plan is provably at least 80% of the best possible
  coverage over the 250 candidate sites (the bound is conservative; swap refinement improves greedy by 2 to 3%
  at k=8). The equity objective costs 0.1 to 0.3 percentage points of headline coverage and moves people out of
  under-served wards (at k=5, 333k instead of 482k people live in wards below 80% coverage; at k=8, 202k instead of 276k).
- **The study-area edge matters.** People within 12 km are about 99% covered already; most of the uncovered
  12.5% live in the outer ring, where hospitals just outside the 18 km extract are not modelled
  ([docs/robustness.md](docs/robustness.md)). Read the headline as a conservative citywide figure and the
  recommended sites as "the periphery needs attention".
- **Ranges, not points.** Across 25 combinations of congestion (1.0 to 1.75x) and missing hospitals (up to 20%),
  baseline coverage spans 72 to 96% and three stations always help (+2 to +11 points). The peak-scenario sites
  keep 85% of each scenario's best gain on average (worst 58%).

Benchmark on the full graph (211k nodes): A* with ALT landmarks expands about 11.8k nodes
per query against 103k for Dijkstra, a median 5.3x speedup, with 0 cost mismatches against
Dijkstra and NetworkX.

See [docs/architecture.md](docs/architecture.md) for the model, complexity and
limitations, and [docs/demo_script.md](docs/demo_script.md) for the walkthrough.
