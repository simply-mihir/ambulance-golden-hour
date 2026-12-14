"""The precomputed dashboard answers: tied to the code and data they came from, never served for another city."""

from __future__ import annotations

import gzip
import json
from types import SimpleNamespace

from src.api import precomputed


def _dataset(population: float = 1000.0):
    return SimpleNamespace(city_name="Testville", graph=SimpleNamespace(nodes={1: 0, 2: 0}),
                           hospitals=[object()], total_population=population)


def test_key_ignores_order_and_parameters_the_endpoint_does_not_read():
    a = precomputed.canonical_key("/api/v1/x", {"b": "2", "a": "1", "noise": "z"}, {"a", "b"})
    b = precomputed.canonical_key("/api/v1/x", {"a": "1", "b": "2"}, {"a", "b"})
    assert a == b


def test_store_round_trip_and_dataset_guard(tmp_path):
    key = precomputed.canonical_key("/api/v1/x", {"a": "1"}, {"a"})
    precomputed.write_store({key: json.dumps({"ok": True}).encode()}, _dataset(), tmp_path)
    store = precomputed.Store(tmp_path)
    assert store.enabled_for(_dataset())
    assert json.loads(gzip.decompress(store.get(key))) == {"ok": True}
    assert store.get("/api/v1/other?") is None
    # A different city or size must never be answered from these files.
    assert not precomputed.Store(tmp_path).enabled_for(_dataset(population=999.0))


def test_store_switches_off_when_code_or_data_change(tmp_path, monkeypatch):
    precomputed.write_store({"k": b"{}"}, _dataset(), tmp_path)
    monkeypatch.setattr(precomputed, "fingerprint", lambda *a, **k: "changed")
    assert not precomputed.Store(tmp_path).enabled_for(_dataset())


def test_missing_store_is_simply_disabled(tmp_path):
    assert not precomputed.Store(tmp_path / "nothing").enabled_for(_dataset())


def test_shipped_store_matches_current_code_and_data():
    """If this fails, run: python -m scripts.precompute_responses (and commit data/precomputed)."""
    manifest = json.loads((precomputed.STORE_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["fingerprint"] == precomputed.fingerprint(), "precomputed answers are stale"
    assert len(manifest["entries"]) > 100
    for name in manifest["entries"].values():
        assert (precomputed.STORE_DIR / name).exists()


def test_shipped_dataset_copy_is_found_without_a_local_cache(tmp_path, monkeypatch):
    """A fresh host has no data/cache; the committed compressed copy must be picked up (seconds, not minutes)."""
    import src.data.city_loader as loader

    monkeypatch.setattr(loader, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(loader, "load_snapshot", None, raising=False)  # rebuilding from the snapshot would fail
    ds = loader.load_bengaluru_dataset()
    assert ds.city_name == "Bengaluru" and len(ds.hospitals) > 50
