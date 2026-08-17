#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--cpu_count", type=int); a = p.parse_args(); data = rows(a, "SELECT ts, dur, cpu FROM sched_slice LIMIT 100000", "events"); cpu_count = a.cpu_count or max([int(x.get("cpu", 0)) for x in data if str(x.get("cpu", "")).isdigit()] + [0]) + 1; busy = sum(float(x.get("dur", 0) or 0) for x in data); window = max([float(x.get("ts", 0)) + float(x.get("dur", 0) or 0) for x in data], default=0) - min([float(x.get("ts", 0)) for x in data], default=0); load = busy / (window * cpu_count) if window and cpu_count else None
    result = {"status": "ready" if data else "insufficient_evidence", "cpu_count": cpu_count, "busy_duration_us": busy, "window_duration_us": window, "cpu_load": load, "reason": None if data else "缺少调度事件"}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
