# 2–3 minute demo

Run `python -m scripts.precompute` first and read numbers from its output. Say
whether the header shows "Live OSM" or "Fallback Mesh".

1. Problem: road layout and where people live decide whether hospitals are reachable.
2. Overview (k = 0): represented population, % within target, people outside it.
3. Coverage Map: click an underserved point; show hospital, route, estimated time.
4. Population: histogram, cumulative curve, worst wards.
5. Optimization: move k through 1, 2, 3 and call out each marginal gain.
6. Before / After: the two synchronized maps and most-improved wards.
7. Algorithms: A* matches Dijkstra and NetworkX while expanding fewer nodes.

Always say "estimated road travel time", never "response time".
