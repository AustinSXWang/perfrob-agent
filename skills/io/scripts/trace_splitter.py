#!/usr/bin/env python3
from __future__ import annotations
import argparse, shutil
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("input"); p.add_argument("output"); p.add_argument("--start_us", type=float); p.add_argument("--end_us", type=float); a = p.parse_args(); src, dst = Path(a.input), Path(a.output); dst.parent.mkdir(parents=True, exist_ok=True)
    # Binary slicing needs a trace-aware decoder; preserve bytes and mark the requested window.
    shutil.copyfile(src, dst); print({"status": "copied", "input": str(src), "output": str(dst), "start_us": a.start_us, "end_us": a.end_us}); return 0
if __name__ == "__main__": raise SystemExit(main())
