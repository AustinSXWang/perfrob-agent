#!/usr/bin/env python3
"""Convert a trace with an installed trace_to_text binary, or preserve text fixtures."""
from __future__ import annotations
import argparse, shutil, subprocess
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("input"); p.add_argument("output"); p.add_argument("--binary", default="trace_to_text"); a = p.parse_args(); src, dst = Path(a.input), Path(a.output); dst.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix in {".txt", ".log", ".ftrace"}:
        shutil.copyfile(src, dst); print({"status": "ready", "mode": "copy", "output": str(dst)}); return 0
    try:
        proc = subprocess.run([a.binary, str(src)], check=True, text=True, capture_output=True); dst.write_text(proc.stdout, encoding="utf-8"); print({"status": "ready", "mode": "decoder", "output": str(dst)}); return 0
    except (OSError, subprocess.CalledProcessError) as exc:
        print({"status": "insufficient_evidence", "reason": f"trace_to_text 不可用: {exc}"}); return 1
if __name__ == "__main__": raise SystemExit(main())
