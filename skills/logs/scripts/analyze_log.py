#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re
from datetime import timedelta
from pathlib import Path
from collections import Counter
from sys import path
path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.time_utils import parse_timestamp, expand_window

RULES = {"kill": re.compile(r"\b(kill|killed|force stop|am\s+kill)\b", re.I), "freeze": re.compile(r"\b(freeze|frozen|unfreeze|thaw)\b", re.I), "launch": re.compile(r"\b(starting|start proc|launch)\b", re.I)}

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--log_file"); p.add_argument("--output_dir", default="."); p.add_argument("--start_time"); p.add_argument("--end_time"); p.add_argument("--before_minutes", type=float, default=5); p.add_argument("--after_minutes", type=float, default=5); a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True)
    if not a.log_file or not Path(a.log_file).exists():
        result = {"status": "insufficient_evidence", "reason": "日志文件不存在", "matches": []}; (out / "analyze-log-conclusion.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"); return 0
    start, end = parse_timestamp(a.start_time), parse_timestamp(a.end_time); lines, matches = [], []
    with Path(a.log_file).open("r", encoding="utf-8", errors="replace") as fh:
        for number, line in enumerate(fh, 1):
            timestamp = parse_timestamp(line[:32]);
            if start and end and timestamp and not (start - timedelta(minutes=a.before_minutes) <= timestamp <= end + timedelta(minutes=a.after_minutes)): continue
            lines.append(line)
            for kind, rule in RULES.items():
                if rule.search(line): matches.append({"line": number, "kind": kind, "text": line.rstrip()})
    process_names = Counter()
    for line in lines:
        match = re.search(r"(?:start proc|force stopping|kill(?:ed)?|freeze)\s+([A-Za-z0-9._:-]+)", line, re.I)
        if match:
            process_names[match.group(1)] += 1
    conclusion = {"status": "ready" if matches else "insufficient_evidence", "reason": None if matches else "窗口内没有命中查杀/冻结/拉起规则", "counts": dict(Counter(x["kind"] for x in matches)), "top_processes": process_names.most_common(10), "matches": matches, "window": {"start": a.start_time, "end": a.end_time}}
    (out / "analyze-log.txt").write_text("".join(lines), encoding="utf-8"); (out / "analyze-log-conclusion.json").write_text(json.dumps(conclusion, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(conclusion, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
