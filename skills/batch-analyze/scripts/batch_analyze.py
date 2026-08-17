#!/usr/bin/env python3
from __future__ import annotations
import argparse, concurrent.futures, json, subprocess, sys
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("input"); p.add_argument("--output_dir", default="batch-run"); p.add_argument("--workers", type=int, default=2); a = p.parse_args(); source = Path(a.input); traces = [source] if source.is_file() else sorted(x for x in source.rglob("*") if x.suffix.lower() in {".pftrace", ".ftrace", ".perfetto"}); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True)
    def run(trace):
        folder = out / trace.stem; folder.mkdir(parents=True, exist_ok=True); command = [sys.executable, str(Path(__file__).with_name("unified_analyze.py")), str(trace), "--output_dir", str(folder)]; proc = subprocess.run(command, text=True, capture_output=True); return {"trace": str(trace), "status": "ready" if proc.returncode == 0 else "failed", "output_dir": str(folder), "error": proc.stderr[-1000:] if proc.returncode else None}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool: samples = list(pool.map(run, traces))
    summary = {"sample_count": len(samples), "ready": sum(x["status"] == "ready" for x in samples), "failed": sum(x["status"] == "failed" for x in samples), "samples": samples}; (out / "batch-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(summary, ensure_ascii=False)); return 0 if not summary["failed"] else 1
if __name__ == "__main__": raise SystemExit(main())
