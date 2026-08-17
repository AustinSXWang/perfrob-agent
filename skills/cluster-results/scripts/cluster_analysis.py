#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, html, json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import load_json, dump_json

def normalize(value):
    if not isinstance(value, (int, float)): return value
    return round(float(value), 4)
def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input_dir", required=True); p.add_argument("--output_dir", default="."); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); files = sorted(Path(a.input_dir).rglob("standardized_analysis.json")); groups = collections.defaultdict(list)
    for file in files:
        value = load_json(file, {}); anomalies = value.get("anomalies", []) if isinstance(value, dict) else []
        for anomaly in anomalies:
            key = (anomaly.get("dimension", "unknown"), anomaly.get("conclusion", "不足以判定")); groups[key].append({"source": str(file), "severity": anomaly.get("severity"), "actual": normalize(anomaly.get("actual"))})
    summary = {"sample_count": len(files), "cluster_count": len(groups), "clusters": [{"dimension": k[0], "conclusion": k[1], "count": len(v), "samples": v} for k, v in groups.items()]}; dump_json(summary, out / "cluster-summary.json")
    html_rows = "".join(f"<tr><td>{html.escape(str(c['dimension']))}</td><td>{html.escape(str(c['conclusion']))}</td><td>{c['count']}</td></tr>" for c in summary["clusters"]); (out / "cluster-report.html").write_text("<meta charset='utf-8'><h1>Perf 聚类</h1><table><tr><th>维度</th><th>结论</th><th>样本数</th></tr>" + html_rows + "</table>", encoding="utf-8"); print(json.dumps(summary, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
