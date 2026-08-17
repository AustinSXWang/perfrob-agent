#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import dump_json, load_json
from skills._shared.state import aggregate
from skills._shared.thresholds import load_thresholds

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("trace"); p.add_argument("--output_dir", default="run"); p.add_argument("--events_json"); p.add_argument("--ranges_json"); p.add_argument("--start_us", type=float); p.add_argument("--end_us", type=float); p.add_argument("--pid", type=int); p.add_argument("--thresholds"); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); events = load_json(a.events_json, []) if a.events_json else []; events = events.get("events", []) if isinstance(events, dict) else events; ranges = load_json(a.ranges_json, {}).get("ranges", []) if a.ranges_json else []
    start = a.start_us if a.start_us is not None else (float(ranges[0]["start_us"]) if ranges else 0.0); end = a.end_us if a.end_us is not None else (float(ranges[0]["end_us"]) if ranges else max([float(x.get("ts", 0)) + float(x.get("dur", 0)) for x in events] + [start])); summary = aggregate(events, start, end, load_thresholds(a.thresholds)); anomalies = summary.pop("anomalies"); result = {"schema_version": "1.0", "meta": {"task_id": out.name, "trace_path": str(Path(a.trace).resolve()), "pid": a.pid, "window_start_us": start, "window_end_us": end}, "anomalies": anomalies, "evidence": [{"id": "evidence-thread-state", "source": "thread_state", "type": "event_list", "rows": len(events), "link": f"trace://{start}-{end}"}], "summary": summary}; dump_json(result, out / "standardized_analysis.json"); print(json.dumps(result, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
