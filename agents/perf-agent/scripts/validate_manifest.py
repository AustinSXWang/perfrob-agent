#!/usr/bin/env python3
from __future__ import annotations
import argparse, json
from pathlib import Path

def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Android Performance Analysis Agent skill registry")
    parser.add_argument("--agent_dir", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(); agent_dir = Path(args.agent_dir).resolve(); manifest = json.loads((agent_dir / "skills.json").read_text(encoding="utf-8")); root = (agent_dir / manifest.get("workspace_root", "../.." )).resolve()
    missing = []
    for item in manifest.get("skills", []):
        folder = root / item["path"] if not Path(item["path"]).is_absolute() else Path(item["path"])
        if not (folder / "SKILL.md").exists(): missing.append({"name": item.get("name"), "path": str(folder)})
    result = {"agent": manifest.get("agent"), "declared": len(manifest.get("skills", [])), "missing": missing, "status": "ready" if not missing else "invalid"}
    print(json.dumps(result, ensure_ascii=False, indent=2)); return 0 if not missing else 1
if __name__ == "__main__": raise SystemExit(main())
