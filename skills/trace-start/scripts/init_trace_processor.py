#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from skills._shared.trace import init_service, ServiceInfo
from skills._shared.jsonio import dump_json

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("trace_path"); p.add_argument("--port", type=int); p.add_argument("--output_dir", default="."); p.add_argument("--binary", default="trace_processor")
    p.add_argument("--url", help="use existing HTTP service instead of starting one")
    a = p.parse_args(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True)
    if a.url:
        info = ServiceInfo(0, int(a.url.rsplit(":", 1)[-1].split("/")[0]), a.url.rstrip("/"), a.url.rstrip("/") + "/query", str(Path(a.trace_path).resolve()), 0)
        dump_json(info.__dict__, out / "trace_service.json")
    else: info = init_service(a.trace_path, a.output_dir, a.port, a.binary)
    print(json.dumps(info.__dict__, ensure_ascii=False, indent=2)); return 0
if __name__ == "__main__": raise SystemExit(main())
