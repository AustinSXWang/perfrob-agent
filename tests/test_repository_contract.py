from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RepositoryContractTest(unittest.TestCase):
    def run_script(self, relative: str) -> None:
        completed = subprocess.run(
            [sys.executable, str(ROOT / relative)],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_agent_manifest(self) -> None:
        self.run_script("agents/perf-agent/scripts/validate_manifest.py")

    def test_skill_contracts(self) -> None:
        self.run_script("scripts/validate_skills.py")

    def test_public_safety(self) -> None:
        self.run_script("scripts/check_public_safety.py")

    def test_sensitive_outputs_are_gitignored(self) -> None:
        prohibited = [
            "runs/sample/device.pftrace",
            "run_sample/standardized_analysis.json",
            "logs/trace_processor.log",
            ".venv/bin/python",
            ".tools/trace_processor",
            "artifacts/report.html",
            "run_sample/flamegraph.json",
            "run_sample/flamegraph.html",
            "run_sample/flamegraph.folded",
            "run_sample/flamegraph-query.sql",
        ]
        for candidate in prohibited:
            completed = subprocess.run(
                ["git", "check-ignore", "--no-index", "--quiet", candidate],
                cwd=ROOT,
            )
            self.assertEqual(completed.returncode, 0, f"not ignored: {candidate}")

    def test_uv_bootstrap_is_windows_only(self) -> None:
        self.assertFalse((ROOT / "uv.lock").exists())
        for platform in ("macos", "linux"):
            setup = (ROOT / "platforms" / platform / "setup.sh").read_text(encoding="utf-8")
            self.assertNotIn("uv ", setup.lower())
            self.assertNotIn("uv sync", setup.lower())
        windows = (ROOT / "platforms" / "windows" / "scripts" / "setup_windows.ps1").read_text(encoding="utf-8")
        self.assertIn("uv", windows.lower())
        self.assertTrue((ROOT / "platforms" / "windows" / "uv.lock").exists())


if __name__ == "__main__":
    unittest.main()
