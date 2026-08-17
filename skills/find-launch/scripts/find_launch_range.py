#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--process_name"); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    data = rows(a, "SELECT ts, dur, name FROM slice WHERE name GLOB 'launching:*' ORDER BY ts", "ranges")
    if a.process_name: data = [r for r in data if a.process_name in str(r.get("name", "")) or a.process_name in str(r.get("process_name", ""))]
    ranges = [{"start_us": float(r.get("ts", 0)), "end_us": float(r.get("ts", 0)) + float(r.get("dur", 0)), "source": "launching_slice", "reason": "matched launching slice"} for r in data]
    ranges.sort(key=lambda r: (r["end_us"] - r["start_us"], r["end_us"]), reverse=True)
    result = {"status": "ready" if ranges else "insufficient_evidence", "reason": None if ranges else "缺少 launching slice，未能匹配启动范围", "ranges": ranges}
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
