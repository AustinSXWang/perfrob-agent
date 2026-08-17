#!/usr/bin/env python3
"""Portable workspace and artifact paths for all Perf skills."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


def workspace_root() -> Path:
    configured = os.environ.get("PERF_WORKSPACE")
    if configured: return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[3]


def trace_processor_path() -> Path | None:
    configured = os.environ.get("PERF_TRACE_PROCESSOR")
    candidates = [Path(configured).expanduser() if configured else None, workspace_root() / ".tools" / "trace_processor", workspace_root() / ".tools" / "trace_processor_shell"]
    return next((candidate.resolve() for candidate in candidates if candidate and candidate.exists()), None)


def main() -> int:
    parser = argparse.ArgumentParser(); parser.add_argument("--task_id", default="default"); parser.add_argument("--output_root", default="runs"); args = parser.parse_args()
    root = workspace_root(); output = (root / args.output_root / f"run_{args.task_id}").resolve(); output.mkdir(parents=True, exist_ok=True); processor = trace_processor_path()
    result = {"workspace_root": str(root), "trace_processor": str(processor) if processor else None, "output_dir": str(output), "status": "ready" if processor else "missing_trace_processor"}
    print(json.dumps(result, ensure_ascii=False, indent=2)); return 0 if result["status"] == "ready" else 1


if __name__ == "__main__": raise SystemExit(main())
