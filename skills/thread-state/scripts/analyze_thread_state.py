#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write
from skills._shared.queries import thread_state
from skills._shared.state import aggregate
from skills._shared.thresholds import load_thresholds

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--pid", type=int, required=True); p.add_argument("--tid", type=int); p.add_argument("--thread_name"); p.add_argument("--start_time", type=float, required=True); p.add_argument("--end_time", type=float, required=True); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--thresholds"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    events = rows(a, thread_state(a.pid, a.tid, int(a.start_time), int(a.end_time)), "events")
    result = aggregate(events, a.start_time, a.end_time, load_thresholds(a.thresholds)); result.update({"status": "ready" if events else "insufficient_evidence", "pid": a.pid, "tid": a.tid, "thread_name": a.thread_name, "events": events, "reason": None if events else "窗口内没有 thread_state 事件"})
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
