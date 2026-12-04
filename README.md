# Golden Hour: City Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **ambulance response-time deserts** (> 10 min and > 20 min) across a city's OpenStreetMap road network and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

## Core Algorithms (Implemented from Scratch)
- **Custom Binary Min-Heap** (`src/algorithms/min_heap.py`) — zero `heapq` usage.
- **Dijkstra's Algorithm & A\*** (`src/algorithms/shortest_path.py`) — point-to-point shortest-time routing with Haversine admissible heuristic.
- **Multi-Source Dijkstra** (`src/algorithms/multi_source.py`) — simultaneous wave expansion from all existing hospitals/stations to compute city-wide travel-time coverage.
- **Greedy Maximum-Coverage Placement** (`src/algorithms/station_placement.py`) — iteratively selects $k$ candidate station locations that maximize newly covered population within the target response-time threshold (10 min / 20 min).

## Features
- Real road network & hospital POIs via `osmnx` (OpenStreetMap) + ward-level population mapping.
- Interactive heatmap of ambulance response times across the city.
- Click-anywhere routing: see the exact road path and travel time from the nearest hospital/station (and compare before vs. after adding new stations).
- Interactive $k$-station slider showing newly covered population (e.g., *"Adding 3 stations brings X.X lakh people inside the 10-minute golden window"*).
