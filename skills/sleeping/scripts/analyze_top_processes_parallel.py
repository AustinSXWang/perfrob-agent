#!/usr/bin/env python3
from __future__ import annotations
import argparse, concurrent.futures, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--workers", type=int, default=4); a = p.parse_args(); data = rows(a, "SELECT pid, tid, process_name, thread_name FROM thread_state WHERE state = 'Sleeping' LIMIT 20", "threads")
    def inspect(item): return {"pid": item.get("pid"), "tid": item.get("tid"), "states": {"status": "delegated", "dimensions": ["running", "runnable", "io", "non_io"]}}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool: details = list(pool.map(inspect, data))
    result = {"status": "ready" if data else "insufficient_evidence", "threads": details}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
