#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); rows_in = rows(a, "SELECT ts, value, cpu FROM counter WHERE name LIKE '%freq%'", "events"); groups = collections.defaultdict(list)
    for row in rows_in: groups[str(row.get("cpu", "unknown"))].append(float(row.get("value", 0) or 0))
    result = {"status": "ready" if rows_in else "insufficient_evidence", "by_cpu": {k: {"samples": len(v), "average": sum(v) / len(v)} for k, v in groups.items()}}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
