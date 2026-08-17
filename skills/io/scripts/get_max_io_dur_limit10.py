#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--top_n", type=int, default=10); a = p.parse_args(); data = rows(a, "SELECT ts, dur, filename, inode, lba FROM io_events ORDER BY dur DESC LIMIT 100", "events"); result = {"status": "ready" if data else "insufficient_evidence", "long_io": sorted(data, key=lambda x: float(x.get("dur", 0) or 0), reverse=True)[:a.top_n]}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
