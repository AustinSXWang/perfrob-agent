#!/usr/bin/env python3
from __future__ import annotations
import argparse, bz2, gzip, lzma, shutil, tarfile, zipfile
from pathlib import Path
import json, hashlib, tempfile

PATTERNS = ("applogcat-log", "_adb_logcat_")

def unpack(source: Path, work: Path) -> list[Path]:
    if source.is_dir(): return [source]
    suffix = source.suffix.lower(); target = work / source.stem; target.mkdir(parents=True, exist_ok=True)
    try:
        if suffix == ".zip":
            with zipfile.ZipFile(source) as z:
                safe = [m for m in z.infolist() if (target / m.filename).resolve().is_relative_to(target.resolve())]
                for member in safe: z.extract(member, target)
        elif suffix in {".tar", ".tgz", ".tbz", ".tbz2", ".txz"} or source.name.endswith((".tar.gz", ".tar.bz2", ".tar.xz")):
            with tarfile.open(source) as t:
                members = [m for m in t.getmembers() if (target / m.name).resolve().is_relative_to(target.resolve())]
                t.extractall(target, members=members)
        elif suffix in {".gz", ".bz2", ".xz"}:
            op = gzip.open if suffix == ".gz" else bz2.open if suffix == ".bz2" else lzma.open
            with op(source, "rb") as src, (target / source.stem).open("wb") as dst: shutil.copyfileobj(src, dst, 1024 * 1024)
        else: return []
    except (OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        return []
    return [target]

def main() -> int:
    p = argparse.ArgumentParser(); p.add_argument("--log_path", required=True); p.add_argument("--output_dir", default="."); p.add_argument("--log_strategy", default="bigdata"); a = p.parse_args()
    source = Path(a.log_path).expanduser(); out = Path(a.output_dir); out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="perf_logs_", dir=out) as td:
        roots = unpack(source, Path(td)) if source.is_file() else [source]
        found, skipped, seen = [], [], set()
        for root in roots:
            for file in root.rglob("*"):
                if not file.is_file() or not (file.name.startswith(PATTERNS[0]) or PATTERNS[1] in file.name): continue
                digest = hashlib.sha256()
                try:
                    with file.open("rb") as fh:
                        for chunk in iter(lambda: fh.read(1024 * 1024), b""): digest.update(chunk)
                    key = digest.hexdigest()
                    if key not in seen: found.append((file, key)); seen.add(key)
                except OSError as exc: skipped.append({"file": str(file), "reason": str(exc)})
        found.sort(key=lambda item: item[0].name)
        merged = out / "android-logcat.log"
        with merged.open("w", encoding="utf-8", errors="replace") as dst:
            for file, _ in found:
                try:
                    with file.open("r", encoding="utf-8", errors="replace") as src: shutil.copyfileobj(src, dst, 1024 * 1024)
                    dst.write("\n")
                except OSError as exc: skipped.append({"file": str(file), "reason": str(exc)})
    summary = {"status": "ready" if found else "insufficient_evidence", "strategy": a.log_strategy, "merged_file": str(merged), "discovered": len(found), "skipped": skipped}
    (out / "preprocess-android-logs-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"); print(json.dumps(summary, ensure_ascii=False)); return 0
if __name__ == "__main__": raise SystemExit(main())
