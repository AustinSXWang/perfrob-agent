#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--fingerprint"); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); a = p.parse_args()
    fp = a.fingerprint
    if not fp and a.input:
        value = json.loads(Path(a.input).read_text(encoding="utf-8")); fp = value.get("fingerprint") if isinstance(value, dict) else None
    if not fp and a.url:
        metadata = rows(a, "SELECT name, str_value FROM metadata WHERE name LIKE '%fingerprint%' LIMIT 5", "rows")
        fp = next((row.get("str_value") or row.get("value") for row in metadata), None)
    fp = fp or ""
    product = next((part for part in re.split(r"[/:_-]", fp.lower()) if re.fullmatch(r"(?:sm|mt|exynos|kirin)\d+[a-z0-9]*", part)), "unknown")
    kb = Path(__file__).resolve().parents[1] / "references" / "chip_platform_knowledge_base.md"
    if not kb.exists(): kb = Path(__file__).resolve().parents[3] / "skills" / "references" / "chip_platform_knowledge_base.md"
    text = kb.read_text(encoding="utf-8") if kb.exists() else ""
    match = next((line for line in text.splitlines() if f"`{product}`" in line), None)
    result = {"status": "ready" if match else "insufficient_evidence", "fingerprint": fp or None, "product_code": product, "mapping": match, "source": str(kb)}
    print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
