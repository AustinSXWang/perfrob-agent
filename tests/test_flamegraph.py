from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "flamegraph" / "scripts" / "build_flamegraph.py"
FIXTURE = ROOT / "tests" / "fixtures" / "flamegraph.synthetic.json"


class FlamegraphTest(unittest.TestCase):
    def test_sampling_query_resolves_root_to_leaf_stack(self) -> None:
        spec = importlib.util.spec_from_file_location("build_flamegraph", SCRIPT)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        args = argparse.Namespace(
            pid=123,
            tid=None,
            process="com.example.app",
            start_time_ns=1000,
            end_time_ns=2000,
            cpu_mode="user",
            max_depth=128,
            max_stacks=5000,
        )
        database = sqlite3.connect(":memory:")
        database.executescript(
            """
            CREATE TABLE stack_profile_frame(id INTEGER, name TEXT, deobfuscated_name TEXT);
            CREATE TABLE stack_profile_callsite(id INTEGER, parent_id INTEGER, frame_id INTEGER);
            CREATE TABLE perf_sample(ts INTEGER, utid INTEGER, cpu_mode TEXT, callsite_id INTEGER, unwind_error TEXT);
            CREATE TABLE thread(utid INTEGER, tid INTEGER, name TEXT, upid INTEGER);
            CREATE TABLE process(upid INTEGER, pid INTEGER, name TEXT);
            INSERT INTO stack_profile_frame VALUES(1, 'root', NULL), (2, 'leaf', NULL);
            INSERT INTO stack_profile_callsite VALUES(10, NULL, 1), (11, 10, 2);
            INSERT INTO process VALUES(1, 123, 'com.example.app');
            INSERT INTO thread VALUES(1, 123, 'main', 1);
            INSERT INTO perf_sample VALUES(1500, 1, 'user', 11, NULL), (1600, 1, 'user', 11, 'x');
            """
        )
        rows = database.execute(module.build_query(args)).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][5], "root;leaf")
        self.assertEqual(rows[0][6], 2)
        self.assertEqual(rows[0][9], 1)

    def test_builds_filtered_evidence_and_html(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    str(FIXTURE),
                    "--pid",
                    "123",
                    "--start_time_ns",
                    "1000",
                    "--end_time_ns",
                    "2000",
                    "--output_dir",
                    directory,
                ],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads((Path(directory) / "flamegraph.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "ready")
            self.assertEqual(result["meta"]["sample_count"], 100)
            self.assertEqual(result["meta"]["stack_count"], 3)
            self.assertEqual(result["meta"]["unresolved_or_unwind_error_samples"], 1)
            self.assertEqual(result["top_frames"][0]["frame"], "ViewRootImpl.performTraversals")
            folded = (Path(directory) / "flamegraph.folded").read_text(encoding="utf-8")
            self.assertIn("com.example.app [pid 123]", folded)
            page = (Path(directory) / "flamegraph.html").read_text(encoding="utf-8")
            self.assertIn("&lt;unsafe&amp;frame&gt;", page)
            self.assertNotIn("<unsafe&frame>", page)

    def test_empty_fixture_preserves_insufficient_evidence_reason(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "empty.json"
            fixture.write_text('{"samples": []}', encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--input", str(fixture), "--output_dir", directory],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads((Path(directory) / "flamegraph.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "insufficient_evidence")
            self.assertIn("No perf_sample rows", result["reason"])
            self.assertIn("insufficient_evidence", completed.stderr)

    def test_unresolved_samples_are_counted_as_evidence_gap(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "unresolved.json"
            fixture.write_text('{"samples": [{"stack": null, "samples": 5}]}', encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--input", str(fixture), "--output_dir", directory],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            result = json.loads((Path(directory) / "flamegraph.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "insufficient_evidence")
            self.assertEqual(result["meta"]["unresolved_or_unwind_error_samples"], 5)
            self.assertIn("no positive-weight callsite", result["reason"])


if __name__ == "__main__":
    unittest.main()
