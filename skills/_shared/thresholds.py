from __future__ import annotations

from pathlib import Path
from typing import Any

from .jsonio import load_json


DEFAULTS: dict[str, Any] = {
    "schema_version": "1.0",
    "device": "default",
    "severity_ratio": {"high": 2.0, "medium": 1.5, "low": 1.2},
    "state_ratio": {
        "running": {"low": 0.2, "medium": 0.4, "high": 0.6},
        "runnable": {"low": 0.1, "medium": 0.2, "high": 0.35},
        "sleeping": {"low": 0.4, "medium": 0.6, "high": 0.8},
        "io": {"low": 0.05, "medium": 0.1, "high": 0.2},
        "non_io": {"low": 0.05, "medium": 0.1, "high": 0.2},
    },
    "runnable": {"wait_threshold_ms": 50, "max_queries_per_event": 8},
    "frame_drop": {"long_frame_ms": 200},
    "io": {"top_n": 10, "long_io_ms": 100},
    "log": {"before_minutes": 5, "after_minutes": 5},
}


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_thresholds(path: str | Path | None = None) -> dict[str, Any]:
    custom = load_json(path, {}) if path else {}
    return _merge(DEFAULTS, custom if isinstance(custom, dict) else {})


def severity(actual: float, threshold: float, config: dict[str, Any] | None = None) -> tuple[str, float]:
    if threshold <= 0:
        return ("unknown", 0.0)
    ratio = actual / threshold
    bands = (config or DEFAULTS).get("severity_ratio", DEFAULTS["severity_ratio"])
    if ratio >= float(bands.get("high", 2.0)):
        return "high", ratio
    if ratio >= float(bands.get("medium", 1.5)):
        return "medium", ratio
    if ratio >= float(bands.get("low", 1.2)):
        return "low", ratio
    return "normal", ratio
