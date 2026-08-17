#!/usr/bin/env python3
"""Install a verified Perfetto Trace Processor binary for the current host."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import stat
import tempfile
import urllib.request
from pathlib import Path


RELEASE = "v57.2"
ARTIFACTS = {
    ("Darwin", "arm64"): ("mac-arm64", "98a41b80e9f60da0373d64aff6455681f8c26b7c391ae5736324a5b11e3dacc2"),
    ("Darwin", "x86_64"): ("mac-amd64", "c0f61397901da47cbe1bb9a0843624f7c2038ac92176ce15e3736ce9aa0afef0"),
    ("Linux", "x86_64"): ("linux-amd64", "55ba613fc6d4f71df81eee2dbfc293020063655c241b3e314bff75345b802684"),
    ("Linux", "aarch64"): ("linux-arm64", "1dcc1d9aaff2eb92e8bc58f1957e4e445600294bd61dbc09345c1018c5ff0868"),
    ("Windows", "AMD64"): ("windows-amd64", "100334b6091596fbc97f872556849a5747bf47a7f7190c485ba8cea8d2409c7b"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare a local Perfetto Trace Processor")
    parser.add_argument("--output", default=".tools/trace_processor")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    system, machine = platform.system(), platform.machine()
    if system == "Windows": machine = machine.upper()
    key = (system, machine)
    if key not in ARTIFACTS:
        print(json.dumps({"status": "unsupported", "platform": key}, ensure_ascii=False)); return 1
    arch, expected = ARTIFACTS[key]
    destination = Path(args.output).expanduser().resolve()
    if system == "Windows" and destination.suffix.lower() != ".exe":
        destination = destination.with_name(destination.name + ".exe")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not args.force:
        actual = sha256(destination)
        result = {"status": "ready" if expected is None or actual == expected else "checksum_mismatch", "path": str(destination), "sha256": actual, "release": RELEASE, "arch": arch, "cached": True}
        if result["status"] == "ready":
            (destination.parent / "trace_processor_info.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2)); return 0 if result["status"] == "ready" else 1
    if expected is None:
        # Keep unsupported hashes explicit rather than silently trusting a binary.
        print(json.dumps({"status": "unsupported", "reason": f"No verified checksum for {key}"}, ensure_ascii=False)); return 1
    filename = "trace_processor_shell.exe" if system == "Windows" else "trace_processor_shell"
    url = f"https://storage.googleapis.com/perfetto-luci-artifacts/{RELEASE}/{arch}/{filename}"
    with tempfile.NamedTemporaryFile(prefix="trace_processor.", dir=destination.parent, delete=False) as temp:
        temporary = Path(temp.name)
    try:
        with urllib.request.urlopen(url, timeout=180) as response, temporary.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk: break
                target.write(chunk)
        actual = sha256(temporary)
        if actual != expected: raise RuntimeError(f"checksum mismatch: expected {expected}, got {actual}")
        temporary.replace(destination)
        destination.chmod(destination.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    finally:
        temporary.unlink(missing_ok=True)
    result = {"status": "ready", "path": str(destination), "sha256": expected, "release": RELEASE, "arch": arch, "url": url}
    (destination.parent / "trace_processor_info.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2)); return 0


if __name__ == "__main__": raise SystemExit(main())
