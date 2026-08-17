#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--process"); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    candidates = rows(a, "SELECT pid, process_name, 1.0 AS confidence FROM process ORDER BY pid DESC LIMIT 100", "candidates")
    if a.process: result = {"status": "ready", "selected": a.process, "selection_policy": "explicit", "candidates": candidates}
    elif candidates:
        normalized = sorted(candidates, key=lambda x: float(x.get("confidence", 0) or 0), reverse=True)
        result = {"status": "ready", "selected": normalized[0].get("process_name") or normalized[0].get("name"), "selection_policy": "confidence_desc", "candidates": normalized}
    else: result = {"status": "insufficient_evidence", "reason": "未找到前台进程候选", "selected": None, "candidates": []}
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
