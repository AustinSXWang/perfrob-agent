#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT ts, value, name FROM counter WHERE name IN ('MemAvailable', 'MemFree') ORDER BY ts", "counters"); groups = collections.defaultdict(list)
    for x in data: groups[x.get("name", "unknown")].append(float(x.get("value", 0) or 0))
    summary = {k: {"samples": len(v), "min": min(v), "max": max(v), "latest": v[-1]} for k, v in groups.items()}; result = {"status": "ready" if data else "insufficient_evidence", "counters": summary, "reason": None if data else "缺少 MemAvailable/MemFree counter，不能据此判定内存正常"}; print(write(result, a, "analyze-memory_result.json")); return 0
if __name__ == "__main__": raise SystemExit(main())
