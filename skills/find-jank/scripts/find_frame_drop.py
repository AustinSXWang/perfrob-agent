#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    events = rows(a, "SELECT ts, dur, pid, tid, thread_name FROM slice WHERE name LIKE '%frame%' ORDER BY ts", "events")
    groups = collections.defaultdict(list)
    for event in events: groups[(event.get("pid"), event.get("thread_name"), event.get("tid"))].append(event)
    grouped = []
    for key, values in groups.items():
        worst = max(values, key=lambda x: float(x.get("dur", 0) or 0)); grouped.append({"pid": key[0], "thread_name": key[1], "tid": key[2], "worst": worst, "events": values})
    result = {"status": "ready" if grouped else "insufficient_evidence", "groups": grouped, "event_count": len(events)}
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
