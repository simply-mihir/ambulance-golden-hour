# GoldenHour AI — Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **emergency road-access gaps** across Bengaluru's road network (a 25 km study area) and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

## Live demo

| Dashboard | Link | Hosted on |
|---|---|---|
| React dashboard and API | https://goldenhour-api-o4lb.onrender.com/app/ | Render, free plan |
| Streamlit dashboard | https://goldenhour-bengaluru.streamlit.app | Streamlit Community Cloud |

Both run the committed snapshot, so what you see is what a fresh clone produces. Free hosting has limits worth knowing:

- The Render instance has 512 MB and a fraction of a CPU. Computing the default views there used to exceed the memory
  limit (Render restarted the instance every 10 to 20 minutes and wiped its caches). Those views are now precomputed
  and committed in `data/precomputed/` (every travel-time target and traffic scenario, 0 or 3 new stations, all
  capability views), so a cold start answers them from disk in milliseconds at about 290 MB. Other combinations are
  computed on demand, one at a time. After changing code, configuration or data, run
  `python -m scripts.precompute_responses` (about 12 minutes) and commit the result; a test fails until you do, and
  stale files switch themselves off rather than serve wrong numbers. An external cron job (cron-job.org) pings `/health` every 10 minutes so it does not sleep.
  The Streamlit app is pinged every 3 hours the same way; Streamlit
  Cloud may still hibernate an app that nobody opens in a browser, and one click on its wake button restores it. A setting combination nobody has opened yet is computed on demand, which can take one to
  two minutes the first time and is instant after that.
