#!/usr/bin/env python3
from __future__ import annotations
import argparse, html, json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import load_json, dump_json
from skills._shared.models import strip_dynamic

def collect(inputs):
    result = []
    for raw in inputs:
        path = Path(raw)
        files = [path] if path.is_file() else sorted(path.rglob("*.json"))
        for file in files:
            value = load_json(file)
            if isinstance(value, dict) and ("anomalies" in value or "findings" in value or "schema_version" in value): result.append((file, value))
    return result

def findings(value):
    """Return the common anomaly view for legacy and specialized results."""
    rows = value.get("anomalies") or value.get("findings") or []
    normalized = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        actual = row.get("actual", row.get("actual_max_ms", row.get("actual_avg_ms")))
        if row.get("actual_avg_ms") is not None and row.get("actual_max_ms") is not None:
            actual = f"avg={row['actual_avg_ms']} ms; max={row['actual_max_ms']} ms"
        normalized.append({
            "id": row.get("id"),
            "dimension": row.get("dimension") or row.get("id") or "unknown",
            "severity": row.get("severity", "unknown"),
            "conclusion": row.get("conclusion", "不足以判定"),
            "evidence_refs": row.get("evidence_refs", []),
            "actual": actual,
            "threshold": row.get("threshold", row.get("threshold_ms")),
        })
    return normalized

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input", nargs="+", required=True); p.add_argument("--output_dir", default="."); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); samples = collect(a.input)
    merged = {"schema_version": "1.0", "samples": [{"source": str(f), "result": value} for f, value in samples]}; dump_json(merged, out / "report.json"); dump_json(strip_dynamic(merged), out / "standardized_analysis.json")
    rows = []
    for file, value in samples:
        for anomaly in findings(value): rows.append(f"<tr><td>{html.escape(str(file))}</td><td>{html.escape(str(anomaly.get('dimension')))}</td><td>{html.escape(str(anomaly.get('severity')))}</td><td>{html.escape(str(anomaly.get('conclusion')))}</td><td>{html.escape(str(anomaly.get('actual')))}</td><td>{html.escape(str(anomaly.get('threshold')))}</td><td>{html.escape(', '.join(map(str, anomaly.get('evidence_refs', []))))}</td></tr>")
    body = "<h1>Perf 性能报告</h1><table><tr><th>来源</th><th>维度</th><th>严重度</th><th>结论</th><th>实际值</th><th>阈值</th><th>证据</th></tr>" + "".join(rows) + "</table>" if rows else "<h1>Perf 性能报告</h1><p>没有可判定异常；请检查证据是否缺失。</p>"
    markdown = ["# Perf 性能报告", ""]
    for file, value in samples:
        markdown.append(f"## {file}")
        markdown.append("")
        for anomaly in findings(value):
            markdown.append(f"- **{anomaly['severity']}** `{anomaly['dimension']}`：{anomaly['conclusion']}（实际值：{anomaly['actual']}，阈值：{anomaly['threshold']}；证据：{', '.join(map(str, anomaly['evidence_refs'])) or '无'}）")
        markdown.append("")
    (out / "report.md").write_text("\n".join(markdown), encoding="utf-8")
    (out / "report.html").write_text("<!doctype html><meta charset='utf-8'><style>body{font-family:sans-serif}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:6px}</style>" + body, encoding="utf-8"); print(out / "report.html"); return 0
if __name__ == "__main__": raise SystemExit(main())
