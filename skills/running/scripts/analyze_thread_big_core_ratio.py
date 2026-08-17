#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--big_cpus", default=""); a = p.parse_args(); events = rows(a, "SELECT ts, dur, cpu FROM sched_slice LIMIT 100000", "events")
    big = {int(x) for x in a.big_cpus.split(",") if x.strip().isdigit()}; total = sum(float(x.get("dur", 0) or 0) for x in events); big_time = sum(float(x.get("dur", 0) or 0) for x in events if x.get("cpu") in big)
    result = {"status": "ready" if events else "insufficient_evidence", "big_core_duration_us": big_time, "total_duration_us": total, "big_core_ratio": big_time / total if total else None, "events": len(events)}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
