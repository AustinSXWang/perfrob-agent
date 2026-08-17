#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT name, value FROM process_counter WHERE name LIKE '%jit%' OR name LIKE '%compile%'", "events"); result = {"status": "ready" if data else "insufficient_evidence", "compile_events": data, "reason": None if data else "缺少编译优化级别证据"}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
