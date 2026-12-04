# Golden Hour: City Ambulance Coverage & Station Placement

An interactive geospatial routing and facility-location system that identifies **ambulance response-time deserts** (> 10 min and > 20 min) across Bengaluru's OpenStreetMap road network and recommends optimal locations for **$k$ new ambulance stations** using custom graph algorithms.

## Core Algorithms (Implemented from Scratch)
- **Custom Binary Min-Heap** ([src/algorithms/min_heap.py](src/algorithms/min_heap.py)) — array-backed binary min-heap with insertion-sequence tie-breaking (zero `heapq` usage).
- **Dijkstra's Algorithm & A\*** ([src/algorithms/shortest_path.py](src/algorithms/shortest_path.py)) — point-to-point shortest-time routing with an admissible Haversine travel-time heuristic.
- **Multi-Source Dijkstra** ([src/algorithms/multi_source.py](src/algorithms/multi_source.py)) — simultaneous wave expansion from all existing hospitals/stations to map city-wide response times.
- **Greedy Maximum-Coverage Placement** ([src/algorithms/station_placement.py](src/algorithms/station_placement.py)) — iteratively selects $k$ candidate station locations that maximize newly covered population within the 10-minute or 20-minute window.

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run unit & API integration tests
pytest -v

# Start the interactive dashboard (first run downloads & caches Bengaluru OSMnx data)
uvicorn src.api.app:app --host 127.0.0.1 --port 8000
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser:
- View the **response-time heatmap** (green <= 10 min, amber 10-20 min, red > 20 min).
- **Click any spot** on the map to trace the shortest-time ambulance route and compare **A\* vs Dijkstra** nodes explored.
- Drag the **$k$ stations slider** to place new ambulance stations and watch newly covered population update live.
