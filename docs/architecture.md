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
- Population is WorldPop 2020 modelled estimates on a 1 km grid, spread evenly over
  the road nodes in each cell. It is not a census count and ignores where within a
  cell people actually live.
- Ward statistics use OSM polygons. About 6% of people fall outside every polygon and
  are reported but not ranked. Ward boundaries in OSM may differ from official ones.
- OSM `emergency=yes` is a community tag; some real emergency departments may be
  untagged and some tagged ones may not take all cases. Supply `hospitals.curated_csv`
  for a vetted list.
- OSM speeds are close to free flow. `peak` is an assumed 1.35x multiplier, not
  measured congestion. Treat absolute minutes with caution and compare scenarios.
- Hospital access and ambulance reach can differ at k = 0 (one-way streets, and the
  assumption that hospitals are ambulance bases).
- The fallback mesh, used only when OSM is unreachable, is synthetic.
- Single city, and the first load needs about 2 GB of RAM at 18 km.
- A* is only about 1.2x faster than Dijkstra on this graph: the haversine heuristic
  is weak because the speed bound comes from the fastest road.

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
