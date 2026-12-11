# Architecture and model

```text
OpenStreetMap roads + hospitals ─┐   (or synthetic fallback mesh)
Ward population points / CSV ────┼─> src/data  ──> RoadGraph (adjacency lists)
config/default.toml ─────────────┘                      │
                    src/algorithms: heap, Dijkstra, A*, multi-source, greedy coverage
                                                        │
                    src/api (FastAPI, cached plans) ── scripts/precompute -> data/processed
                                                        │
                    src/web/index.html (Leaflet dashboard)
```

## Two modes, kept separate

| Mode | Direction | Used for |
|---|---|---|
| `hospital_access` | location → nearest hospital (reversed-graph search) | k = 0 views, hospital catchments |
| `ambulance_reach` | start point → location (forward search) | station siting, before/after, any k > 0 view |

`ambulance_reach` assumes existing hospitals are also existing ambulance bases.
Its k = 0 baseline can differ from `hospital_access` on one-way streets, and the
optimization curve always uses `ambulance_reach`.

Traffic scenarios multiply every travel time by a configured constant, so routes
do not change between scenarios. They are assumptions, not measured traffic.

## Complexity

| Operation | Cost |
|---|---|
| Heap push / pop / decrease-key | O(log n) |
| Dijkstra, A*, multi-source | O((V + E) log V) |
| Candidate reach sets (C candidates, truncated search) | O(C (V + E) log V) worst case |
| Greedy selection | O(k × total reach-set size) |
| Nearest-node snap | O(V) linear scan |

## Limitations

- Times are estimated road travel times, not ambulance response times. No dispatch
  delay, vehicle availability, live traffic or hospital capacity is modelled.
- Population is WorldPop 2020 modelled estimates (100 m, building-constrained), not a
  census count. Each cell is placed on its nearest road node.
- Wards are OSM polygons and may differ from official boundaries. About 2.4% of people lie
  outside every polygon and are not ranked.
- Hospitals come from the OSM `emergency=yes` tag, which is community-maintained.
  [sensitivity.md](sensitivity.md) shows the effect of missing hospitals (removing 25% moves
  peak coverage from 87.0% to 84.6%). Supply `hospitals.curated_csv` for a vetted list.
- OSM speeds are close to free flow. `peak` is an assumed 1.35x multiplier, not measured
  congestion; the sensitivity table covers 0.85x to 2.0x. Compare scenarios rather than
  trusting absolute minutes.
- Hospital access and ambulance reach differ at k = 0 because of one-way streets and the
  assumption that hospitals are ambulance bases. They are reported as separate modes.
- Single city. The first build downloads OSM data and peaks near 2 GB of RAM (about 3 minutes
  once OSM responses are cached); the running server uses about 0.8 GB.

## A* heuristic

`h(v) = max(haversine / max speed, ALT bound)`. The ALT bound uses six landmarks and the
triangle inequality, so it never overestimates and stays consistent. On the 211k-node graph
it cuts expanded nodes about 9x against Dijkstra.

## Deviations from the handoff package

- Dashboard is one HTML file with Leaflet and hand-drawn charts, not Next.js.
- Station siting is greedy on 1 km-resolution population, so site coordinates are
  road nodes near population clusters, not engineering-grade locations.
- Code lives in `src/` rather than the suggested `backend/` + `frontend/` layout.
- Graph is adjacency lists, not compressed offset arrays.
- Artifacts are JSON, GeoJSON and CSV, not Parquet. The API computes in memory at
  startup and does not read these files.
- Config is TOML (standard library) instead of YAML.
- Candidate strategies are `underserved_population` and `top_population_nodes`;
  major-road and public-facility strategies are not implemented.
