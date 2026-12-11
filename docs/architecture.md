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
- Built-in population figures are rough ward estimates spread evenly over the road
  nodes nearest each ward centroid. Supply `population.source_csv` for real data.
- No ward polygons are available, so the map shows ward centroids, not boundaries.
- OSM `amenity=hospital` includes facilities that may not take emergencies. Supply
  `hospitals.curated_csv` for a vetted list.
- The fallback mesh is synthetic. Results from it say nothing about Bengaluru.
- Live 10 km extract (default): OSM speeds are close to free flow, so coverage is
  ~99.7% at 10 min and 100% at 20 min in `normal`. Use the 5 and 10 minute targets
  or the `peak` scenario to see a siting problem. Peak is an assumed multiplier.
- Single city. Wards outside the extract are excluded and listed in `data_quality`.

## Deviations from the handoff package

- Dashboard is one HTML file with Leaflet and hand-drawn charts, not Next.js.
- Code lives in `src/` rather than the suggested `backend/` + `frontend/` layout.
- Graph is adjacency lists, not compressed offset arrays.
- Artifacts are JSON, GeoJSON and CSV, not Parquet. The API computes in memory at
  startup and does not read these files.
- Config is TOML (standard library) instead of YAML.
- Candidate strategies are `underserved_population` and `top_population_nodes`;
  major-road and public-facility strategies are not implemented.
