#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write
from get_non_io_blocked_reason import classify

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--long_ms", type=float, default=100); a = p.parse_args(); data = rows(a, "SELECT ts, dur, name, reason FROM slice ORDER BY dur DESC LIMIT 100", "events"); long = [x for x in data if float(x.get("dur", 0) or 0) / 1000 >= a.long_ms]; result = {"status": "ready" if long else "insufficient_evidence", "long_threshold_ms": a.long_ms, "events": [{"event": x, "reason": classify(x.get("reason", x.get("name", "")))[0], "confidence": classify(x.get("reason", x.get("name", "")))[1]} for x in long]}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
