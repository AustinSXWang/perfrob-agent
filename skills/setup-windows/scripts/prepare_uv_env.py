#!/usr/bin/env python3
from __future__ import annotations
import argparse, os, shutil, site, subprocess, sys, sysconfig
from pathlib import Path

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--project_dir", default="."); p.add_argument("--sync", action="store_true"); p.add_argument("--offline", action="store_true", help="run sync without network"); p.add_argument("--install", action="store_true", help="install uv with pip when it is missing")
    args = p.parse_args(); root = Path(args.project_dir).resolve()
    local_candidates = [
        root / ".bootstrap" / "Scripts" / "uv.exe",
        root / ".bootstrap" / "bin" / "uv",
        root / ".venv" / "Scripts" / "uv.exe",
        root / ".venv" / "bin" / "uv",
    ]
    uv_candidates = [*(str(path) for path in local_candidates), shutil.which("uv"), str(Path(sysconfig.get_path("scripts")) / "uv"), str(Path(sysconfig.get_path("scripts")) / "uv.exe"), str(Path(site.getuserbase()) / "bin" / "uv")]
    uv_path = next((candidate for candidate in uv_candidates if candidate and Path(candidate).exists()), None)
    try: uv_version = subprocess.check_output([uv_path or "uv", "--version"], text=True, stderr=subprocess.STDOUT).strip()
    except (OSError, subprocess.CalledProcessError): uv_version = None
    if not uv_version and args.install:
        install = subprocess.run([sys.executable, "-m", "pip", "install", "uv"], cwd=root, text=True, capture_output=True)
        if install.returncode == 0:
            uv_path = shutil.which("uv") or str(Path(site.getuserbase()) / "bin" / "uv")
            try: uv_version = subprocess.check_output([uv_path, "--version"], text=True, stderr=subprocess.STDOUT).strip()
            except (OSError, subprocess.CalledProcessError): pass
    lock_candidates = [root / "uv.lock", root / "platforms" / "windows" / "uv.lock"]
    lock_path = next((path for path in lock_candidates if path.exists()), None)
    result = {"project_dir": str(root), "python": sys.version.split()[0], "uv": uv_version, "lock_file": bool(lock_path), "lock_path": str(lock_path) if lock_path else None, "status": "ready" if uv_version else "missing_uv"}
    if args.sync:
        if not uv_version: result.update(status="failed", reason="uv executable not found")
        else:
            sync_args = [uv_path or "uv", "sync"]
            if args.offline or os.environ.get("PERF_OFFLINE") == "1": sync_args.append("--offline")
            run = subprocess.run(sync_args, cwd=root, text=True, capture_output=True)
            result.update(status="ready" if run.returncode == 0 else "failed", sync_returncode=run.returncode, sync_stderr=run.stderr[-2000:])
    if not uv_version: result["remediation"] = "安装 uv 后重新运行，或传入 --install"
    print(result); return 0 if result["status"] in {"ready", "missing_uv"} else 1
if __name__ == "__main__": raise SystemExit(main())
