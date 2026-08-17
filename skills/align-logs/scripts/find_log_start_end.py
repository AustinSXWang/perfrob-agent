#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write
from skills._shared.time_utils import nearest

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--start_us", type=float, required=True); p.add_argument("--end_us", type=float, required=True); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    commits = rows(a, "SELECT ts, name, log_time FROM slice WHERE name LIKE '%commit%' ORDER BY ts", "commits")
    start, end = nearest(commits, "ts", a.start_us), nearest(commits, "ts", a.end_us)
    result = {"status": "ready" if start and end else "insufficient_evidence", "reason": None if start and end else "缺少可将 trace 时间映射到日志时间的 SurfaceFlinger commit 锚点", "start": start, "end": end, "time_base": "trace-nearest-commit"}
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
