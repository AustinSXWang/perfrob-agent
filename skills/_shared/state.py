from __future__ import annotations

from collections import defaultdict
from typing import Any

from .models import STATES
from .thresholds import severity


def canonical_state(raw: str | None) -> str:
    state = (raw or "unknown").lower().replace(" ", "_")
    if state in {"running", "runnable", "sleeping"}: return state
    if state in {"d", "uninterruptible", "io", "iowait"} or "io" in state: return "io"
    if state in {"unknown", "dead"}: return "non_io"
    return "non_io"


def aggregate(events: list[dict[str, Any]], start_us: float, end_us: float, threshold_config: dict[str, Any] | None = None) -> dict[str, Any]:
    duration = max(0.0, end_us - start_us)
    totals: dict[str, float] = defaultdict(float)
    raw: dict[str, float] = defaultdict(float)
    for row in events:
        ts, dur = float(row.get("ts", 0)), max(0.0, float(row.get("dur", 0)))
        clipped = max(0.0, min(ts + dur, end_us) - max(ts, start_us))
        if not clipped: continue
        original = str(row.get("state", "unknown")); state = canonical_state(original)
        raw[original] += clipped; totals[state] += clipped
    ratios = {state: (totals[state] / duration if duration else 0.0) for state in STATES}
    anomalies = []
    spec = (threshold_config or {}).get("state_ratio", {})
    for state, actual in ratios.items():
        threshold = float(spec.get(state, {}).get("high", 1.0))
        level, ratio = severity(actual, threshold, threshold_config)
        if level != "normal":
            anomalies.append({"id": f"anom-{len(anomalies)+1:03d}", "dimension": state, "severity": level, "actual": actual, "threshold": threshold, "ratio": ratio, "reason": f"{state} 占比超过阈值", "evidence_refs": [f"evidence-state-{state}"], "conclusion": "需要专项下钻"})
    return {"window_duration_us": duration, "window_duration_ms": duration / 1000, "raw_state_duration_us": dict(raw), "state_duration_us": dict(totals), "state_ratio": ratios, "anomalies": anomalies}
