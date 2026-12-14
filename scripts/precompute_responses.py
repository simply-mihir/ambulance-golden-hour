"""Write the precomputed dashboard answers: python -m scripts.precompute_responses

Run it after any change to the code, configuration or data (a test tells you when). It computes each
default view once, here, so the free host only has to read files. See src/api/precomputed.py.
"""

from __future__ import annotations

import os
import sys
import time

os.environ["GOLDENHOUR_NO_PRECOMPUTED"] = "1"  # always compute, never read the store being rebuilt

from fastapi.testclient import TestClient  # noqa: E402

import src.api.app as app_module  # noqa: E402
from src.api import precomputed  # noqa: E402
from src.config import load_config  # noqa: E402

EVIDENCE = ("confirmed", "tagged", "name", "probable")
EMERGENCIES = ("general", "trauma", "cardiac", "stroke", "obstetric", "paediatric", "neonatal", "burns")
STATIONS = (0, 3)  # no new stations (the baseline) and the dashboard's default of three


def requests_to_store() -> list[tuple[str, dict[str, str]]]:
    cfg = load_config()
    thresholds = [str(t) for t in cfg["coverage"]["thresholds_min"]]
    scenarios = list(app_module._scenarios())
    out: list[tuple[str, dict[str, str]]] = [("/api/v1/meta", {}), ("/api/v1/wards/boundaries", {})]
    for t in thresholds:
        for s in scenarios:
            for k in STATIONS:
                base = {"threshold_min": t, "k": str(k), "mode": "ambulance_reach", "scenario": s,
                        "candidate_strategy": "underserved_population"}
                out.append(("/api/v1/overview", {**base, "busy_pct": "0"}))
                out.append(("/api/v1/coverage/cells", base))
                out.append(("/api/v1/wards", base))
            out.append(("/api/v1/hospitals", {"threshold_min": t, "scenario": s}))
            for ev in EVIDENCE:
                out.append(("/api/v1/capability/coverage", {"threshold_min": t, "scenario": s, "min_evidence": ev}))
    for em in EMERGENCIES:
        for ev in EVIDENCE:
            out.append(("/api/v1/capability/hospitals", {"emergency": em, "min_evidence": ev}))
    return out


def main() -> int:
    client = TestClient(app_module.app)
    service = app_module.get_service()
    reqs = requests_to_store()
    responses: dict[str, bytes] = {}
    start = time.time()
    for i, (path, params) in enumerate(reqs, 1):
        r = client.get(path, params=params)
        if r.status_code != 200:
            print(f"skip {path} {params}: HTTP {r.status_code}")
            continue
        key = precomputed.canonical_key(path, params, app_module._declared_query_names(path) or set())
        responses[key] = r.content
        if i % 20 == 0 or i == len(reqs):
            print(f"{i}/{len(reqs)} done, {time.time() - start:.0f}s", flush=True)
    precomputed.write_store(responses, service.dataset)
    size = sum(f.stat().st_size for f in precomputed.STORE_DIR.glob("*.json.gz"))
    print(f"stored {len(responses)} answers, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