- Streamlit Community Cloud hibernates an app after about 12 idle hours; click the wake button on the page.
- The hospital-capability results are a range until the remaining hospitals are verified (see
  [Which hospital can treat which emergency](#which-hospital-can-treat-which-emergency)).

## Core Algorithms (Implemented from Scratch, Zero `heapq`)
- **Indexed Binary Min-Heap** ([src/algorithms/min_heap.py](src/algorithms/min_heap.py)) — array-backed indexed heap with O(log n) `push`, `pop_min`, and `decrease_key`.
- **Dijkstra's Algorithm & A\*** ([src/algorithms/shortest_path.py](src/algorithms/shortest_path.py)) — point-to-point shortest-time routing with an admissible Haversine travel-time heuristic, edge-length tracking, and node/edge instrumentation.
- **Multi-Source Dijkstra** ([src/algorithms/multi_source.py](src/algorithms/multi_source.py)) — simultaneous wave expansion from all existing hospitals/stations to compute city-wide response times and catchments.
- **Population-Weighted Analytics** ([src/algorithms/analytics.py](src/algorithms/analytics.py)) — population-weighted mean, median, p90, 4-tier travel-time bands (`0-10`, `10-20`, `20-30`, `30+`), ward rankings, and hospital catchments.
- **Station siting** ([src/algorithms/station_placement.py](src/algorithms/station_placement.py)) — lazy-greedy (CELF) maximum coverage, then a 1-swap local search that escapes greedy's classic traps, and a **certified upper bound** on the best possible coverage over the same candidates (so every plan reports "at least X% of optimal"). An optional **equity-weighted** objective up-weights people in poorly covered wards. Gains are always reported in real people.
- **Compact road graph** ([src/algorithms/graph.py](src/algorithms/graph.py)) — the 677k-edge network is stored in flat arrays (CSR) with the same interface and edge order as the dict graph, cutting its memory from about 430 MB to 115 MB with identical results (a test compares the two edge for edge).
- **Offline Benchmark Suite** ([scripts/benchmark_algorithms.py](scripts/benchmark_algorithms.py)) — compares custom Dijkstra, custom A*, and NetworkX reference shortest paths across random OD queries.

## Dashboard pages (`http://127.0.0.1:8000/app/`)
1. **Overview**: headline coverage, response-time map, coverage bands and the impact of adding stations.
2. **Station siting**: choose how many stations to add (and the siting objective), see marginal gains, the optimality certificate and a before / after map.
3. **Wards**: coverage by ward, sortable, with CSV export.
4. **Hospitals**: catchment map and comparison table (with the capacity caveat).
5. **Capability**: which hospitals can treat each of eight emergency types, how far people are from one, and a click-to-check patient location.
6. **Algorithms**: Dijkstra vs A* latency and explored nodes, benchmark status and a live route finder.
7. **Report**: a one-page summary that prints or saves as a PDF.
8. **Assumptions**: the stated limits and data sources.

## Two front ends, one engine

- **React dashboard** ([web-app/](web-app), served at `http://127.0.0.1:8000/app/` once the API is running): a
  dark-and-light analytics layout (Vite, React, TypeScript, Tailwind v4, Framer Motion, Phosphor icons,
  Leaflet; Geist fonts). A grey map with red demand blobs sits behind frosted stat cards, with a ward table,
  travel-time chart, station siting with the optimality certificate, hospital catchments, a live route finder
  and the study write-ups. A **Capability** page shows which hospitals can treat each emergency type. It also has a **shareable link** to any exact view (settings live in the URL), a
  synchronised **before / after** map, a **dispatch-delay** control, **dark mode**, keyboard-operable charts and a
  one-page **Report** that prints or saves as a PDF. The built bundle is committed in `web-app/dist`; to change it run
  `cd web-app && npm install && npm run build` (`npm run dev` proxies `/api` to port 8000).
- **Streamlit dashboard** (`streamlit run dashboard/streamlit_app.py`): a second front end over the same
  `CityService`, so every figure matches. Pages: overview, coverage map, station siting (with optimality
  certificate and fairness table), wards and equity, hospitals, algorithms with a live route finder, and an
  emergency-capability page, and an assumptions page that embeds the sensitivity and robustness studies.

## Quickstart (Python 3.11+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

pytest                                  # 49 correctness, acceptance, capability and API tests
python -m scripts.benchmark_algorithms  # stored results shown on the Algorithms page
python -m scripts.precompute            # headline metrics + data/processed artifacts
uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

The repository ships a compact road-network snapshot ([data/snapshot](data/snapshot), 9 MB,
OpenStreetMap extract) and the population and ward files, so a fresh clone needs **no downloads**. The
first start loads the network and builds landmarks in about 10 seconds and uses roughly 350 MB of RAM; the API
pre-builds the plans for every target and scenario in the background (memory grows to roughly 800 MB or more as they are cached) so switching a
control does not wait on a cold plan. To refresh from live OpenStreetMap run `python -m scripts.build_snapshot` (about 3 minutes once OSM
responses are cached, 30+ minutes cold). If the snapshot is deleted and Overpass is unreachable the loader stops
with an error; it never silently substitutes made-up roads.

```bash
pip install -r requirements.txt
streamlit run dashboard/streamlit_app.py      # Streamlit dashboard on :8501
```

**Small hosts** (512 MB): set `GOLDENHOUR_LOW_MEMORY=1` (the Dockerfile and `render.yaml` do). It caps the result caches
and, instead of pre-building every combination, requests each page's default view once at startup; the API then idles near
320 MB and peaks near 390 MB, with identical results.

**Docker** (API and React dashboard, no downloads): `docker build -t goldenhour . && docker run -p 8000:8000 goldenhour`,
then open `http://127.0.0.1:8000/app/`.

**Deploying your own copy (free).**
- *Streamlit:* sign in at share.streamlit.io with GitHub, choose this repository, branch `main`, file
  `dashboard/streamlit_app.py`.
- *API and React dashboard:* on render.com choose New, then Blueprint, and point it at the repository; `render.yaml`
  creates one free Docker web service. Render does not redeploy on push here: use Manual Deploy, then Deploy latest
  commit. Point an external cron job (for example cron-job.org) at your service's `/health` every 10 minutes so the instance stays awake.
- Hugging Face Docker Spaces need a paid plan, and the API needs more than 512 MB without low-memory mode.

**Tests.** `pytest` runs the Python suite of 49 tests (algorithms, siting, capability model, compact graph, API contract). `cd web-app && npx playwright test`
drives the real dashboard in a browser (every page, shareable links, dispatch delay, dark mode, keyboard charts,
tooltip escaping, CSV safety); locally add `PW_CHANNEL=chrome PW_PYTHON=/path/to/.venv/bin/python` to use an
installed Chrome (15 browser tests). GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs both on every push.

**Your own data for the three biggest assumptions.** Each is an input, not a guess baked into the code:

- *Measured traffic.* Give it observed trips (GPS traces, taxi or ambulance logs; template in
  [data/templates/observed_trips_template.csv](data/templates/observed_trips_template.csv)) and run
  `python -m scripts.calibrate_traffic trips.csv --source "Fleet GPS, Nov 2026"`. It routes every trip on the
  model graph, takes the median of observed over modelled time, and the API then offers a **Measured** scenario
  next to free flow, normal and peak (with the spread and trips used). Without observed trips there is no
  measured scenario; nothing is invented. The repository ships one calibration, from the public BMTC bus GPS
  dataset of the CNI 2022 hackathon (1,205 source-destination pairs with observed times; 898 usable): buses run
  **3.19 times slower than the model's normal speeds** (middle half of trips 2.33 to 4.14). That is a pessimistic bound,
  not an ambulance speed, because buses stop and dwell; the dashboards label it so. Replace it with ambulance or taxi
  trips when you have them.
- *Hospital capacity.* Put bed counts and trauma levels in `hospitals.curated_csv`. The Hospitals page then shows
  people per bed for each catchment, and `hospitals.min_beds` can drop small facilities from the network.
  This is a load indicator, not live occupancy.
- *Ambulance availability.* The **Busy** control sets the chance that the nearest base is already out on a call;
  that call goes to the next-nearest base (a two-nearest-base search, about twice the cost of one). The overview
  shows expected coverage under that busy share. `erlang_b()` in
  [src/algorithms/analytics.py](src/algorithms/analytics.py) turns call volume, job length and fleet size into that
  probability.

### Which hospital can treat which emergency

The **Capability** page (and `/api/v1/capability/*`) answers the
question for eight emergency types: any acute emergency, major trauma, heart attack, stroke, childbirth, child
emergency, newborn emergency (needs a neonatal ICU) and serious burns (needs a burns unit). Each hospital's services are graded by evidence (`confirmed` curated file, `tagged` OpenStreetMap,
`name`, `probable` large hospital), the Evidence control shows how the answer moves as weaker evidence is dropped,
and a map click compares the nearest hospital with the nearest one that can actually treat the emergency. OSM
carries a speciality for only 15 of 96 hospitals (14 more hospitals, including Victoria, Aster CMI, Apollo, Narayana and Fortis sites, were added from [data/hospitals_extra.csv](data/hospitals_extra.csv)), so the hospitals that could treat each emergency were checked
against their own websites on 2026-12-13 and 33 are recorded as `confirmed`, each with source URLs, in
[data/capability/curated.csv](data/capability/curated.csv); 63 of the 96 hospitals have no official evidence and stay unverified
and flagged. The result is still a range, but a bounded one: counting only confirmed hospitals, 45% to 63% of people live
within 10 minutes (peak) of a hospital for each of the six core emergency types (53% for newborn, 38% for burns), against about 78% if every large hospital is assumed
capable (before verification, names and tags alone gave 5.6% for heart attacks and 12% for stroke). The full requirements, method, per-hospital results and limits are in
[docs/hospital_capability_requirements.md](docs/hospital_capability_requirements.md).

**Another city.** `python -m scripts.new_city mysuru "Mysuru" 12.2958 76.6394 --radius-km 12` writes
`config/cities/mysuru.toml` and prints the commands that build its data; point `GOLDENHOUR_CONFIG` at it.
A curated hospital list (with beds and trauma level, shown in the Hospitals page) goes in
`hospitals.curated_csv`; see [data/templates](data/templates).

Settings (radius, speeds, curated hospital and population CSVs, traffic
multipliers) are in [config/default.toml](config/default.toml).

## Data

- Roads and hospitals: OpenStreetMap via OSMnx (25 km around central Bengaluru, 96
  facilities tagged `emergency=yes`; 14 of them, such as labs and dental, eye and hair clinics, cannot receive an
  emergency patient and are left out, leaving 82). Speeds are OSM tags or the fallback table in the config.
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

13.43M represented people, 96 emergency-capable hospitals, ambulance-reach mode, assumed 1.35x peak multiplier, 25 km study area.
Reproduce with `python -m scripts.precompute --scenario peak`.

| Metric | Baseline | +1 station | +3 stations |
|---|---:|---:|---:|
| Population within 10 min | 11,279,093 | 11,653,007 | 12,043,725 |
| Coverage % (whole area) | 84.00 | 86.78 | 89.69 |
| Coverage % (core, within 15 km) | 93.92 | 96.11 | 97.78 |
| Weighted mean time (min) | 6.04 | 5.78 | 5.44 |
| p90 time (min) | 12.45 | 11.64 | 10.16 |

Hospital access (location to nearest hospital, no new stations) is 83.05% within 10
minutes in the same scenario. With free-flow speeds the baseline is 94.80% and three
stations reach 97.37%. [docs/sensitivity.md](docs/sensitivity.md) shows how these move
with the congestion multiplier and with hospitals missing from the OSM list. A call-handling
delay can be set in the dashboards; it shortens the travel budget minute for minute.

### How far to trust these numbers

- **Siting quality is certified.** For three stations the plan is provably at least 80% of the best possible
  coverage over the 250 candidate sites (the bound is conservative; swap refinement improves greedy by 2 to 3%
  at k=8). The equity objective costs about 0.1 percentage points of headline coverage and moves people out of
  under-served wards (at k=3, 981k instead of 1.04M people live in wards below 80% coverage).
- **The study-area edge matters, so both figures are shown.** People within 12 km are 98.6% covered already
  and within 15 km 93.9%; the 15 to 25 km ring is only 23.0% covered at peak because hospitals just outside the
  25 km extract are not modelled ([docs/robustness.md](docs/robustness.md)). The whole-area number is a
  conservative citywide figure, the core number is the fairer one for the city itself, and the `Core`
  siting strategy only places stations inside the core radius.
- **Ranges, not points.** Across 25 combinations of congestion (1.0 to 1.75x) and missing hospitals (up to 20%),
  baseline coverage spans 72 to 91% and three stations always help (+3 to +8 points). The peak-scenario sites
  keep 90% of each scenario's best gain on average (worst 65%).

Benchmark on the full graph (274k nodes, 40 random queries): A* with ALT landmarks expands about 16.6k nodes
per query against 124k for Dijkstra, a median 4.2x speedup, with 0 cost mismatches against
Dijkstra and NetworkX.

See [docs/case_study.md](docs/case_study.md) for the case-study write-up (problem, method, results,
limitations), [docs/architecture.md](docs/architecture.md) for the model, complexity and
limitations, and [docs/demo_script.md](docs/demo_script.md) for the walkthrough.

## Project status and known limits

The project is complete as a planning tool. What it does not claim, and what would need outside input:

- **Capability is evidence-graded, not certified, and the hospital list may be incomplete.** 33 hospitals are confirmed
  from their own websites (sources in [data/capability/curated.csv](data/capability/curated.csv)); the other 63 have no
  usable official source, and a few hospitals (for example Bowring and Lady Curzon, Indira Gandhi Institute of Child
  Health, Fortis Richmond Road, Command Hospital) were not added without an official statement. This is handled by
  telling the user rather than by pretending to be complete: every page of both dashboards says "Call the hospital before
  you travel", and each unverified hospital is flagged "not verified, call before travelling". Only phone calls would
  close the gap itself.
- **No live status.** Beds, specialists on duty and ambulance availability are not modelled; travel time is a road
  estimate under a chosen traffic scenario, not a dispatch time.
- **Clinical definitions are simplified** (for example "stroke" means a neurology service is listed) and should be reviewed
  by a clinician before any operational use.
- **One dashboard per audience.** The original single-file HTML dashboard was retired; the API redirects `/` to the React app at `/app/`.
- **Free hosting.** Render's free instance is pinged every 10 minutes by an external cron job so it stays awake, and
  Streamlit Cloud every 3 hours (best effort; a hibernated Streamlit app wakes with one click). After changing code under
  `src/`, redeploy Render manually and reboot the Streamlit app, which keeps old modules in memory.
