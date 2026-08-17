#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT ts, dur, thread_name, hit FROM io_events WHERE thread_name LIKE '%readahead%' LIMIT 100000", "events"); hits = sum(bool(x.get("hit")) for x in data); result = {"status": "ready" if data else "insufficient_evidence", "events": len(data), "hits": hits, "effectiveness": hits / len(data) if data else None, "conclusion": "预读有效" if data and hits / len(data) >= 0.5 else "不足以判定"}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
