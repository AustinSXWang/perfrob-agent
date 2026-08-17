#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--top_n", type=int, default=10); a = p.parse_args(); data = rows(a, "SELECT process_name, thread_name, dur FROM sched_slice LIMIT 100000", "events"); totals = collections.defaultdict(float)
    for x in data: totals[(x.get("process_name"), x.get("thread_name"))] += float(x.get("dur", 0) or 0)
    top = [{"process_name": k[0], "thread_name": k[1], "duration_us": v} for k, v in sorted(totals.items(), key=lambda i: i[1], reverse=True)[:a.top_n]]; result = {"status": "ready" if data else "insufficient_evidence", "top": top}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
