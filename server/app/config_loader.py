from __future__ import annotations

import json
from pathlib import Path

from .models import AppConfig

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "cameras.json"
ZONES_PATH = Path(__file__).resolve().parent.parent / "config" / "zones.json"


def load_config() -> AppConfig:
    with CONFIG_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    return AppConfig.model_validate(data)


def save_config(config: AppConfig) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(config.model_dump(), f, indent=2)


def load_zones() -> dict[str, list[dict]]:
    if not ZONES_PATH.exists():
        return {}
    with ZONES_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def save_zones(zones: dict[str, list[dict]]) -> None:
    ZONES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with ZONES_PATH.open("w", encoding="utf-8") as f:
        json.dump(zones, f, indent=2)
