#!/usr/bin/env python3
from __future__ import annotations
import argparse, collections, json, re
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("input"); p.add_argument("--output_dir", default="."); a = p.parse_args(); values = []
    with Path(a.input).open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            match = re.search(r"(?:lba|sector)[=:\s]+(\d+)", line, re.I)
            if match: values.append(match.group(1))
    counts = collections.Counter(values); repeated = {k: v for k, v in counts.items() if v > 1}; result = {"status": "ready" if values else "insufficient_evidence", "total": len(values), "unique": len(counts), "repeated": repeated}; out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True); (out / "repeated-lba-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"); print(result); return 0
if __name__ == "__main__": raise SystemExit(main())
