<div align="center">

# GoldenHour AI

### Ambulance golden-hour coverage planning, capability-aware hospital access and certified station siting for Bengaluru

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20service-009688?logo=fastapi&logoColor=white)](src/api/app.py)
[![React](https://img.shields.io/badge/React-Vite%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)](web-app/)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)](dashboard/streamlit_app.py)
[![Pytest](https://img.shields.io/badge/pytest-61%20passing-0A9EDC?logo=pytest&logoColor=white)](tests/)
[![Playwright](https://img.shields.io/badge/Playwright-15%20browser%20tests-2EAD33?logo=playwright&logoColor=white)](web-app/e2e/smoke.spec.ts)
[![CI](https://github.com/simply-mihir/ambulance-golden-hour/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/simply-mihir/ambulance-golden-hour/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![Render](https://img.shields.io/badge/Live_API_%2B_React-Render-46E3B7?logo=render&logoColor=black)](https://goldenhour-api-o4lb.onrender.com/app/)
[![Streamlit demo](https://img.shields.io/badge/Live_Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://goldenhour-bengaluru.streamlit.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

<div align="center">

<img alt="Python" src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" height="34" /> <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white" height="34" /> <img alt="HTML5" src="https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white" height="34" /> <img alt="CSS3" src="https://img.shields.io/badge/CSS3-1572B6?style=for-the-badge&logo=css3&logoColor=white" height="34" /> <img alt="TOML" src="https://img.shields.io/badge/TOML-9C4221?style=for-the-badge&logo=toml&logoColor=white" height="34" /> <img alt="GeoJSON" src="https://img.shields.io/badge/GeoJSON-2E7D32?style=for-the-badge" height="34" />
<br />
<img alt="NumPy" src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white" height="34" /> <img alt="pandas" src="https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white" height="34" /> <img alt="Shapely" src="https://img.shields.io/badge/Shapely-2E7D32?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xMiAyIDIxIDguNSAxNy41IDIwSDYuNUwzIDguNVogTTEyIDYuMiA3IDkuOCA4LjggMTYuNWg2LjRMMTcgOS44WiIgZmlsbC1ydWxlPSJldmVub2RkIi8%2BPC9zdmc%2B&logoColor=white" height="34" /> <img alt="rasterio" src="https://img.shields.io/badge/rasterio-1B5E20?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgZmlsbD0id2hpdGUiPjxyZWN0IHg9IjIiIHk9IjIiIHdpZHRoPSI5IiBoZWlnaHQ9IjkiLz48cmVjdCB4PSIxMyIgeT0iMiIgd2lkdGg9IjkiIGhlaWdodD0iOSIgb3BhY2l0eT0iLjU1Ii8%2BPHJlY3QgeD0iMiIgeT0iMTMiIHdpZHRoPSI5IiBoZWlnaHQ9IjkiIG9wYWNpdHk9Ii41NSIvPjxyZWN0IHg9IjEzIiB5PSIxMyIgd2lkdGg9IjkiIGhlaWdodD0iOSIvPjwvZz48L3N2Zz4%3D&logoColor=white" height="34" /> <img alt="OSMnx" src="https://img.shields.io/badge/OSMnx-7EBC6F?style=for-the-badge&logo=openstreetmap&logoColor=black" height="34" /> <img alt="NetworkX" src="https://img.shields.io/badge/NetworkX-E65100?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIxLjgiIGZpbGw9Im5vbmUiPjxwYXRoIGQ9Ik0xMiA1IDUgMThNMTIgNWw3IDEzTTUgMThoMTRNMTIgNXY4Ii8%2BPC9nPjxnIGZpbGw9IndoaXRlIj48Y2lyY2xlIGN4PSIxMiIgY3k9IjUiIHI9IjMiLz48Y2lyY2xlIGN4PSI1IiBjeT0iMTgiIHI9IjMiLz48Y2lyY2xlIGN4PSIxOSIgY3k9IjE4IiByPSIzIi8%2BPGNpcmNsZSBjeD0iMTIiIGN5PSIxMyIgcj0iMi40Ii8%2BPC9nPjwvc3ZnPg%3D%3D&logoColor=white" height="34" /> <img alt="OpenStreetMap" src="https://img.shields.io/badge/OpenStreetMap-7EBC6F?style=for-the-badge&logo=openstreetmap&logoColor=black" height="34" /> <img alt="WorldPop" src="https://img.shields.io/badge/WorldPop-00897B?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIxLjgiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjkuNSIvPjxwYXRoIGQ9Ik0yLjUgMTJoMTlNMTIgMi41YzMgMyAzIDE2LjUgMCAxOU0xMiAyLjVjLTMgMy0zIDE2LjUgMCAxOSIvPjwvZz48ZyBmaWxsPSJ3aGl0ZSI%2BPGNpcmNsZSBjeD0iOCIgY3k9IjguNSIgcj0iMS40Ii8%2BPGNpcmNsZSBjeD0iMTUuNSIgY3k9IjEwIiByPSIxLjQiLz48Y2lyY2xlIGN4PSIxMSIgY3k9IjE1LjUiIHI9IjEuNCIvPjwvZz48L3N2Zz4%3D&logoColor=white" height="34" />
<br />
<img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" height="34" /> <img alt="Pydantic" src="https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white" height="34" /> <img alt="Uvicorn" src="https://img.shields.io/badge/Uvicorn-2094F3?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0xMiAyIDQgNnY2YzAgNSAzLjQgOC42IDggMTAgNC42LTEuNCA4LTUgOC0xMFY2Wm0tMSA2aDJ2NWgzbC00IDUtNC01aDNaIi8%2BPC9zdmc%2B&logoColor=white" height="34" /> <img alt="Streamlit" src="https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" height="34" /> <img alt="Plotly" src="https://img.shields.io/badge/Plotly-3F4F75?style=for-the-badge&logo=plotly&logoColor=white" height="34" />
<br />
<img alt="React" src="https://img.shields.io/badge/React-61DAFB?style=for-the-badge&logo=react&logoColor=black" height="34" /> <img alt="Vite" src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white" height="34" /> <img alt="Tailwind CSS" src="https://img.shields.io/badge/Tailwind%20CSS-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=black" height="34" /> <img alt="Framer Motion" src="https://img.shields.io/badge/Framer%20Motion-0055FF?style=for-the-badge&logo=framer&logoColor=white" height="34" /> <img alt="Leaflet" src="https://img.shields.io/badge/Leaflet-199900?style=for-the-badge&logo=leaflet&logoColor=white" height="34" /> <img alt="Phosphor Icons" src="https://img.shields.io/badge/Phosphor%20Icons-0EA5E9?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWpvaW49InJvdW5kIj48cGF0aCBkPSJNMTIgMyAyMC41IDcuNXY5TDEyIDIxbC04LjUtNC41di05WiIvPjxwYXRoIGQ9Ik0xMiAzdjE4TTMuNSA3LjUgMTIgMTJsOC41LTQuNSIgb3BhY2l0eT0iLjciLz48L2c%2BPC9zdmc%2B&logoColor=white" height="34" /> <img alt="Geist" src="https://img.shields.io/badge/Geist-334155?style=for-the-badge&logo=vercel&logoColor=white" height="34" /> <img alt="React Markdown" src="https://img.shields.io/badge/React%20Markdown-149ECA?style=for-the-badge&logo=markdown&logoColor=white" height="34" />
<br />
<img alt="pytest" src="https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white" height="34" /> <img alt="Playwright" src="https://img.shields.io/badge/Playwright-2EAD33?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgZmlsbD0id2hpdGUiPjxwYXRoIGQ9Ik0zIDVoOHYySDN6TTMgOWg4djJIM3oiIG9wYWNpdHk9Ii42Ii8%2BPHBhdGggZD0iTTEzIDRsOCAyLjUtMiA4LTgtMi41ek0xMiAxNWw4IDItMiA1LTgtMnoiLz48Y2lyY2xlIGN4PSI2IiBjeT0iMTciIHI9IjMuNSIvPjwvZz48L3N2Zz4%3D&logoColor=white" height="34" /> <img alt="Node.js" src="https://img.shields.io/badge/Node.js-339933?style=for-the-badge&logo=nodedotjs&logoColor=white" height="34" /> <img alt="npm" src="https://img.shields.io/badge/npm-CB3837?style=for-the-badge&logo=npm&logoColor=white" height="34" /> <img alt="Git" src="https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white" height="34" /> <img alt="GitHub" src="https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white" height="34" />
<br />
<img alt="Docker" src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" height="34" /> <img alt="GitHub Actions" src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white" height="34" /> <img alt="Render" src="https://img.shields.io/badge/Render-46E3B7?style=for-the-badge&logo=render&logoColor=black" height="34" /> <img alt="Streamlit Cloud" src="https://img.shields.io/badge/Streamlit%20Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" height="34" /> <img alt="cron-job.org" src="https://img.shields.io/badge/cron--job.org-1E88E5?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjkiLz48cGF0aCBkPSJNMTIgNi41VjEybDMuNSAyLjIiLz48L2c%2BPC9zdmc%2B&logoColor=white" height="34" /> <img alt="Mermaid" src="https://img.shields.io/badge/Mermaid-FF3670?style=for-the-badge&logo=mermaid&logoColor=white" height="34" /> <img alt="Markdown" src="https://img.shields.io/badge/Markdown-083FA1?style=for-the-badge&logo=markdown&logoColor=white" height="34" />

</div>

**Built for the Samsung Innovation Campus Coding & Programming Case Study.**

*A geospatial routing and facility-location system on a 274,000-node road graph: where an ambulance cannot reach people inside the golden window, which hospital can actually treat each emergency, and where the next ambulance stations should go. Every shortest-path routine is written from scratch, every plan carries a proof of how close to optimal it is, and every page says plainly what the model does not know.*

**[React dashboard and API](https://goldenhour-api-o4lb.onrender.com/app/)** · **[Streamlit dashboard](https://goldenhour-bengaluru.streamlit.app/)** · **[Demo videos](#demo-videos)** · **[Case study](docs/case_study.md)** · **[Architecture](docs/architecture.md)**

<img src="docs/images/overview.png" alt="GoldenHour React dashboard overview: coverage map with frosted stat cards" width="100%"/>

</div>

---

## Explore the dashboards

Two front ends run over the same engine, so every figure matches. Open either one, no install needed.

| | **React dashboard** | **Streamlit dashboard** |
|---|---|---|
| **Open** | [**goldenhour-api-o4lb.onrender.com/app**](https://goldenhour-api-o4lb.onrender.com/app/) | [**goldenhour-bengaluru.streamlit.app**](https://goldenhour-bengaluru.streamlit.app/) |
| **Best for** | The polished main experience: shareable links, before and after map, printable report | A sidebar-driven analysis view with the sensitivity and robustness studies embedded |
| **Built with** | React, Vite, TypeScript, Tailwind CSS v4, Framer Motion, Leaflet | Streamlit, Plotly |
| **Served by** | The FastAPI service itself, at `/app/` (the API root redirects there) | Streamlit Community Cloud, calling the same `CityService` in process |
| **Hosting** | Render free plan, Docker, 512 MB, low-memory mode | Streamlit Community Cloud free tier |
| **Pages** | Overview, Station siting, Wards, Hospitals, Capability, Algorithms, Report, Assumptions | Overview, Coverage map, Station siting, Wards and equity, Hospitals, Emergency capability, Algorithms, Assumptions |
| **Standout features** | Copy link to any exact view, synchronised before and after map, dark mode, keyboard-operable charts, one-page PDF report, loading signal while results compute | Optimality certificate with fairness table, live route finder, sensitivity and robustness studies on the Assumptions page |
| **Data** | Committed snapshot: 96 hospitals, 13.4 M people, 274k-node road graph | The same snapshot |
| **Cold start** | Default views answer from a committed precomputed store in milliseconds; an external cron job pings `/health` every 10 minutes so it stays awake | May hibernate after about 12 idle hours (pinged every 3 hours); one click on the wake button restores it |
| **First load of a new combination** | Computed on demand, one to two minutes, then instant | Computed on demand, then cached |
| **API** | [Interactive docs at `/docs`](https://goldenhour-api-o4lb.onrender.com/docs) | Not exposed |
| **Run locally** | `uvicorn src.api.app:app --port 8000`, then open `/app/` | `streamlit run dashboard/streamlit_app.py` |

---

## Contents

- [Explore the dashboards](#explore-the-dashboards)
- [At a glance](#at-a-glance)
  - [What this project demonstrates](#what-this-project-demonstrates)
- [Overview](#overview)
- [Live demos](#live-demos)
- [Demo videos](#demo-videos)
- [Dashboard tour](#dashboard-tour)
- [Key results](#key-results)
  - [How far to trust these numbers](#how-far-to-trust-these-numbers)
- [Architecture](#architecture)
- [Core algorithms](#core-algorithms)
- [Station siting method](#station-siting-method)
- [Which hospital can treat which emergency](#which-hospital-can-treat-which-emergency)
- [Traffic scenarios and calibration](#traffic-scenarios-and-calibration)
- [Data](#data)
- [Tech stack](#tech-stack)
- [Quickstart and commands](#quickstart-and-commands)
- [API reference](#api-reference)
- [Configuration](#configuration)
- [Performance and the precomputed store](#performance-and-the-precomputed-store)
- [Testing and CI](#testing-and-ci)
- [Deployment](#deployment)
- [Limitations and how they are handled](#limitations-and-how-they-are-handled)
- [Repository structure](#repository-structure)
- [Documentation index](#documentation-index)
- [License](#license)

---

## At a glance

| | |
|---|---|
| **Context** | Made for the Samsung Innovation Campus Coding & Programming Case Study |
| **Problem** | Survival after trauma or cardiac arrest depends on how fast care arrives. Which of Bengaluru's 13.4 million people cannot be reached inside a 10 minute target, which hospital can really treat their emergency, and where should new ambulance bases go? |
| **Result** | At peak traffic `84.0%` of people are inside 10 minutes of an ambulance base today (`93.9%` in the core). Three new stations raise that to `89.7%` (`97.8%` core), about `765,000` more people, and cut the slowest-10% travel time from `12.5` to `10.2` minutes |
| **Optimality** | Every siting plan reports a proven lower bound: the three-station plan is at least `80%` of the best possible coverage over the 250 candidate sites |
| **Capability** | Eight emergency types, 13 hospital capabilities, four evidence levels. Counting only confirmed hospitals, `45%` to `63%` of people are within 10 minutes of a hospital that can treat each core emergency, against about `78%` if every large hospital is assumed capable |
| **Algorithms** | Indexed binary min-heap, Dijkstra, A\* with ALT landmarks, multi-source Dijkstra, CELF greedy with 1-swap refinement, all written from scratch. A\* expands about `7.5x` fewer nodes than Dijkstra with `0` cost mismatches against NetworkX |
| **Front ends** | A React dashboard (Vite, TypeScript, Tailwind v4, Framer Motion, Leaflet) and a Streamlit dashboard, both over one `CityService` so every figure matches |
| **Honesty** | A measured-traffic scenario from public bus GPS data, evidence-graded capability, 63 of 96 hospitals flagged as unverified, and a standing "Call the hospital before you travel" notice on every page |
| **Quality** | 76 automated tests (61 `pytest`, 15 Playwright browser tests), CI on every push, a precomputed store that a test keeps in step with the code |
| **Delivery** | Docker, Render blueprint, Streamlit Cloud, cron keep-alives, a 512 MB low-memory mode |

### What this project demonstrates

| Area | Evidence in this repo |
|---|---|
| Algorithms and data structures | Array-backed indexed heap with `decrease_key`, Dijkstra, A\* with admissible ALT heuristic, multi-source search, lazy greedy submodular maximisation, a certified upper bound |
| Geospatial analysis | OpenStreetMap road graph, WorldPop 100 m population grid, ward polygons, population-weighted coverage and equity metrics |
| Operations research | Maximum-coverage facility location with an optimality certificate, an equity-weighted objective, a busy-ambulance (next-nearest base) model and Erlang-B |
| Honest modelling | Sensitivity and robustness studies, evidence ladder for hospital capability, calibrated traffic labelled as a pessimistic bound, edge-effect analysis |
| Software engineering | One `CityService`, a typed API, a compact CSR graph, a stale-checking precomputed store, unit, acceptance and browser tests |
| Product and UX | Shareable links to any exact view, before and after maps, dark mode, keyboard-operable charts, printable one-page report, loading signals, animated full-width layout |
| DevOps | Docker, Render on a 512 MB free instance, Streamlit Cloud, external cron keep-alives, CI that builds and browser-tests the real app |

---

## Overview

GoldenHour AI was made for the **Samsung Innovation Campus Coding & Programming Case Study**. It answers three planning questions for an emergency medical service, for any city whose roads, hospitals and population can be loaded:

1. **Who is out of reach?** For a chosen travel-time target (5, 10, 15, 20 or 30 minutes), traffic scenario and dispatch delay, what share of people can be reached, and which wards are worst served?
2. **Which hospital can treat this?** For eight emergency types, which hospitals qualify, how far are people from one, and how much of the answer depends on weak evidence?
3. **Where should new stations go?** For `k` new ambulance bases (up to 8), which road nodes add the most newly covered people, how much better could any plan possibly be, and what changes if poorly covered wards count more?

Key engineering and data-science pillars:

- **From-scratch graph algorithms.** The shortest-path stack (heap, Dijkstra, A\*, multi-source search) uses no `heapq` and no routing library. NetworkX is used only as an independent check in the tests and the benchmark.
- **Certified siting.** Coverage is monotone and submodular, so lazy greedy is within `1 - 1/e` of optimal; a 1-swap local search removes greedy's classic traps; and a conservative upper bound turns every plan into "at least X% of the best possible".
- **Capability-aware access.** The nearest hospital is not always the right one. A hospital's services are graded by evidence, the answer is shown at every evidence level, and a click-to-check tool compares the nearest hospital with the nearest one that can treat.
- **Calibrated, not invented, traffic.** Traffic scenarios are explicit multipliers, and a measured scenario is calibrated from 898 observed bus trips (a pessimistic bound, labelled as such).
- **Honest delivery.** The headline numbers come with a core-area figure, ranges across 25 scenarios, and a notice on every page that services and hours must be confirmed by phone.

> **Model in one line:** a person is covered if `travel time x congestion multiplier + dispatch delay <= target`, where travel time comes from a multi-source Dijkstra over the road graph.

The study area is a 25 km radius around central Bengaluru: 274,317 road nodes, 676,760 directed edges, 13,427,522 represented people and 96 emergency-capable hospitals.

---

## Live demos

The two dashboards are compared in [Explore the dashboards](#explore-the-dashboards) above.

Both run the committed snapshot, so what you see is what a fresh clone produces. Free hosting has limits worth knowing:

- The Render instance has 512 MB and a fraction of a CPU. The default views are precomputed and committed (see [Performance](#performance-and-the-precomputed-store)), so a cold start answers them from disk in milliseconds. Other combinations are computed on demand, one at a time, and the first one can take one to two minutes.
- An external cron job on cron-job.org pings `/health` every 10 minutes so Render does not sleep, and pings the Streamlit app every 3 hours. Streamlit Cloud may still hibernate an app nobody opens in a browser.
- Hospital-capability results are a range until the remaining hospitals are verified (see [capability](#which-hospital-can-treat-which-emergency)).

---

## Demo videos

**React dashboard** (48 s): coverage reach and access, station siting with the optimality certificate, wards, hospital catchments, the capability page across emergency types and evidence levels, the algorithms page, free-flow and measured traffic scenarios, then dark mode.

<div align="center">
<img src="docs/images/demo-react.gif" alt="React dashboard demo: overview, station siting, wards, hospitals, capability, algorithms, traffic scenarios and dark mode" width="100%"/>
</div>

**Streamlit dashboard** (55 s): the same engine in a sidebar-driven layout: overview, coverage map, siting, wards and equity, hospitals, emergency capability, algorithms, traffic scenarios and assumptions.

<div align="center">
<img src="docs/images/demo-streamlit.gif" alt="Streamlit dashboard demo: overview, coverage map, siting, wards, hospitals, capability, algorithms, scenarios and assumptions" width="100%"/>
</div>

---

## Dashboard tour

Both dashboards share the same engine and the same pages. The React dashboard lives at `/app/` (the API redirects `/` there) and is the main one.

| Page | What it answers |
|---|---|
| **Overview** | Headline coverage, a response-time map, coverage bands (0-10, 10-20, 20-30, 30+ min), the impact curve of adding stations, the worst wards, and the cumulative reach by minute |
| **Station siting** | Choose `k` and the siting strategy; see marginal gains, the recommended sites with the wards each helps, the optimality certificate and a before and after map |
| **Wards** | Coverage by ward, sortable, with CSV export (formula-injection safe) |
| **Hospitals** | Catchment map and comparison table, with the capacity caveat |
| **Capability** | Which hospitals can treat each of eight emergencies, how far people are from one, the evidence control, and a click-to-check patient location |
| **Algorithms** | Dijkstra vs A\* latency and explored nodes, benchmark status and a live route finder |
| **Report** | A one-page summary that prints or saves as a PDF |
| **Assumptions** | The stated limits, data sources and the sensitivity and robustness studies |

<table>
<tr>
<td width="50%"><b>Station siting</b>: sites, marginal gains and the optimality certificate<br/><img src="docs/images/siting.png" alt="Station siting page with recommended sites and the 80 percent certificate"/></td>
<td width="50%"><b>Capability</b>: who can treat a heart attack, and how the answer moves with evidence<br/><img src="docs/images/capability.png" alt="Capability page for heart attack with evidence levels"/></td>
</tr>
<tr>
<td width="50%"><b>Wards</b>: coverage by ward<br/><img src="docs/images/wards.png" alt="Wards table"/></td>
<td width="50%"><b>Hospitals</b>: catchments, largest first<br/><img src="docs/images/hospitals.png" alt="Hospital catchment list"/></td>
</tr>
<tr>
<td colspan="2"><b>Algorithms</b>: Dijkstra vs A\* with ALT landmarks, benchmark checks and a live route finder<br/><img src="docs/images/algorithms.png" alt="Algorithms page"/></td>
</tr>
</table>

**Controls on every page** (all live in the URL, so any view is a shareable link): travel-time target, number of new stations, siting strategy (`Most people`, `Equity`, `Densest`, `Core`), mode (`Reach` or `Access`), dispatch delay (0 to 3 minutes), busy share (0 to 30%), traffic scenario, emergency type and evidence level.

**React dashboard extras:** a grey map with red demand blobs behind frosted stat cards, a synchronised before and after map, dark mode, keyboard-operable charts, a printable one-page report, a full-width layout with an animated backdrop, and a loading signal (top bar, "Updating results" pill and dimmed content) while results compute. A **Copy link to this view** button copies the exact state.

**Streamlit dashboard** (`streamlit run dashboard/streamlit_app.py`): overview, coverage map, station siting (with the certificate and a fairness table), wards and equity, hospitals, algorithms with a live route finder, emergency capability, and an assumptions page that embeds the sensitivity and robustness studies.

---

## Key results

Peak-traffic scenario (assumed `1.35x` multiplier), 10 minute target, ambulance-reach mode, 25 km study area, 13.43 million people, 96 hospitals. Reproduce with `python -m scripts.precompute --scenario peak`.

| Metric | Baseline | +1 station | +3 stations |
|---|---:|---:|---:|
| Population within 10 min | 11,279,093 | 11,653,007 | 12,043,725 |
| Coverage % (whole area) | 84.00 | 86.78 | 89.69 |
| Coverage % (core, within 15 km) | 93.92 | 96.11 | 97.78 |
| Weighted mean time (min) | 6.04 | 5.78 | 5.44 |
| p90 time (min) | 12.45 | 11.64 | 10.16 |

- **Hospital access** (location to nearest hospital, no new stations) is `83.05%` within 10 minutes in the same scenario.
- **Free flow** (`0.85x`): `94.80%` today and `97.37%` with three stations.
- **Measured traffic** (calibrated from observed bus trips, `3.19x`): `46.81%` whole area and `53.53%` core. This is a pessimistic bound, see [calibration](#traffic-scenarios-and-calibration).
- Three well-placed stations bring about **765,000 more people** inside the window.
- Under normal (uncongested) traffic the core is already `99.3%` covered, so the problem is a peak-hour problem.

### How far to trust these numbers

- **Siting quality is certified.** For three stations the plan is provably at least `80%` of the best possible coverage over the 250 candidate sites (the bound is conservative; swap refinement improves greedy by 2 to 3% at k=8). The equity objective costs about `0.1` percentage points of headline coverage and moves people out of under-served wards (at k=3, 981k instead of 1.04M people live in wards below 80% coverage).
- **The study-area edge matters, so both figures are shown.** People within 12 km are `98.6%` covered already and within 15 km `93.9%`; the 15 to 25 km ring is only `23.0%` covered at peak because hospitals just outside the 25 km extract are not modelled ([robustness](docs/robustness.md)). The whole-area number is a conservative citywide figure, the core number is the fairer one for the city itself, and the `Core` siting strategy only places stations inside the core radius.
- **Ranges, not points.** Across 25 combinations of congestion (1.0 to 1.75x) and missing hospitals (up to 20%), baseline coverage spans `72%` to `91%` and three stations always help (+3 to +8 points). The peak-scenario sites keep `90%` of each scenario's best gain on average (worst `65%`).

**Sensitivity to the congestion multiplier** (from [docs/sensitivity.md](docs/sensitivity.md), 10 minute target):

| Multiplier | Scenario | Hospital access | Reach (k=0) | Reach (+3 stations) |
|---:|---|---:|---:|---:|
| 0.85 | free flow | 94.51% | 94.80% | 97.37% |
| 1.0 | normal | 91.76% | 92.12% | 95.28% |
| 1.35 | peak | 83.05% | 84.00% | 89.69% |
| 1.75 | stress test | 75.16% | 75.47% | 82.41% |
| 2.0 | stress test | 70.55% | 71.04% | 78.33% |

**Does the boundary matter?** (from [docs/robustness.md](docs/robustness.md), peak, 3 stations)

| People within | Population | Baseline | +3 stations |
|---:|---:|---:|---:|
| 6 km | 4,495,997 | 100.0% | 100.0% |
| 12 km | 10,088,622 | 98.6% | 99.7% |
| 15 km | 11,550,168 | 93.9% | 97.8% |
| 25 km | 13,204,401 | 85.1% | 90.7% |

**Algorithm benchmark** on the full graph (274k nodes, 40 random queries, seed 42): A\* with ALT landmarks expands about `16.6k` nodes per query against `124k` for Dijkstra, a median `4.2x` speedup in time (p90 `24x`), with `0` cost mismatches against Dijkstra and NetworkX.

---

## Architecture

One FastAPI `CityService` loads the road graph, hospitals, population and wards once and answers every question; both dashboards are thin front ends over it. This section walks through the system from the outside in: the big picture, where each piece runs, how a request is answered, how the data is built, and how each algorithm and quality gate fits in.

**Diagrams in this section**

| # | Diagram | Question it answers |
|---|---|---|
| 1 | [System overview](#1-system-overview) | What are the pieces and how do they connect? |
| 2 | [Deployment topology](#2-deployment-topology) | Where does each piece run? |
| 3 | [Request lifecycle](#3-request-lifecycle) | What happens when a control changes? |
| 4 | [Data build pipeline](#4-data-build-pipeline) | Where does each committed data file come from? |
| 5 | [Coverage computation](#5-coverage-computation) | How is a coverage percentage produced? |
| 6 | [Station siting algorithm](#6-station-siting-algorithm) | How are sites chosen and certified? |
| 7 | [Capability grading](#7-capability-grading) | How is "can this hospital treat it?" decided? |
| 8 | [Traffic calibration](#8-traffic-calibration) | How does the measured scenario arise? |
| 9 | [Precomputed store and memory strategy](#9-precomputed-store-and-memory-strategy) | How does it fit in 512 MB? |
| 10 | [React app data flow](#10-react-app-data-flow) | How do URL, API and screen stay in step? |
| 11 | [Module dependencies](#11-module-dependencies) | Who imports whom? |
| 12 | [CI and release flow](#12-ci-and-release-flow) | How is a change tested and shipped? |

### 1. System overview

```mermaid
flowchart TB
    OSM[("OpenStreetMap<br/>roads, hospitals, wards")]
    WP[("WorldPop 100 m<br/>population")]
    EXTRA[("Extra hospitals<br/>missing from OSM")]
    CAP[("Capability CSVs<br/>curated + OSM tags")]
    CAL[("Traffic calibration<br/>CNI-22 bus GPS")]
    PRE[("Precomputed store<br/>data/precomputed")]

    OSM --> L["Loader + snapshot<br/>src/data"]
    WP --> L
    EXTRA --> L
    CAP --> L
    L --> G["Compact CSR road graph<br/>274k nodes, 677k edges"]
    G --> MS["Multi-source Dijkstra<br/>reach and access"]
    MS --> COV["Coverage by target, scenario,<br/>delay and busy share"]
    CAL --> COV
    COV --> OPT["Siting: CELF greedy + 1-swap<br/>+ certified upper bound"]
    COV --> SVC["CityService<br/>src/api/app.py"]
    OPT --> SVC
    PRE --> SVC
    SVC -->|"/api/v1/*"| REACT["React dashboard<br/>/app/"]
    SVC -->|"in process"| ST["Streamlit dashboard"]
```

### 2. Deployment topology

```mermaid
flowchart TB
    BROWSER["Reviewer browser"]
    CRON["cron-job.org"]

    subgraph RENDER["Render free plan, Docker, 512 MB"]
        API["FastAPI + CityService<br/>GOLDENHOUR_LOW_MEMORY=1"]
        STATIC["React bundle<br/>web-app/dist at /app/"]
        STORE[("data/precomputed<br/>254 answers")]
    end

    subgraph STC["Streamlit Community Cloud"]
        STAPP["Streamlit app<br/>CityService in process"]
    end

    BROWSER -->|"/app/ and /api/v1/*"| API
    BROWSER --> STAPP
    CRON -->|"GET /health every 10 min"| API
    CRON -->|"GET every 3 h"| STAPP
    API --- STATIC
    API --- STORE

    DEV["Developer git push"] --> GH[("GitHub repository")]
    GH -->|"every push"| CI["GitHub Actions<br/>pytest, build, Playwright"]
    GH -->|"Manual Deploy"| API
    GH -->|"auto-redeploy"| STAPP
```

### 3. Request lifecycle

What happens when a reviewer changes a control, for example the traffic scenario:

```mermaid
sequenceDiagram
    autonumber
    actor U as Reviewer
    participant R as React app
    participant A as FastAPI
    participant P as Precomputed store
    participant C as CityService
    participant G as Road graph

    U->>R: Click Measured traffic
    R->>R: Write state to the URL hash and start loading signal
    R->>A: GET /api/v1/overview with full parameters
    A->>P: Look up key and check fingerprint
    alt Fresh precomputed answer exists
        P-->>A: Stored JSON bytes
        A-->>R: 200 with header X-Precomputed 1
    else No stored answer
        A->>C: Compute overview
        alt Result is in the in-memory cache
            C-->>A: Cached result
        else Cold
            C->>G: Multi-source Dijkstra and coverage
            G-->>C: Times per node
            C->>C: Weight by population and cache the result
            C-->>A: Fresh result
        end
        A-->>R: 200 JSON
    end
    R->>R: Stop loading signal and redraw
    R-->>U: Updated map and cards
```

### 4. Data build pipeline

Everything below runs offline, once, and its output is committed so a fresh clone needs no downloads:

```mermaid
flowchart TB
    subgraph SRC["External sources"]
        OVP["Overpass API<br/>OpenStreetMap"]
        WPR["WorldPop 2020<br/>100 m raster, 531 MB"]
        WEB["Hospital websites"]
        CNI["CNI 2022<br/>BMTC bus GPS"]
    end

    OVP -->|"scripts/build_snapshot.py"| SNAP[("data/snapshot<br/>graph.npz, hospitals.csv, meta.json")]
    OVP -->|"scripts/fetch_capability_tags.py"| TAGS[("data/capability/osm_tags.csv")]
    WPR -->|"scripts/fetch_population.py"| POP[("data/population<br/>cells.csv, wards.geojson")]
    WEB -->|"manual verification<br/>with source URLs"| CUR[("data/capability/curated.csv<br/>33 hospitals")]
    WEB -->|"manual, geocoded"| EXT[("data/hospitals_extra.csv<br/>14 hospitals")]
    CNI -->|"scripts/calibrate_traffic.py"| CALJ[("data/calibration/traffic.json<br/>x3.19, 898 trips")]

    SNAP --> BUILD["Dataset build<br/>src/data/city_loader.py"]
    POP --> BUILD
    TAGS --> BUILD
    CUR --> BUILD
    EXT --> BUILD
    BUILD -->|"scripts/build_prebuilt.py"| PRE[("data/prebuilt<br/>dataset pickle")]
    BUILD -->|"scripts/precompute_responses.py"| STORE[("data/precomputed<br/>254 answers + fingerprint")]
    CALJ --> STORE
    BUILD -->|"scripts/benchmark_algorithms.py"| BENCH[("data/benchmark_reference.json")]
    BUILD -->|"scripts/sensitivity.py<br/>scripts/robustness.py"| DOCS[("docs/sensitivity.md<br/>docs/robustness.md")]
```

### 5. Coverage computation

```mermaid
flowchart TB
    IN["Inputs: target minutes, dispatch delay,<br/>scenario multiplier, busy share, mode"] --> BUDGET["Travel budget<br/>= target - delay"]
    BUDGET --> MODE{"Mode"}
    MODE -->|"hospital_access"| REV["Reverse the graph<br/>multi-source Dijkstra from hospitals"]
    MODE -->|"ambulance_reach"| FWD["Forward multi-source Dijkstra<br/>from hospitals + new stations"]
    REV --> T["Travel time per road node"]
    FWD --> T
    T --> SCALE["Multiply by scenario factor<br/>0.85, 1.0, 1.35 or measured"]
    SCALE --> BUSY{"Busy share greater than 0?"}
    BUSY -->|"yes"| TWO["Two-nearest-base search<br/>expected time mixes nearest and second nearest"]
    BUSY -->|"no"| ONE["Nearest base only"]
    TWO --> COVD["Covered if time within budget"]
    ONE --> COVD
    COVD --> POPW["Weight by people at each node<br/>WorldPop cells snapped to road nodes"]
    POPW --> OUT["Coverage percent, mean, median, p90,<br/>bands 0-10 / 10-20 / 20-30 / 30+,<br/>ward ranking, catchments"]
    OUT --> CORE["Report whole area and core within 15 km"]
```

### 6. Station siting algorithm

```mermaid
flowchart TB
    S0["Start: current coverage with existing bases"] --> S1["Pick up to 250 candidate nodes<br/>from the largest underserved clusters<br/>at least 1 km apart"]
    S1 --> S2["For each candidate run a time-limited Dijkstra<br/>to get its reach set"]
    S2 --> S3["Lazy greedy CELF<br/>keep a max-heap of stale marginal gains"]
    S3 --> S4{"Top gain still valid<br/>after re-evaluation?"}
    S4 -->|"no"| S3
    S4 -->|"yes"| S5["Select the site and update covered people"]
    S5 --> S6{"k sites chosen?"}
    S6 -->|"no"| S3
    S6 -->|"yes"| S7["1-swap local search<br/>replace a chosen site by a better outside candidate"]
    S7 --> S8{"Any improving swap?"}
    S8 -->|"yes"| S7
    S8 -->|"no"| S9["Final plan with marginal gain per site"]
    S9 --> S10["Certificate: for set S<br/>OPT is at most f of S plus the k largest marginal gains over S"]
    S10 --> S11["Tightest bound over all prefixes of the plan<br/>gives at least X percent of the best possible"]

    EQ["Equity objective (optional)<br/>weight = 1 + lambda x (1 - ward coverage)"] -.->|"changes what is maximised"| S3
```

Why this is sound: coverage is monotone and submodular, so lazy greedy loses nothing against plain greedy and is within `1 - 1/e` of optimal; the swap step removes greedy's classic traps; and the bound lets every plan state how close to optimal it provably is.

### 7. Capability grading

```mermaid
flowchart TB
    H["Hospital<br/>name + OSM tags"] --> CLS{"Facility class from tags and name"}
    CLS -->|"lab, dental, eye, hair, cosmetic,<br/>oncology, primary care or clinic"| EXC["Left out of the network<br/>14 facilities, list shown in the dashboards"]
    CLS -->|"cardiac, maternity or children's"| SPEC["Specialist<br/>qualifies for its own emergency type only"]
    CLS -->|"trauma, large or general hospital"| GEN["General hospital"]

    SPEC --> CAPS["Capabilities, each with an evidence level"]
    GEN --> CAPS
    CAPS --> E1["probable<br/>large hospital, assumed"]
    CAPS --> E2["name<br/>implied by the name"]
    CAPS --> E3["tagged<br/>OSM speciality tag"]
    CAPS --> E4["confirmed<br/>curated.csv from the hospital's own site<br/>can add or remove a capability"]

    E1 --> PROF["Profile: 13 capabilities with evidence"]
    E2 --> PROF
    E3 --> PROF
    E4 --> PROF

    PROF --> EM["Emergency definition<br/>all-of groups of any-of capabilities"]
    EM --> LVL{"User picks the weakest evidence that still counts"}
    LVL --> SET["Capable hospital set"]
    SET --> REV2["Reverse multi-source Dijkstra from the capable set only"]
    REV2 --> RES["Share of people within target of a capable hospital<br/>shown at all four evidence levels"]
    SET --> CHK["Patient check<br/>nearest hospital versus nearest capable one,<br/>extra minutes and what is missing"]
```

### 8. Traffic calibration

```mermaid
flowchart LR
    T["Observed trips<br/>source, destination, observed minutes"] --> F{"At least 5 usable trips?"}
    F -->|"no"| X["Refuse: no measured scenario<br/>nothing is invented"]
    F -->|"yes"| SN["Snap endpoints to road nodes"]
    SN --> RT["Route each trip on the model graph<br/>at normal speeds"]
    RT --> RAT["Ratio = observed time / modelled time"]
    RAT --> MED["Median ratio, plus p25 and p75"]
    MED --> JSON[("traffic.json<br/>multiplier 3.189<br/>p25 2.327, p75 4.144<br/>898 of 1,205 trips used")]
    JSON --> SC["API adds a Measured scenario<br/>next to free flow, normal and peak"]
    SC --> LBL["Dashboards label it a pessimistic bound<br/>because buses stop and dwell"]
```

### 9. Precomputed store and memory strategy

On a 512 MB host the default views would not fit if computed live, so they are computed once offline, committed, and served from disk:

```mermaid
flowchart TB
    subgraph OFFLINE["Offline, on a developer machine"]
        CHG["Change to src, config, snapshot,<br/>capability CSV, population or calibration"] --> RUN["python -m scripts.precompute_responses<br/>about 12 minutes"]
        RUN --> FP["Write answers plus fingerprint<br/>to data/precomputed"]
        FP --> TEST["pytest fails until the store matches the code"]
    end

    subgraph ONLINE["Online, 512 MB instance"]
        REQ["Request"] --> CHECK{"Stored key exists<br/>and fingerprint matches current code and data?"}
        CHECK -->|"yes"| DISK["Read bytes from disk<br/>answer in milliseconds, header X-Precomputed 1"]
        CHECK -->|"stale or missing"| LIVE["Compute on demand, one at a time"]
        LIVE --> CAP["Low-memory mode caps result caches<br/>warm only each page's default view"]
    end

    FP -.->|"committed and deployed"| CHECK
```

| Measure | Effect |
|---|---|
| Compact CSR graph | Road graph memory drops from about 430 MB to 115 MB, identical results |
| Low-memory mode | Caps caches and computes other views on demand, one at a time; idles near 320 MB and peaks near 390 MB while computing |
| Committed precomputed store | Default views answered from disk; a cold start that only serves stored answers sits near 290 MB |
| Stale-store switch-off | A mismatched fingerprint disables the store instead of serving wrong numbers |

### 10. React app data flow

```mermaid
flowchart LR
    subgraph BROWSER["Browser"]
        URL["URL hash<br/>t, d, b, e, v, k, m, s, c"] <--> CTRL["Controls<br/>lib/controls.tsx"]
        URL --> HOOK["useAsync hook<br/>lib/api.ts"]
        HOOK -->|"fetch"| NET["/api/v1/*"]
        HOOK --> COUNT["Global in-flight counter"]
        COUNT --> BUSY["useBusy"]
        BUSY --> IND["Loading signal<br/>top bar, Updating results pill,<br/>dimmed content after 180 ms"]
        HOOK --> PAGES["Pages<br/>Overview, Siting, Wards, Hospitals,<br/>Capability, Algorithms, Report, Assumptions"]
        PAGES --> VIZ["CoverageMap (Leaflet)<br/>Charts, tables, cards"]
    end
    NET --> SVC2["FastAPI CityService"]
    URL -.->|"Copy link to this view"| SHARE["Shareable link<br/>restores the exact state"]
```

### 11. Module dependencies

```mermaid
flowchart TB
    subgraph FE["Front ends"]
        WEBAPP["web-app<br/>React + TypeScript"]
        STREAM["dashboard/streamlit_app.py"]
    end
    subgraph SERVICE["Service"]
        APP["src/api/app.py<br/>CityService + endpoints"]
        PCM["src/api/precomputed.py"]
    end
    subgraph DATAL["Data layer"]
        LOADER["city_loader.py"]
        SNAPM["snapshot.py"]
        WARDS["wards.py"]
        CAPM["capability.py"]
        CALM["calibration.py"]
    end
    subgraph ALGO["Algorithms"]
        GRAPH["graph.py<br/>dict + CSR"]
        HEAP["min_heap.py"]
        SP["shortest_path.py<br/>Dijkstra, A*"]
        LM["landmarks.py<br/>ALT"]
        MSRC["multi_source.py"]
        AN["analytics.py"]
        PLC["station_placement.py"]
    end
    CFG["src/config.py<br/>config/default.toml"]

    WEBAPP -->|"HTTP"| APP
    STREAM -->|"in process"| APP
    APP --> PCM
    APP --> LOADER
    APP --> CAPM
    APP --> CALM
    APP --> PLC
    APP --> AN
    APP --> SP
    APP --> MSRC
    APP --> CFG
    PCM --> CFG
    LOADER --> WARDS
    LOADER --> GRAPH
    LOADER --> CFG
    WARDS --> GRAPH
    SNAPM --> GRAPH
    CALM --> GRAPH
    CALM --> SP
    AN --> MSRC
    AN --> LOADER
    PLC --> GRAPH
    PLC --> HEAP
    PLC --> MSRC
    LM --> GRAPH
    LM --> MSRC
    SP --> GRAPH
    SP --> HEAP
    MSRC --> GRAPH
    MSRC --> HEAP
```

### 12. CI and release flow

```mermaid
flowchart LR
    PUSH["git push to main<br/>or pull request"] --> PY
    subgraph CIJ["GitHub Actions"]
        direction LR
        PY["Job python<br/>pip install, pytest 61 tests"] --> WB["Job web<br/>npm ci, build React"]
        WB --> PW["Install Chromium,<br/>Playwright 15 tests<br/>against the real API"]
    end
    PW -->|"green"| OK["Mergeable and deployable"]
    OK --> PRECHK{"Code, config or data changed?"}
    PRECHK -->|"yes"| REGEN["Regenerate precomputed store<br/>and commit"]
    PRECHK -->|"no"| DEPLOY
    REGEN --> DEPLOY["Render Manual Deploy<br/>Deploy latest commit"]
    DEPLOY --> VERIFY["Check live bundle hash<br/>and /health"]
    OK --> STRB["Streamlit redeploys from main<br/>reboot app after src changes"]
```

### Two modes, kept separate

| Mode | Direction | Used for |
|---|---|---|
| `hospital_access` | location to nearest hospital (reversed-graph search) | `k = 0` views, hospital catchments |
| `ambulance_reach` | start point to location (forward search) | Station siting, before and after, any `k > 0` view |

`ambulance_reach` assumes existing hospitals are also existing ambulance bases. Its `k = 0` baseline can differ from `hospital_access` on one-way streets, and the optimisation curve always uses `ambulance_reach`.

### Layers

| Layer | Where | Responsibility |
|---|---|---|
| Algorithms | `src/algorithms/` | Heap, Dijkstra, A\*, landmarks, multi-source search, analytics, station placement, the compact CSR graph |
| Data | `src/data/` | Snapshot loader, hospitals (OSM plus extras), wards, capability grading, traffic calibration |
| Service | `src/api/app.py` | `CityService`, caching, low-memory mode, REST endpoints, the `/app/` mount |
| Precomputed store | `src/api/precomputed.py`, `data/precomputed/` | Fingerprinted, committed answers for the default views |
| React front end | `web-app/` | The main dashboard, built into `web-app/dist` and served by the API |
| Streamlit front end | `dashboard/` | Second dashboard over the same service |
| Scripts | `scripts/` | Build the snapshot, population, capability tags, calibration, benchmarks, studies, precomputed store |

---

## Core algorithms

All implemented from scratch, with zero `heapq`:

- **Indexed binary min-heap** ([min_heap.py](src/algorithms/min_heap.py)): array-backed, `O(log n)` `push`, `pop_min` and `decrease_key`.
- **Dijkstra and A\*** ([shortest_path.py](src/algorithms/shortest_path.py)): point-to-point routing with an admissible Haversine travel-time heuristic, edge-length tracking and node and edge instrumentation.
- **ALT landmarks** ([landmarks.py](src/algorithms/landmarks.py)): `h(v) = max(haversine / max speed, ALT bound)`. Six landmarks and the triangle inequality give a bound that never overestimates and stays consistent, which cuts expanded nodes about `7.5x` on the 274k-node graph.
- **Multi-source Dijkstra** ([multi_source.py](src/algorithms/multi_source.py)): simultaneous wave expansion from all existing hospitals and stations to compute city-wide response times and catchments.
- **Population-weighted analytics** ([analytics.py](src/algorithms/analytics.py)): weighted mean, median and p90, four travel-time bands, ward rankings, hospital catchments, and `erlang_b()` for the busy probability.
- **Station siting** ([station_placement.py](src/algorithms/station_placement.py)): lazy-greedy (CELF) maximum coverage, then a 1-swap local search, plus a certified upper bound and an optional equity weighting. See below.
- **Compact road graph** ([graph.py](src/algorithms/graph.py)): the 677k-edge network is stored in flat arrays (CSR) with the same interface and edge order as the dict graph, cutting memory from about 430 MB to 115 MB with identical results (a test compares the two edge for edge).
- **Offline benchmark suite** ([benchmark_algorithms.py](scripts/benchmark_algorithms.py)): custom Dijkstra, custom A\* and NetworkX reference over random origin-destination queries, with correctness checks (randomised heap decrease-key, Dijkstra equals NetworkX, A\* equals Dijkstra, multi-source equals the minimum of single-source runs, disconnected-graph behaviour).

| Operation | Cost |
|---|---|
| Heap push, pop, decrease-key | `O(log n)` |
| Dijkstra, A\*, multi-source | `O((V + E) log V)` |
| Candidate reach sets (C candidates, truncated search) | `O(C (V + E) log V)` worst case |
| Greedy selection | `O(k x total reach-set size)` |
| Nearest-node snap | `O(V)` linear scan |

---

## Station siting method

1. **Candidates.** Up to 250 nodes from the largest underserved clusters, at least 1 km apart.
2. **Reach sets.** Each candidate's coverage set comes from a time-limited Dijkstra; coverage is a monotone submodular function.
3. **Selection.** Lazy greedy (CELF) gives the nested plan. For the displayed `k`, a 1-swap local search replaces any chosen site by a better outside candidate until none helps.
4. **Certificate.** For any set `S`, `OPT <= f(S) + the k largest marginal gains over S`. The tightest bound over all prefixes of the chosen sites is reported, so the "certified fraction of optimum" is a proven lower bound on achieved over best possible, over the same candidates.
5. **Equity.** Weights `1 + lambda * (1 - ward coverage)` (`lambda` in `config/default.toml`) change what is maximised; reported gains stay in real people.

Candidate strategies: `underserved_population`, `top_population_nodes`, `equity_weighted` and `core_underserved` (the dashboards call these Most people, Densest, Equity and Core).

The certificate is relative to the candidate set, not every road node. Exact site locations are fragile across scenarios (the same site is re-chosen in 20 to 40% of scenarios), but the coverage gain is not (90% of the best gain is kept on average).

---

## Which hospital can treat which emergency

A heart attack at a dental clinic's doorstep is not helped by the dental clinic. The **Capability** page and `/api/v1/capability/*` answer, for eight emergency types, which hospitals can treat it, how long the nearest one takes to reach, and how many people live within the target time of one.

| Emergency | Needs |
|---|---|
| Any acute emergency | A 24-hour emergency department |
| Major trauma | Emergency department and (surgery or orthopaedics) |
| Heart attack | Cath lab or cardiology |
| Stroke | Neurology |
| Childbirth emergency | Obstetrics |
| Child emergency | Paediatrics |
| Newborn emergency | A neonatal ICU |
| Serious burns | A burns unit |

Thirteen capabilities are tracked per hospital: 24-hour ED, surgery, orthopaedics, ICU, blood bank, cardiology, cath lab, neurology, CT, obstetrics, NICU, paediatrics and burns. These definitions are simplified (for example "stroke" means a neurology service is listed) and should be reviewed by a clinician before any operational use.

**Evidence ladder.** Each hospital's services are graded `probable` (large hospital, unverified) < `name` < `tagged` (OpenStreetMap) < `confirmed` (curated file with source URLs). The **Evidence** control shows how the answer moves as weaker evidence is dropped, and a map click compares the nearest hospital with the nearest one that can actually treat the emergency, with the extra minutes and what is missing.

**Verification.** OpenStreetMap carries a speciality for only 15 of 96 hospitals. The hospitals that could treat each emergency were checked against their own websites on 2026-12-13, and **33 are recorded as `confirmed`**, each with source URLs, an access date and a note, in [data/capability/curated.csv](data/capability/curated.csv). 63 of the 96 have no official evidence and stay unverified and flagged. A curated row overrides inference both ways and is ignored if its hospital name no longer matches the id.

**The result is a range, but a bounded one.** Share of people within 10 minutes (peak, whole area) of a hospital that can treat:

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 70.4% | 83.0% | 83.1% | 83.1% |
| Major trauma | 58.7% | 65.8% | 65.8% | 78.2% |
| Heart attack | 63.4% | 63.4% | 63.4% | 78.2% |
| Stroke | 59.7% | 59.7% | 59.7% | 78.2% |
| Childbirth emergency | 51.6% | 58.7% | 61.2% | 78.6% |
| Child emergency | 44.9% | 55.0% | 58.5% | 78.6% |
| Newborn emergency | 53.2% | 53.3% | 53.3% | 78.4% |
| Serious burns | 38.1% | 38.1% | 38.1% | 38.1% |

Before verification, names and tags alone gave only `5.6%` for heart attacks and `12%` for stroke.

**Network changes.** Fourteen listed facilities (labs, dental, eye, hair, cosmetic, oncology and primary-care clinics) are tagged `emergency=yes` in OpenStreetMap but cannot receive an emergency patient; they are recognised and left out, leaving 82. Fourteen real hospitals missing from OpenStreetMap (including Victoria, Aster CMI, Apollo, Narayana and Fortis sites) were added from [data/hospitals_extra.csv](data/hospitals_extra.csv), each with a source URL, bringing the network to 96. Specialist hospitals (cardiac, maternity, children's) qualify for their own emergency type only. A few hospitals (Bowring and Lady Curzon, Indira Gandhi Institute of Child Health, Fortis Richmond Road, Command Hospital and the maternity-only or day-care units) were not added for lack of an official statement or accessible page.

Full requirements, method, per-hospital results and limits: [docs/hospital_capability_requirements.md](docs/hospital_capability_requirements.md).

---

## Traffic scenarios and calibration

Traffic scenarios multiply every travel time by a configured constant, so routes do not change between scenarios. `free flow` is `0.85x`, `normal` is `1x` and `peak` (the default) is an assumed `1.35x`. These are assumptions, not measurements; [sensitivity](docs/sensitivity.md) shows `0.85x` to `2.0x`.

**Measured scenario.** Give the project observed trips (GPS traces, taxi or ambulance logs; template in [data/templates/observed_trips_template.csv](data/templates/observed_trips_template.csv)) and run:

```bash
python -m scripts.calibrate_traffic trips.csv --source "Fleet GPS, Nov 2026"
```

It routes every trip on the model graph, takes the median of observed over modelled time, and the API then offers a **Measured** scenario next to free flow, normal and peak, with the spread and the trips used. It refuses to calibrate from fewer than 5 trips, and without observed trips there is no measured scenario; nothing is invented.

The repository ships one calibration, from the public BMTC bus GPS dataset of the CNI 2022 hackathon: 1,205 source-destination pairs with observed times, 898 usable. Buses run **`3.19` times slower than the model's normal speeds** (middle half of trips `2.33` to `4.14`). That is a pessimistic bound, not an ambulance speed, because buses stop and dwell; both dashboards label it so. Replace it with ambulance or taxi trips when you have them. The raw files stay in the git-ignored `data/raw/cni22`; the result is committed in [data/calibration/traffic.json](data/calibration/traffic.json).

**Other assumptions you can supply:**

- **Hospital capacity.** Put bed counts and trauma levels in `hospitals.curated_csv`. The Hospitals page then shows people per bed for each catchment, and `hospitals.min_beds` can drop small facilities. This is a load indicator, not live occupancy.
- **Ambulance availability.** The **Busy** control sets the chance that the nearest base is already out on a call; that call goes to the next-nearest base (a two-nearest-base search, about twice the cost of one). The overview shows expected coverage under that busy share. `erlang_b()` in [analytics.py](src/algorithms/analytics.py) turns call volume, job length and fleet size into that probability.
- **Dispatch delay.** A single number of minutes (0 to 3) subtracted from the target, minute for minute.

---

## Data

| Data | Source | Notes |
|---|---|---|
| Roads and hospitals | OpenStreetMap via OSMnx, 25 km around central Bengaluru | 96 facilities tagged `emergency=yes`; 14 non-emergency ones left out leaves 82, plus 14 added extras. Speeds are OSM tags or the fallback table in the config |
| Population | [WorldPop](https://www.worldpop.org) 2020, 100 m building-constrained grid for India (CC BY 4.0) | Turned into `data/population/cells.csv` by `scripts/fetch_population.py`; each cell goes to its nearest road node. The raw 531 MB raster goes in `data/raw/` and is not committed |
| Wards | 778 wards: OSM ward polygons, with village polygons where no ward exists | `data/population/wards.geojson`. About 2.4% of people fall outside every polygon; they are counted in totals but not ranked |
| Hospital capability | Hospital websites (curated), OSM tags | `data/capability/curated.csv`, `data/capability/osm_tags.csv` |
| Extra hospitals | Official pages, geocoded | `data/hospitals_extra.csv` |
| Traffic calibration | CNI 2022 BMTC bus GPS dataset | `data/calibration/traffic.json` |

The repository ships a compact road-network snapshot ([data/snapshot](data/snapshot), 9 MB OpenStreetMap extract) and the population and ward files, so a fresh clone needs **no downloads**. If OpenStreetMap cannot be reached and the snapshot is missing, the loader stops with an error; it never silently substitutes made-up roads (set `roads.allow_synthetic_fallback = true` only for an offline demo). The dataset cache digest covers the snapshot, extra hospitals, capability files and population, so changing any of them rebuilds the cache.

---

## Tech stack

| Layer | Technology | Used for |
|---|---|---|
| Language | Python 3.11+ (Docker uses 3.12) | Algorithms, data pipeline, API, Streamlit |
| Geospatial and data | OSMnx, Shapely, rasterio (population rebuild only), NumPy, pandas, GeoJSON | Road and hospital extraction, ward polygons, population allocation |
| Algorithms | Own heap, Dijkstra, A\*, ALT, CELF; NetworkX for verification only | Routing and siting |
| API | FastAPI, Pydantic, Uvicorn, httpx, requests | Typed REST service, OpenAPI docs |
| React app | React, Vite, TypeScript, Tailwind CSS v4, Framer Motion, Phosphor icons, Leaflet, React Markdown, Geist fonts | The main dashboard |
| Streamlit app | Streamlit, Plotly | The second dashboard |
| Testing | pytest, Playwright, Node.js and npm for the web build | 61 Python tests, 15 browser tests |
| DevOps | Docker, GitHub Actions, Render, Streamlit Cloud, cron-job.org | Containers, CI, hosting, keep-alives |
| Docs | Markdown, Mermaid | Case study, architecture, studies |

---

## Quickstart and commands

```bash
# 1. Clone and install (Python 3.11+)
git clone https://github.com/simply-mihir/ambulance-golden-hour.git
cd ambulance-golden-hour
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Run the tests
pytest

# 3. Start the API and the React dashboard
uvicorn src.api.app:app --host 127.0.0.1 --port 8000     # open http://127.0.0.1:8000/app/

# 4. Or start the Streamlit dashboard
streamlit run dashboard/streamlit_app.py                  # http://localhost:8501
```

The first start loads the network and builds landmarks in about 10 seconds and uses roughly 350 MB of RAM; the API pre-builds the plans for every target and scenario in the background (memory grows to roughly 800 MB or more as they are cached) so switching a control does not wait on a cold plan.

| Command | What it does |
|---|---|
| `pytest` | 61 correctness, acceptance, capability, precomputed-store and API tests |
| `python -m scripts.benchmark_algorithms` | Dijkstra vs A\* vs NetworkX benchmark; results shown on the Algorithms page |
| `python -m scripts.precompute --scenario peak` | Headline metrics and `data/processed` artifacts |
| `python -m scripts.precompute_responses` | Regenerate the committed precomputed store (about 12 minutes) |
| `python -m scripts.build_prebuilt` | Rebuild the prebuilt dataset in `data/prebuilt/` (clear `data/cache` first) |
| `python -m scripts.build_snapshot` | Refresh the road snapshot from live OpenStreetMap (about 3 minutes with cached responses, 30+ minutes cold) |
| `python -m scripts.fetch_population` | Rebuild the population cells from the WorldPop raster |
| `python -m scripts.fetch_capability_tags` | Fetch OSM speciality tags for hospitals |
| `python -m scripts.calibrate_traffic trips.csv --source "..."` | Calibrate the measured traffic scenario from observed trips |
| `python -m scripts.sensitivity` | Regenerate [docs/sensitivity.md](docs/sensitivity.md) |
| `python -m scripts.robustness` | Regenerate [docs/robustness.md](docs/robustness.md) |
| `python -m scripts.new_city mysuru "Mysuru" 12.2958 76.6394 --radius-km 12` | Scaffold the config for another city |
| `cd web-app && npm install && npm run build` | Rebuild the React bundle into `web-app/dist` (`npm run dev` proxies `/api` to port 8000) |
| `cd web-app && npx playwright test` | 15 browser tests against the real app |
| `docker build -t goldenhour . && docker run -p 8000:8000 goldenhour` | Run the API and React dashboard in a container |

Locally, the Playwright suite can use an installed Chrome: `PW_CHANNEL=chrome PW_PYTHON=/path/to/.venv/bin/python npx playwright test`.

**Small hosts (512 MB).** Set `GOLDENHOUR_LOW_MEMORY=1` (the Dockerfile and `render.yaml` do). It caps the result caches and, instead of pre-building every combination, requests each page's default view once at startup; the API then idles near 320 MB (about 290 MB right after a cold start that only serves stored answers) and peaks near 390 MB while computing a new view, with identical results.

**Another city.** `scripts/new_city.py` writes `config/cities/<id>.toml` and prints the commands that build its data; point `GOLDENHOUR_CONFIG` at it. A curated hospital list with beds and trauma level goes in `hospitals.curated_csv` (see [data/templates](data/templates)). One city runs per service; rebuilding the OSM extract from scratch is slow and peaks near 2 GB.

---

## API reference

Interactive docs at `/docs`. The main endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | Liveness check (the cron job pings this) |
| `/api/v1/meta` | GET | City, counts, scenarios (including the measured one), traffic calibration, defaults |
| `/api/v1/overview` | GET | Headline coverage, bands, impact curve, optional `k`, `threshold_min`, `scenario`, `mode`, `candidate_strategy`, `min_candidate_spacing_m` and `busy_pct` |
| `/api/v1/optimize` | POST | Station siting plan with marginal gains and the certificate |
| `/api/v1/optimization/curve` | GET | Coverage as a function of the number of new stations |
| `/api/v1/coverage/cells` | GET | Coverage cells for the map |
| `/api/v1/wards` | GET | Coverage by ward |
| `/api/v1/wards/boundaries` | GET | Ward polygons |
| `/api/v1/hospitals` | GET | Hospitals and catchments |
| `/api/v1/roads` | GET | Road overlay |
| `/api/v1/route` | POST | Live route finder (Dijkstra or A\*) |
| `/api/v1/capability/coverage` | GET | Share of people within the target of a capable hospital, per emergency and evidence level |
| `/api/v1/capability/hospitals` | GET | Which hospitals qualify, with evidence and reasons |
| `/api/v1/capability/check` | POST | Patient check: nearest hospital versus nearest capable one |
| `/api/v1/benchmarks/latest` | GET | Stored benchmark results |
| `/api/v1/benchmarks/run` | POST | Run the benchmark live |
| `/api/v1/docs/{name}` | GET | The study write-ups shown on the Assumptions page |

Answers served from the precomputed store carry an `X-Precomputed: 1` response header.

---

## Configuration

Settings live in [config/default.toml](config/default.toml). Override the path with `GOLDENHOUR_CONFIG`.

| Section | Key settings |
|---|---|
| `[city]` | `id`, `name`, `center`, `radius_m` (25,000) |
| `[roads]` | `snapshot`, `default_speed_kph`, fallback speeds per road class, `alt_landmarks` (6), `allow_synthetic_fallback` (false) |
| `[hospitals]` | `curated_csv`, `extra_csv`, `osm_require_emergency_yes`, `max_snap_distance_m`, `min_beds` |
| `[population]` | `format = "grid"`, `source_csv`, `ward_geojson`, `allocation = "nearest"` |
| `[coverage]` | `default_threshold_min` (10), `default_scenario` (peak), `thresholds_min`, `dispatch_delay_options_min` |
| `[optimization]` | `max_k` (8), `max_candidates` (250), `core_radius_m` (15,000), `warm_all` |

| Environment variable | Purpose |
|---|---|
| `GOLDENHOUR_CONFIG` | Path to an alternative config (another city) |
| `GOLDENHOUR_LOW_MEMORY` | `1` caps caches and warms only default views, for 512 MB hosts |
| `PORT` | Port for the container command (default 8000) |

---

## Performance and the precomputed store

On the 512 MB Render free plan, computing the default views used to exceed the memory limit and Render restarted the instance every 10 to 20 minutes, wiping its caches. The fix:

- **Compact CSR graph** (115 MB instead of 430 MB) with identical results.
- **Low-memory mode** that caps caches and computes one view at a time.
- **A committed precomputed store** in `data/precomputed/` with 254 answers: every travel-time target and traffic scenario (including measured), 0 or 3 new stations, and all capability views. A cold start answers them from disk in milliseconds at about 290 MB.
- **A fingerprint** of the source, config, snapshot, capability CSV, population and calibration. After changing any of them, run `python -m scripts.precompute_responses` and commit the result; a test fails until you do, and stale files switch themselves off rather than serve wrong numbers.

Store keys use the full declared query parameters (for example, overview needs `candidate_strategy=underserved_population&busy_pct=0`), which both dashboards send. A combination nobody has opened yet is computed on demand, one to two minutes the first time and instant after that.

---

## Testing and CI

| Suite | Count | What it checks |
|---|---:|---|
| `pytest` | 61 | Heap, Dijkstra, A\* and multi-source correctness against NetworkX, compact graph equals dict graph edge for edge, station placement and the certificate, capability grading and evidence ladder, acceptance numbers, precomputed-store freshness, API contract |
| Playwright (`web-app/e2e/`) | 15 | Every page of the real dashboard: shareable links, dispatch delay, dark mode, keyboard charts, tooltip escaping, CSV safety, the measured-scenario label, capability evidence and patient check |

[GitHub Actions](.github/workflows/ci.yml) runs the Python suite on every push, then builds the React dashboard, installs Chromium and runs the Playwright suite against the real API.

---

## Deployment

| Piece | Host | Notes |
|---|---|---|
| API and React dashboard | Render free plan (Docker) | [render.yaml](render.yaml), health check on `/health`, `GOLDENHOUR_LOW_MEMORY=1`. Render does not redeploy on push here: use Manual Deploy, then Deploy latest commit |
| Streamlit dashboard | Streamlit Community Cloud | Repository `main`, file `dashboard/streamlit_app.py`. After changing code under `src/`, reboot the app, which keeps old modules in memory |
| Keep-alive | cron-job.org | `/health` every 10 minutes for Render; the Streamlit app every 3 hours |
| Local | `uvicorn`, `streamlit run`, `docker run` | See [Quickstart](#quickstart-and-commands) |

**Deploying your own copy (free).**

- *Streamlit:* sign in at share.streamlit.io with GitHub, choose this repository, branch `main`, file `dashboard/streamlit_app.py`.
- *API and React dashboard:* on render.com choose New, then Blueprint, and point it at the repository; `render.yaml` creates one free Docker web service. Point an external cron job at your service's `/health` every 10 minutes so the instance stays awake.
- Hugging Face Docker Spaces need a paid plan, and the API needs more than 512 MB without low-memory mode.

---

## Limitations and how they are handled

The project is complete as a planning tool. What it does not claim, and how each limit is handled:

| Limitation | How it is handled |
|---|---|
| **Times are road estimates, not response times.** Dispatch delay, busy share and congestion are inputs; live traffic and crew rosters are not modelled | Every number is labelled an estimate; scenarios, dispatch delay and busy share are controls; a measured scenario can be calibrated; sensitivity and robustness studies show the spread |
| **Capability is evidence-graded, not certified, and the hospital list may be incomplete.** 63 of 96 hospitals have no official evidence | Every page of both dashboards says "Call the hospital before you travel"; each unverified hospital is flagged "not verified, call before travelling"; every capability answer shows its evidence level and the range |
| **No live status.** Beds, specialists on duty and ambulance availability are not modelled | Stated on every page and in the Assumptions page; capacity enters only as an optional people-per-bed indicator |
| **Peak traffic is an assumed `1.35x`** | Shown beside `0.85x` to `2.0x` and a measured `3.19x` bound; the measured one is labelled pessimistic because buses dwell |
| **Study-area edge.** Hospitals just outside 25 km are not modelled, so the 15 to 25 km ring looks worse than it is | Whole-area and core figures both reported; the `Core` strategy sites stations only inside 15 km; edge sites read as "needs attention", not exact locations |
| **The optimality certificate is relative to the 250 candidates**, not every road node | Wording says "over the same candidates"; exact sites are called fragile while the gain is robust |
| **Population is a modelled 2020 estimate**, not a census; wards are OSM polygons and may differ from official boundaries; 2.4% of people lie outside every ward | Stated in Assumptions; those people are counted in totals but not ranked |
| **Clinical definitions are simplified** | Marked for clinician review before any operational use |
| **Busy model** treats bases independently and sends a call to the next-nearest base; no queues or simultaneous calls | Stated; Erlang-B helper provided to set the busy share from call volume |
| **Proposed stations are ambulance bases**, so they do not change hospital access | Stated on the siting page |
| **Free hosting** | Precomputed store, low-memory mode, cron keep-alives, one-click wake for Streamlit |
| **One city per running service** | `scripts/new_city.py` scaffolds another |

See [docs/architecture.md](docs/architecture.md) and [docs/case_study.md](docs/case_study.md) for the full list. What a real deployment would add: observed ambulance trips to calibrate the measured scenario, a verified hospital capability list with services and beds, call-volume data to set the busy share, and validation against historical response times. The model already accepts all three.

---

## Repository structure

```text
ambulance-golden-hour/
├── README.md
├── LICENSE
├── requirements.txt                  # Python dependencies
├── pyproject.toml                    # pytest configuration
├── Dockerfile                        # API + React dashboard, low-memory mode
├── render.yaml                       # Render blueprint (one free Docker web service)
├── .github/workflows/ci.yml          # pytest, then build + Playwright against the real API
├── .streamlit/config.toml
├── config/
│   └── default.toml                  # City, roads, hospitals, population, coverage, optimisation
├── src/
│   ├── config.py                     # TOML loader
│   ├── algorithms/
│   │   ├── min_heap.py               # Indexed binary min-heap (decrease_key)
│   │   ├── shortest_path.py          # Dijkstra and A*
│   │   ├── landmarks.py              # ALT landmark heuristic
│   │   ├── multi_source.py           # Multi-source Dijkstra
│   │   ├── station_placement.py      # CELF greedy, 1-swap, certified upper bound, equity
│   │   ├── analytics.py              # Weighted stats, bands, ward ranking, Erlang-B
│   │   └── graph.py                  # Dict graph and compact CSR graph
│   ├── data/
│   │   ├── city_loader.py            # Snapshot loader, extra hospitals, cache digest
│   │   ├── snapshot.py               # Offline OSM snapshot read and write
│   │   ├── wards.py                  # Ward polygons and assignment
│   │   ├── capability.py             # Emergency definitions, evidence ladder, grading
│   │   └── calibration.py            # Measured traffic scenario from observed trips
│   └── api/
│       ├── app.py                    # CityService + FastAPI endpoints + /app mount
│       └── precomputed.py            # Fingerprinted committed answers
├── dashboard/
│   ├── streamlit_app.py              # Streamlit dashboard
│   └── theme.py
├── web-app/                          # React dashboard (Vite + TS + Tailwind v4)
│   ├── src/                          # pages/, components/, lib/ (api, controls, hooks, format)
│   ├── e2e/smoke.spec.ts             # 15 Playwright browser tests
│   └── dist/                         # Committed production build served at /app/
├── scripts/
│   ├── build_snapshot.py             # Fetch roads and hospitals from OSM
│   ├── fetch_population.py           # WorldPop raster to population cells
│   ├── fetch_capability_tags.py      # OSM speciality tags
│   ├── calibrate_traffic.py          # Calibrate the measured scenario
│   ├── precompute.py                 # Headline metrics
│   ├── precompute_responses.py       # Regenerate data/precomputed
│   ├── build_prebuilt.py             # Prebuilt dataset
│   ├── benchmark_algorithms.py       # Dijkstra vs A* vs NetworkX
│   ├── sensitivity.py                # Congestion and missing-hospital study
│   ├── robustness.py                 # Boundary and scenario-ensemble study
│   └── new_city.py                   # Scaffold another city
├── data/
│   ├── snapshot/                     # graph.npz, hospitals.csv, meta.json (9 MB OSM extract)
│   ├── population/                   # cells.csv, wards.geojson
│   ├── capability/                   # curated.csv (33 hospitals, sourced), osm_tags.csv
│   ├── calibration/traffic.json      # Measured traffic multiplier (x3.19)
│   ├── hospitals_extra.csv           # 14 hospitals missing from OSM
│   ├── precomputed/                  # 254 committed answers + fingerprint
│   ├── prebuilt/                     # Prebuilt dataset pickle
│   ├── benchmark_reference.json      # Stored benchmark results
│   └── templates/                    # Templates for curated hospitals, capabilities, observed trips
├── tests/                            # 61 pytest tests
└── docs/
    ├── case_study.md                 # Problem, method, results, limitations
    ├── architecture.md               # Model, complexity, limitations, deviations
    ├── hospital_capability_requirements.md
    ├── sensitivity.md
    ├── robustness.md
    ├── demo_script.md
    └── images/                       # Screenshots and demo GIFs used in this README
```

---

## Documentation index

| Document | Contents |
|---|---|
| [docs/case_study.md](docs/case_study.md) | Problem, approach, method, results, limitations, reproduction |
| [docs/architecture.md](docs/architecture.md) | Two modes, complexity, siting method, A\* heuristic, limitations, deviations from the handoff package |
| [docs/hospital_capability_requirements.md](docs/hospital_capability_requirements.md) | Requirements R1 to R14, evidence ladder, per-hospital results |
| [docs/sensitivity.md](docs/sensitivity.md) | Results against the congestion multiplier and missing hospitals |
| [docs/robustness.md](docs/robustness.md) | Study-area boundary and a 25-scenario ensemble |
| [docs/demo_script.md](docs/demo_script.md) | Walkthrough script for a demo |
| [docs/presentation/GoldenHour_AI_Case_Study.pptx](docs/presentation/GoldenHour_AI_Case_Study.pptx) | 8-slide case study presentation (problem, solution, feasibility, impact) |

---

## License

Released under the [MIT License](LICENSE). Road and hospital data are from OpenStreetMap contributors (ODbL); population is WorldPop 2020 (CC BY 4.0); the traffic calibration uses the public CNI 2022 BMTC bus GPS dataset.
