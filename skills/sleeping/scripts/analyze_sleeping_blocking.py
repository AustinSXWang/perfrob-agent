#!/usr/bin/env python3
from __future__ import annotations
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.cli import rows, write

def walk(node, by_id, seen, depth, max_depth):
    ident = node.get("id", id(node)); chain = [node]
    if ident in seen: return chain, "cycle_detected"
    if depth >= max_depth: return chain, "max_depth_reached"
    seen.add(ident); parent = by_id.get(node.get("waker_id"))
    if parent:
        tail, status = walk(parent, by_id, seen, depth + 1, max_depth); return chain + tail, status
    return chain, "complete"

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--input"); p.add_argument("--url"); p.add_argument("--output_dir", default="."); p.add_argument("--max_depth", type=int, default=8); p.add_argument("--top_n", type=int, default=5); a = p.parse_args(); blocks = rows(a, "SELECT ts, dur, tid, waker_id FROM thread_state WHERE state = 'Sleeping' ORDER BY dur DESC LIMIT 100", "blocks"); by_id = {x.get("id"): x for x in blocks}; chains = []
    for block in blocks[:a.top_n]:
        chain, status = walk(block, by_id, set(), 0, a.max_depth); chains.append({"root": block, "chain": chain, "status": status})
    result = {"status": "ready" if blocks else "insufficient_evidence", "blocks": blocks[:a.top_n], "wakeup_chains": chains, "reason": None if blocks else "缺少 Sleeping 阻塞事件"}; print(write(result, a)); return 0
if __name__ == "__main__": raise SystemExit(main())
