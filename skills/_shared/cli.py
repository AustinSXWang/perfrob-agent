from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .jsonio import dump_json, load_json
from .trace import ServiceInfo, TraceService


def parser(description: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--input", help="fixture JSON input")
    p.add_argument("--url", help="Trace Processor query URL")
    p.add_argument("--output_dir", default=".")
    return p


def rows(args: argparse.Namespace, sql: str, key: str | None = None) -> list[dict[str, Any]]:
    if args.input:
        value = load_json(args.input, [])
        if isinstance(value, dict):
            value = value.get(key or "rows", value.get("events", value.get("data", [])))
        return list(value or [])
    if args.url:
        return TraceService(ServiceInfo(0, 0, args.url.rsplit("/", 1)[0], args.url, "", 0)).query(sql)
    return []


def write(value: Any, args: argparse.Namespace, name: str = "analysis") -> Path:
    target = Path(args.output_dir) / (name if name.endswith(".json") else f"{name}-result.json")
    return dump_json(value, target)


def emit(value: Any, path: Path) -> None:
    print(path)
    if value.get("status") == "insufficient_evidence":
        print("不足以判定: " + str(value.get("reason", "缺少证据")), file=sys.stderr)
