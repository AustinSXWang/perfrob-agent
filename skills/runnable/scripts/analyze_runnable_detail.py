#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write
from skills._shared.thresholds import load_thresholds

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--thresholds"); p.add_argument("--wait_threshold_ms", type=float); a = p.parse_args(); spec = load_thresholds(a.thresholds); limit = a.wait_threshold_ms or float(spec["runnable"]["wait_threshold_ms"]); events = rows(a, "SELECT ts, dur, tid, cpu, state FROM thread_state WHERE state = 'Runnable' LIMIT 100000", "events"); long = [e for e in events if float(e.get("dur", 0) or 0) / 1000 >= limit]
    details = [{"event": e, "wait_ms": float(e.get("dur", 0) or 0) / 1000, "reason": "调度等待；缺少抢占证据" if not e.get("preemptor") else "被其他线程抢占", "confidence": "low" if not e.get("preemptor") else "medium", "evidence_refs": [f"runnable-{i+1:03d}"]} for i, e in enumerate(long)]
    result = {"status": "ready" if events else "insufficient_evidence", "wait_threshold_ms": limit, "candidate_events": len(events), "long_waits": details, "reason": None if events else "缺少 Runnable 事件"}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
