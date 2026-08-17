#!/usr/bin/env python3
from __future__ import annotations
import argparse, csv, json
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input_dir", required=True); p.add_argument("--output", default="analysis.xlsx"); a = p.parse_args(); files = sorted(Path(a.input_dir).rglob("standardized_analysis.json")); rows = []
    for file in files:
        value = json.loads(file.read_text(encoding="utf-8"));
        for anomaly in value.get("anomalies", []): rows.append({"source": str(file), "dimension": anomaly.get("dimension"), "severity": anomaly.get("severity"), "actual": anomaly.get("actual"), "threshold": anomaly.get("threshold"), "conclusion": anomaly.get("conclusion")})
    target = Path(a.output); target.parent.mkdir(parents=True, exist_ok=True)
    try:
        from openpyxl import Workbook
        book = Workbook(); sheet = book.active; headers = ["source", "dimension", "severity", "actual", "threshold", "conclusion"]; sheet.append(headers)
        for row in rows: sheet.append([row.get(h) for h in headers])
        book.save(target); result = {"status": "ready", "format": "xlsx", "rows": len(rows), "output": str(target)}
    except ImportError:
        csv_target = target.with_suffix(".csv");
        with csv_target.open("w", newline="", encoding="utf-8") as fh:
            headers = ["source", "dimension", "severity", "actual", "threshold", "conclusion"]; writer = csv.DictWriter(fh, fieldnames=headers); writer.writeheader(); writer.writerows(rows)
        result = {"status": "fallback", "format": "csv", "rows": len(rows), "output": str(csv_target), "reason": "openpyxl 未安装"}
    print(json.dumps(result, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
