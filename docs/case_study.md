# Case study: where should Bengaluru put its next ambulance stations?

## 1. Problem

Survival after major trauma or cardiac arrest depends on how fast care arrives. Planners need to know
**who cannot be reached within a target time** (the "golden hour" target used here is 10 minutes of travel),
and **where new ambulance bases would help most**. The question is a facility-location problem on a real
road network, with real population, and with honest uncertainty about traffic.

## 2. Approach at a glance

```mermaid
flowchart LR
    OSM[OpenStreetMap<br/>roads, hospitals, wards] --> L[Loader + offline snapshot]
    WP[WorldPop 100 m<br/>population] --> L
    L --> G[Road graph<br/>274k nodes, 677k edges]
    G --> MS[Multi-source Dijkstra<br/>time to nearest base]
    MS --> COV[Coverage by target,<br/>scenario and delay]
    COV --> OPT[Siting: lazy greedy + swaps<br/>+ certified upper bound]
    OPT --> API[FastAPI CityService]
    COV --> API
    API --> R[React dashboard<br/>/app]
    API --> S[Streamlit dashboard]
```

Everything below the data loader is implemented from scratch (indexed min-heap, Dijkstra, A\* with ALT
landmarks, multi-source Dijkstra, CELF greedy). NetworkX is used only as an independent check in the tests
and the benchmark, which report zero cost mismatches.

## 3. Method

1. **Travel times.** A reversed-graph multi-source search gives each home its time to the nearest hospital
   (*hospital access*). A forward search from every base gives the time to reach each home (*ambulance reach*).
   A congestion scenario multiplies every time by a constant; a dispatch delay is subtracted from the target.
2. **Coverage.** A person is covered if their time is within the budget. Population comes from the WorldPop
   100 m grid, each cell assigned to its nearest road node.
3. **Siting.** Up to 250 well-spaced candidate nodes are drawn from underserved areas. Coverage is monotone
   and submodular, so lazy greedy (CELF) is within 1 - 1/e of optimal; a 1-swap local search then removes
   greedy's classic mistakes. For any chosen set S, OPT <= f(S) + the sum of the k largest marginal gains, which
   gives a proven "at least X% of the best possible" figure for every plan.
4. **Fairness.** An optional objective weights people by `1 + lambda * (1 - ward coverage)`, so poorly covered
   wards count more. Reported gains remain real people.
5. **Edge effects.** Hospitals just outside the study area are not modelled, so the outer ring looks worse than
   it is. Results are therefore reported for the whole area and for the core (within 15 km), and a
   `core_underserved` strategy places stations only in the core.

## 4. Results (10-minute target, peak congestion, 25 km area, 13.4 M people)

| | Whole area | Core (within 15 km) |
|---|---:|---:|
| Covered today (ambulance reach) | 84.0% | 93.9% |
| With 1 new station | 86.8% | 96.1% |
| With 3 new stations | 89.7% | 97.8% |

- Three well-placed stations bring about **765,000 more people** inside the window (11.28 M to 12.04 M) and cut the
  90th-percentile travel time from 12.5 to 10.2 minutes.
- Under normal (uncongested) traffic the core is already 99.3% covered, so the problem is a peak-hour problem.
- The 15 to 25 km ring is only 23.0% covered at peak. That is partly real (sparse hospitals on the periphery) and
  partly an artefact of hospitals beyond the boundary; both statements are in the robustness study.
- The plan is provably at least 80% of the best possible coverage over the candidate set. The equity objective gives up
  about 0.1 percentage points of coverage and lowers the number of people living in wards below 80% coverage
  (981 thousand against 1.04 million with three stations).
- Across 25 combinations of congestion and missing hospitals, baseline coverage ranges from 72% to 91% and three stations
  always help (+3 to +8 points). The peak-scenario sites keep 90% of each scenario's best gain on average
  ([robustness.md](robustness.md), [sensitivity.md](sensitivity.md)).
- A* with ALT landmarks expands about 7.5x fewer nodes than Dijkstra (4.2x median speedup in time) with identical costs.

## 5. Limitations (read these before quoting a number)

- Times are road-network estimates under an assumed congestion multiplier, not measured response times. Peak is
  an assumed 1.35x, and the sensitivity study shows what 0.85x to 2.0x does.
- Population is a modelled 2020 estimate, not a census. Wards and hospitals are community-edited OSM data;
  about 2.4% of people lie outside every ward polygon.
- Hospital capacity: with a curated list the Hospitals page shows people per bed and a minimum-bed filter can drop small
  facilities, but this is a load indicator, not live occupancy. The repository ships no bed counts, so it is empty by default.
- The optimality certificate is relative to the 250 candidate sites, not every road node. Exact site locations are
  fragile across scenarios (the same site is re-chosen in 20 to 40% of scenarios), but the coverage gain is not
  (90% of the best gain is kept on average).
- Proposed stations are ambulance bases, so they do not change *hospital access*.
- Whether a hospital can treat a given emergency is graded by evidence, not certified. 33 hospitals were confirmed from
  their own websites and 63 of 96 have no official evidence, giving a range per emergency type of 45% to 63% (confirmed
  only) up to about 78% (every large hospital assumed capable) of people within 10 minutes of a capable hospital. See [hospital_capability_requirements.md](hospital_capability_requirements.md).
- Dispatch delay and the busy share are single numbers you set, not distributions. Ambulance availability is modelled as
  "nearest base busy, so use the next-nearest" with independent bases; queues and simultaneous calls are not simulated.
- Peak traffic is an assumed multiplier until observed trips are supplied: `scripts/calibrate_traffic.py` then adds a
  measured scenario. The repository ships a calibration from public BMTC bus GPS data (x3.19, a pessimistic bound because buses stop); ambulance or taxi trips would be better.

## 6. What a real deployment would add

Observed trips (to calibrate the measured scenario), a verified hospital capability list (services, beds), call-volume data to set
the busy share (via Erlang-B), and a validation against historical response times. The model already accepts all three.

## 7. Reproducing it

```bash
pip install -r requirements.txt
pytest                                   # Python tests
python -m scripts.precompute --scenario peak
uvicorn src.api.app:app                  # dashboards at / and /app/
cd web-app && npx playwright test        # browser tests
```
