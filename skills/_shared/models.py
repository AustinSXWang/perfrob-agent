from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


STATES = ("running", "runnable", "sleeping", "io", "non_io")


@dataclass
class Evidence:
    id: str
    source: str
    type: str = "event_list"
    link: str | None = None
    rows: int = 0
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class Anomaly:
    id: str
    dimension: str
    severity: str
    actual: float | None
    threshold: float | None
    ratio: float | None
    reason: str
    evidence_refs: list[str] = field(default_factory=list)
    conclusion: str = "不足以判定"


def evidence_from(value: dict[str, Any], index: int = 0) -> Evidence:
    return Evidence(
        id=str(value.get("id", f"evidence-{index + 1:03d}")),
        source=str(value.get("source", "unknown")),
        type=str(value.get("type", "event_list")),
        link=value.get("link"),
        rows=int(value.get("rows", 0) or 0),
        details=dict(value.get("details", {})),
    )


def anomaly_from(value: dict[str, Any], index: int = 0) -> Anomaly:
    return Anomaly(
        id=str(value.get("id", f"anom-{index + 1:03d}")),
        dimension=str(value.get("dimension", "unknown")),
        severity=str(value.get("severity", "unknown")),
        actual=value.get("actual"),
        threshold=value.get("threshold"),
        ratio=value.get("ratio"),
        reason=str(value.get("reason", "")),
        evidence_refs=list(value.get("evidence_refs", [])),
        conclusion=str(value.get("conclusion", "不足以判定")),
    )


def standardized(meta: dict[str, Any] | None = None, anomalies: list[dict[str, Any]] | None = None,
                 evidence: list[dict[str, Any]] | None = None, summary: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "meta": meta or {},
        "anomalies": anomalies or [],
        "evidence": evidence or [],
        "summary": summary or {},
    }


def strip_dynamic(value: Any) -> Any:
    """Remove identifiers that make cross-sample clustering unstable."""
    dynamic = {"pid", "tid", "timestamp", "ts", "trace_path", "started_at", "ended_at", "start_time", "end_time"}
    if isinstance(value, dict):
        return {k: strip_dynamic(v) for k, v in value.items() if k.lower() not in dynamic}
    if isinstance(value, list):
        return [strip_dynamic(v) for v in value]
    return value


def asdict_model(value: Any) -> dict[str, Any]:
    return asdict(value) if hasattr(value, "__dataclass_fields__") else value
