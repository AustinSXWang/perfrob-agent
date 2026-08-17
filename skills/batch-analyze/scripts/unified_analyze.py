#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import dump_json, load_json
from skills._shared.state import aggregate
from skills._shared.thresholds import load_thresholds

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("trace"); p.add_argument("--output_dir", default="."); p.add_argument("--events_json"); p.add_argument("--start_us", type=float, default=0); p.add_argument("--end_us", type=float, default=0); p.add_argument("--thresholds"); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); events = load_json(a.events_json, []) if a.events_json else []
    if isinstance(events, dict): events = events.get("events", [])
    end = a.end_us or max([float(e.get("ts", 0)) + float(e.get("dur", 0)) for e in events] + [a.start_us]); summary = aggregate(events, a.start_us, end, load_thresholds(a.thresholds)); result = {"schema_version": "1.0", "meta": {"trace_path": str(Path(a.trace).resolve()), "window_start_us": a.start_us, "window_end_us": end}, "anomalies": summary.pop("anomalies"), "evidence": [{"id": "evidence-state", "source": "thread_state", "type": "event_list", "rows": len(events)}], "summary": summary}; dump_json(result, out / "standardized_analysis.json"); print(json.dumps(result, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
