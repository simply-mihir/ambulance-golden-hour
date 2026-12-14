# Architecture and model

```text
OpenStreetMap roads + hospitals ─┐   (or synthetic fallback mesh)
Ward population points / CSV ────┼─> src/data  ──> RoadGraph (adjacency lists)
config/default.toml ─────────────┘                      │
                    src/algorithms: heap, Dijkstra, A*, multi-source, greedy coverage
                                                        │
                    src/api (FastAPI, cached plans) ── scripts/precompute -> data/processed
                                                        │
                    web-app/ (React dashboard, served at /app/)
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

## Siting method

1. Candidates: up to 250 nodes from the largest underserved clusters, at least 1 km apart.
2. Each candidate's coverage set comes from a time-limited Dijkstra; coverage is a monotone submodular function.
3. Lazy greedy (CELF) gives the nested plan. For the displayed k a 1-swap local search replaces any chosen site
   by a better outside candidate until none helps.
4. Upper bound: for any set S, OPT <= f(S) + the k largest marginal gains over S. The tightest bound over
   all prefixes of the chosen sites is reported, so "certified fraction of optimum" is a proven lower bound on
   achieved / best possible over the same candidates.
5. Equity: weights `1 + lambda * (1 - ward coverage)` (lambda in `config/default.toml`) change what is
   maximised; reported gains stay in people.

## Limitations

- Times are estimated road travel times, not ambulance response times. Dispatch delay, the share of time bases are
  busy, and a calibrated traffic multiplier are inputs you supply; live traffic and crew rosters are not modelled.
  The busy model treats bases independently and sends a call to the next-nearest base; it does not simulate queues.
- What a hospital can treat is graded by evidence (confirmed, tagged, name, probable) in `src/data/capability.py`; see
  [hospital_capability_requirements.md](hospital_capability_requirements.md). 14 non-emergency facilities (labs, dental,
  eye, cosmetic, oncology, primary care) are excluded from the ambulance network.
- Hospital capacity enters only as people per bed (from a curated list) and an optional minimum-bed filter; it is not occupancy.
- Population is WorldPop 2020 modelled estimates (100 m, building-constrained), not a census count.
- Wards are OSM polygons and may differ from official boundaries; about 2.4% of people lie outside every polygon.
- Hospitals come from the community-maintained OSM `emergency=yes` tag ([sensitivity.md](sensitivity.md)).
- `peak` is an assumed 1.35x multiplier; [sensitivity.md](sensitivity.md) and [robustness.md](robustness.md)
  show 0.85x to 2.0x and the spread across scenarios.
- The 25 km boundary excludes hospitals just outside it, so edge-ring coverage is understated
  ([robustness.md](robustness.md)). The overview therefore also reports the core area (within 15 km), and the
  `core_underserved` strategy only sites stations there. Edge sites say where attention is needed, not exact locations.
- Dispatch delay is a single user-set number of minutes subtracted from the target; crew availability is not modelled.
- The optimality certificate is relative to the candidate set, not to every road node.
- Hospital access and ambulance reach differ at k = 0 (one-way streets, hospitals assumed to be bases).
- One city per running service. `scripts/new_city.py` scaffolds the config for another, but its data must be built (slow). A snapshot makes setup take about a minute and 1 GB; rebuilding the OSM extract from scratch
  is slow and peaks near 2 GB.

## A* heuristic

`h(v) = max(haversine / max speed, ALT bound)`. The ALT bound uses six landmarks and the
triangle inequality, so it never overestimates and stays consistent. On the 274k-node graph
it cuts expanded nodes about 7.5x against Dijkstra.

## Deviations from the handoff package

- Dashboard is one HTML file with Leaflet and hand-drawn charts, not Next.js.
- Station siting is greedy on 1 km-resolution population, so site coordinates are
  road nodes near population clusters, not engineering-grade locations.
- Code lives in `src/` rather than the suggested `backend/` + `frontend/` layout.
- Graph is adjacency lists, not compressed offset arrays.
- Artifacts are JSON, GeoJSON and CSV, not Parquet. The API computes in memory at
  startup and does not read these files.
- Config is TOML (standard library) instead of YAML.
- Candidate strategies are `underserved_population`, `top_population_nodes`, `equity_weighted` and
  `core_underserved`; major-road and public-facility strategies are not implemented.

## Memory

The road graph is the largest object. As dicts of tuples it cost about 280 bytes per edge (430 MB for 677k edges). The
snapshot loader now builds a read-only `CompactRoadGraph`: compressed-sparse-row arrays (`array` module) in the same
edge order, so searches, tie-breaking and results are unchanged, behind the same `nodes`, `adj`, `rev_adj` and
`neighbors` interface. A test compares it with the dict graph edge for edge. Further savings: the multi-source search no
longer builds a parent map nobody reads, `osmnx` is imported only when rebuilding from OpenStreetMap, and landmarks reuse
the graph's node index. Startup memory fell from about 670 MB to 320 MB.

`GOLDENHOUR_LOW_MEMORY=1` additionally bounds the result caches (memoised answers 128 to 24, coverage maps 64 to 2,
capability distances 64 to 3, one cached hospital baseline) and skips the background warm-up. Cost: views not yet opened
take a few seconds to compute the first time (about 5 s for the busy-ambulance view, 8 to 17 s for a new capability or
target on one core).

