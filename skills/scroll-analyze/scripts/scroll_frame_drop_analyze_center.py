#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.jsonio import dump_json, load_json
from skills._shared.state import aggregate
from skills._shared.thresholds import load_thresholds

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("trace"); p.add_argument("--output_dir", default="run"); p.add_argument("--events_json"); p.add_argument("--frame_json", required=True); p.add_argument("--thresholds"); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); frames = load_json(a.frame_json, {}); groups = frames.get("groups", []) if isinstance(frames, dict) else []; worst = [g.get("worst", {}) for g in groups if g.get("worst")]; start = min([float(x.get("ts", 0)) for x in worst] + [0]); end = max([float(x.get("ts", 0)) + float(x.get("dur", 0)) for x in worst] + [start]); events = load_json(a.events_json, []) if a.events_json else []; events = events.get("events", []) if isinstance(events, dict) else []; summary = aggregate(events, start, end, load_thresholds(a.thresholds)); anomalies = summary.pop("anomalies"); anomalies.insert(0, {"id": "anom-frame-drop", "dimension": "frame_drop", "severity": "high" if worst else "unknown", "actual": max([float(x.get("dur", 0)) / 1000 for x in worst] + [0]), "threshold": load_thresholds(a.thresholds)["frame_drop"]["long_frame_ms"], "ratio": None, "reason": "检测到丢帧窗口" if worst else "缺少丢帧事件", "evidence_refs": ["evidence-frame-drop"], "conclusion": "需要线程状态下钻" if worst else "不足以判定"}); result = {"schema_version": "1.0", "meta": {"trace_path": str(Path(a.trace).resolve()), "window_start_us": start, "window_end_us": end}, "anomalies": anomalies, "evidence": [{"id": "evidence-frame-drop", "source": "frame_timeline", "type": "event_list", "rows": len(worst), "details": {"groups": len(groups)}}], "summary": summary}; dump_json(result, out / "standardized_analysis.json"); print(json.dumps(result, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
