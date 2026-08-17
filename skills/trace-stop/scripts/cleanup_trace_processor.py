#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.trace import cleanup_service

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--output_dir", default="."); a = p.parse_args()
    print(json.dumps(cleanup_service(a.output_dir), ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
