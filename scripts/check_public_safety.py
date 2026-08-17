#!/usr/bin/env python3
from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BLOCKED_SUFFIXES = {
    ".pftrace", ".ftrace", ".perfetto", ".perfetto-trace", ".trace",
    ".hprof", ".heap", ".dmp", ".pcap", ".log",
}
BLOCKED_NAMES = {
    "trace_service.json", "trace_processor_info.json", "windows_environment.json",
    "standardized_analysis.json", "recording-widget-drag-result.json",
    "comparison_summary.json", "comparison_summary.md", "report.json",
    "report.md", "report.html", "flamegraph.folded", "flamegraph.json",
    "flamegraph.html", "flamegraph-query.sql",
}
BLOCKED_TOP_LEVEL = {"runs", "logs", "artifacts", "outputs", ".tools", ".venv", ".bootstrap"}
IGNORED_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache"}
MAX_PUBLIC_FILE = 5 * 1024 * 1024
TEXT_EXEMPT_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".whl", ".exe"}
CONTENT_PATTERNS = {
    "retired project name": re.compile("perf" + "rob", re.IGNORECASE),
    "local macOS/Linux home path": re.compile(r"(?:/Users/|/home/)(?!example(?:/|$)|runner(?:/|$)|<)[A-Za-z0-9._-]+/"),
    "local Windows home path": re.compile(r"[A-Za-z]:\\Users\\(?!example(?:\\|$)|runneradmin(?:\\|$)|<)[^\\\s]+\\"),
    "authenticated URL": re.compile(r"https?://[^\s/:@]+:[^\s/@]+@"),
    "GitHub token": re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "OpenAI-style secret": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "workspace username": re.compile(r"\b" + "sx" + "wang" + r"\b", re.IGNORECASE),
}


def candidates() -> list[Path]:
    result: list[Path] = []
    for path in ROOT.rglob("*"):
        relative = path.relative_to(ROOT)
        if any(part in IGNORED_PARTS for part in relative.parts):
            continue
        if path.is_file():
            result.append(path)
    return result


def main() -> int:
    issues: list[str] = []
    for path in candidates():
        relative = path.relative_to(ROOT)
        top = relative.parts[0]
        suffix = "".join(path.suffixes[-2:]) if "".join(path.suffixes[-2:]) == ".perfetto-trace" else path.suffix.lower()
        if top in BLOCKED_TOP_LEVEL or top.startswith("run_"):
            issues.append(f"blocked output directory: {relative}")
        if suffix in BLOCKED_SUFFIXES:
            issues.append(f"blocked capture/log type: {relative}")
        if path.name in BLOCKED_NAMES:
            issues.append(f"blocked generated artifact: {relative}")
        if path.stat().st_size > MAX_PUBLIC_FILE:
            issues.append(f"file exceeds 5 MiB review limit: {relative}")
        if path.suffix.lower() in TEXT_EXEMPT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            issues.append(f"unexpected binary file: {relative}")
            continue
        for label, pattern in CONTENT_PATTERNS.items():
            if pattern.search(text):
                issues.append(f"{label}: {relative}")
    if issues:
        print("Public-safety check failed:")
        for issue in sorted(set(issues)):
            print(f"- {issue}")
        return 1
    print(f"Public-safety check passed: {len(candidates())} files inspected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
