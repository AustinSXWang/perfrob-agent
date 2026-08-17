#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, json
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("input"); p.add_argument("--output_dir", default="."); a = p.parse_args(); counts = collections.Counter(); lines = 0
    with Path(a.input).open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "f2fs" not in line.lower() or "read" not in line.lower(): continue
            lines += 1; counts[next((x for x in line.split() if "ino" in x.lower() or "file" in x.lower()), "unknown")] += 1
    result = {"status": "ready" if lines else "insufficient_evidence", "filesystem": "f2fs", "events": lines, "by_node": dict(counts)}; out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); (out / "f2fs-readpage-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"); print(result); return 0
if __name__ == "__main__": raise SystemExit(main())
