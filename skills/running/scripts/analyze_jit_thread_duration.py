#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT ts, dur, thread_name FROM sched_slice WHERE thread_name LIKE '%Jit%' OR thread_name LIKE '%jit%'", "events"); result = {"status": "ready" if data else "insufficient_evidence", "jit_duration_us": sum(float(x.get("dur", 0) or 0) for x in data), "events": data}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
