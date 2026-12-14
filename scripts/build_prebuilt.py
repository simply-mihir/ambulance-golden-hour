"""Ship the processed dataset: python -m scripts.build_prebuilt

Loads the dataset (building it if needed) and stores a compressed copy in data/prebuilt/, named by the
same input digest the loader uses. A host without the local cache then starts in seconds instead of minutes.
Run it after changing the road snapshot, hospitals, population or the settings that feed them.
"""

from __future__ import annotations

import gzip
import shutil

from src.data.city_loader import CACHE_DIR, PREBUILT_DIR, load_bengaluru_dataset


def main() -> None:
    before = set(CACHE_DIR.glob("*_v4_*.pkl"))
    load_bengaluru_dataset()
    current = max(CACHE_DIR.glob("*_v4_*.pkl"), key=lambda p: p.stat().st_mtime)
    PREBUILT_DIR.mkdir(parents=True, exist_ok=True)
    for old in PREBUILT_DIR.glob("*.pkl.gz"):
        old.unlink()
    target = PREBUILT_DIR / (current.name + ".gz")
    with current.open("rb") as src, gzip.open(target, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst)
    print(f"{target.name}: {target.stat().st_size / 1e6:.1f} MB (cache was {'new' if current not in before else 'existing'})")


if __name__ == "__main__":
    main()
