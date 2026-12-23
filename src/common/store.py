"""Small output helpers."""
from __future__ import annotations

import json
from typing import Any

from src.common import config


def save_json(name: str, data: Any) -> None:
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    (config.OUTPUT_DIR / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_requests() -> dict[str, list[str]]:
    return json.loads((config.DATA_DIR / "requests.json").read_text(encoding="utf-8"))
