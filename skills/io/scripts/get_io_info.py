#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT ts, dur, tid, pid FROM thread_state WHERE state = 'D' LIMIT 100000", "events"); result = {"status": "ready" if data else "insufficient_evidence", "io_duration_us": sum(float(x.get("dur", 0) or 0) for x in data), "io_count": len(data), "events": data}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
