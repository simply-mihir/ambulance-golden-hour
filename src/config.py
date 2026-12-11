"""Project configuration loaded from TOML (see config/default.toml)."""

from __future__ import annotations

import os
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "default.toml"


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    path = Path(os.environ.get("GOLDENHOUR_CONFIG", DEFAULT_CONFIG))
    with path.open("rb") as f:
        return tomllib.load(f)
