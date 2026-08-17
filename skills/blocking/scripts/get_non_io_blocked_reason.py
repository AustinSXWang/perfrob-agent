#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def classify(row):
    text = str(row).lower()
    if any(x in text for x in ("mutex", "lock", "monitor")): return "lock", 0.8
    if any(x in text for x in ("binder", "ipc", "transaction")): return "binder_ipc", 0.8
    if any(x in text for x in ("sched", "runnable", "preempt")): return "scheduling_wait", 0.6
    return "unknown_wakeup", 0.2
def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args(); data = rows(a, "SELECT ts, dur, name, reason FROM slice ORDER BY dur DESC LIMIT 100", "events"); details = []
    for item in data:
        reason, confidence = classify(item.get("reason", item.get("name", ""))); details.append({"event": item, "reason": reason, "confidence": confidence, "evidence_refs": [f"non-io-{len(details)+1:03d}"]})
    result = {"status": "ready" if data else "insufficient_evidence", "attributions": details}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
