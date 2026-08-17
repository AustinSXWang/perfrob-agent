#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
MANIFEST = ROOT / "agents" / "perf-agent" / "skills.json"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def frontmatter(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        return {}
    values: dict[str, str] = {}
    for line in lines[1:]:
        if line == "---":
            break
        key, separator, value = line.partition(":")
        if separator:
            values[key.strip()] = value.strip()
    return values


def main() -> int:
    issues: list[str] = []
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    declared = {item["name"]: item for item in manifest.get("skills", [])}
    found: set[str] = set()
    for definition in sorted(SKILLS.glob("*/SKILL.md")):
        folder = definition.parent.name
        meta = frontmatter(definition)
        name = meta.get("name", "")
        found.add(name)
        if folder != name:
            issues.append(f"{definition}: folder {folder!r} != name {name!r}")
        if not NAME_RE.fullmatch(name):
            issues.append(f"{definition}: invalid kebab-case name {name!r}")
        if not meta.get("description"):
            issues.append(f"{definition}: missing description")
        ui = definition.parent / "agents" / "openai.yaml"
        if not ui.exists() or f"${name}" not in ui.read_text(encoding="utf-8"):
            issues.append(f"{ui}: default_prompt must mention ${name}")
        item = declared.get(name)
        if not item:
            issues.append(f"{definition}: not declared in manifest")
        elif Path(item["path"]).name != folder:
            issues.append(f"{MANIFEST}: path mismatch for {name}")
    missing = sorted(set(declared) - found)
    issues.extend(f"{MANIFEST}: declared skill has no definition: {name}" for name in missing)
    result = {"declared": len(declared), "found": len(found), "issues": issues, "status": "ready" if not issues else "invalid"}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
