"""Precomputed answers for the views every visitor opens first.

A small free host (512 MB, slow shared CPU) cannot compute the default dashboard views quickly, and the
work needed to do so pushed it over its memory limit. This store holds the finished JSON for the controls
the dashboard offers by default (every travel-time target and traffic scenario, three proposed stations)
so those answers are read from disk: a cold start serves them at once and uses almost no memory.

The files are written by ``python -m scripts.precompute_responses`` and are tied to a fingerprint of the
code, configuration and data they were computed from. If any of those change, the store switches itself
off and the API computes live again (slower, never wrong). A test fails until the files are regenerated.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

from src.config import ROOT

STORE_DIR = ROOT / "data" / "precomputed"
MANIFEST = STORE_DIR / "manifest.json"

# Everything the stored answers depend on. Hashing this is cheap (a few MB) and done once per process.
_FINGERPRINT_GLOBS = (
    ("src", "*.py"),
    ("config", "*.toml"),
    ("data/snapshot", "*"),
    ("data/capability", "*.csv"),
    ("data/population", "*"),
    ("data/calibration", "*"),
)


def fingerprint(root: Path = ROOT) -> str:
    h = hashlib.sha256()
    for folder, pattern in _FINGERPRINT_GLOBS:
        base = root / folder
        if not base.exists():
            continue
        for f in sorted(p for p in base.rglob(pattern) if p.is_file() and "__pycache__" not in p.parts):
            h.update(f.relative_to(root).as_posix().encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def canonical_key(path: str, query: dict[str, str], allowed: set[str]) -> str:
    """Order-independent key; parameters the endpoint does not read are ignored."""
    pairs = sorted((k, v) for k, v in query.items() if k in allowed)
    return path + "?" + "&".join(f"{k}={v}" for k, v in pairs)


def _file_for(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest() + ".json.gz"


def dataset_identity(dataset: Any) -> dict[str, Any]:
    """Cheap description of the loaded city, so a store is never served in front of a different dataset."""
    return {
        "city": dataset.city_name,
        "nodes": len(dataset.graph.nodes) if hasattr(dataset.graph, "nodes") else None,
        "hospitals": len(dataset.hospitals),
        "population": round(float(dataset.total_population)),
    }


class Store:
    def __init__(self, directory: Path = STORE_DIR) -> None:
        self.directory = directory
        self._manifest: dict[str, Any] | None = None
        self._enabled: bool | None = None

    def _load(self) -> dict[str, Any]:
        if self._manifest is None:
            try:
                self._manifest = json.loads((self.directory / "manifest.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._manifest = {}
        return self._manifest

    def enabled_for(self, dataset: Any) -> bool:
        """True when the stored answers were computed from exactly this code, data and city."""
        if self._enabled is None:
            m = self._load()
            self._enabled = bool(
                m.get("entries")
                and m.get("fingerprint") == fingerprint()
                and m.get("dataset") == dataset_identity(dataset)
            )
        return self._enabled

    def get(self, key: str) -> bytes | None:
        """The stored response, gzip-compressed, or None."""
        name = self._load().get("entries", {}).get(key)
        if not name:
            return None
        try:
            return (self.directory / name).read_bytes()
        except OSError:
            return None


def write_store(responses: dict[str, bytes], dataset: Any, directory: Path = STORE_DIR) -> None:
    """Replace the store with these responses (key -> JSON bytes)."""
    directory.mkdir(parents=True, exist_ok=True)
    for old in directory.glob("*.json.gz"):
        old.unlink()
    entries: dict[str, str] = {}
    for key, body in sorted(responses.items()):
        name = _file_for(key)
        (directory / name).write_bytes(gzip.compress(body, compresslevel=9, mtime=0))
        entries[key] = name
    manifest = {"fingerprint": fingerprint(), "dataset": dataset_identity(dataset), "entries": entries}
    (directory / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
