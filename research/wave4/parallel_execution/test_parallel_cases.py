"""Synthetic supervisor checks with isolated Python subprocesses."""

import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import parallel_cases

FAKE = """
import json, sys, time
from pathlib import Path
out = Path(sys.argv[sys.argv.index('--out') + 1])
if '--resume' in sys.argv:
    assert (out / 'manifest.json').is_file()
else:
    out.mkdir()
    time.sleep(.12)
    (out / 'manifest.json').write_text(json.dumps({'synthetic': True, 'execution_status': 'valid'}))
"""

DISK_FAULT = """
import subprocess, sys, time
from pathlib import Path
out = Path(sys.argv[sys.argv.index('--out') + 1])
out.mkdir()
subprocess.Popen([sys.executable, '-c',
    'import pathlib,sys,time; time.sleep(1.0); pathlib.Path(sys.argv[1]).touch()',
    str(out / 'grandchild-escaped')])
(out / 'raw.partial').write_bytes(b'x' * (1024 * 1024))
time.sleep(10)
"""


class ParallelCasesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.artifact = root / "artifact"
        self.artifact.mkdir()
        input_root = root / "input"
        input_root.mkdir()
        self.runner = root / "synthetic_runner.py"
        self.runner.write_text(FAKE, encoding="utf-8")
        self.args = SimpleNamespace(artifact_root=self.artifact, input_root=input_root, runner=self.runner,
                                    exe=self.runner, cross_exe=self.runner,
                                    exe_sha256="synthetic", cross_exe_sha256="synthetic",
                                    source_revision="synthetic", cross_source_revision="synthetic",
                                    compiler="synthetic", cross_compiler="synthetic", max_parallel=3,
                                    depth=4, per_case_gib=1.5, global_gib=10, minimum_free_memory_gib=0,
                                    resume=False)
        self.path = self.artifact / "parallel-cases" / "supervisor.json"

    def status(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_runs_eleven_disjoint_cases_with_bounded_concurrency(self):
        pilot = self.artifact / "experiment"
        pilot.mkdir()
        sentinel = pilot / "immutable.json"
        sentinel.write_bytes(b"preserved pilot")
        self.assertEqual(parallel_cases.run(self.args), 0)
        status = self.status()
        self.assertEqual(status["status"], "completed")
        self.assertEqual(status["peak_active_workers"], 3)
        self.assertEqual(len(status["cases"]), 11)
        self.assertNotIn(parallel_cases.PILOT, status["cases"])
        self.assertEqual(sentinel.read_bytes(), b"preserved pilot")
        for case in status["cases"].values():
            path = self.path.parent / case["manifest"]
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))["synthetic"])
            self.assertEqual(case["exit_code"], 0)
            self.assertGreater(case["elapsed_seconds"], 0)

    def test_disk_watchdog_preserves_partial_and_stops_descendant(self):
        self.runner.write_text(DISK_FAULT, encoding="utf-8")
        self.args.max_parallel = 1
        self.args.global_gib = (parallel_cases.HEADROOM + 256 * 1024) / parallel_cases.GIB
        self.assertEqual(parallel_cases.run(self.args), 1)
        status = self.status()
        self.assertEqual(status["status"], "interrupted")
        self.assertIn("global disk watchdog", status["stop_reason"])
        cases = list(status["cases"].values())
        self.assertEqual(cases[0]["status"], "interrupted")
        self.assertTrue(all(case["status"] == "pending" for case in cases[1:]))
        first = self.path.parent / cases[0]["manifest"]
        self.assertEqual((first.parent / "raw.partial").stat().st_size, 1024 * 1024)
        time.sleep(1.1)
        self.assertFalse((first.parent / "grandchild-escaped").exists())

    def test_existing_root_is_preserved(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"existing supervisor")
        with self.assertRaises(FileExistsError):
            parallel_cases.run(self.args)
        self.assertEqual(self.path.read_bytes(), b"existing supervisor")

    def test_resume_rejects_a_concurrent_supervisor_and_then_recovers(self):
        owner_ready = threading.Event()
        release_owner = threading.Event()
        spawn_case = parallel_cases.spawn_case

        def held_spawn(*args):
            owner_ready.set()
            if not release_owner.wait(10):
                raise TimeoutError("test did not release its supervisor")
            return spawn_case(*args)

        resume = SimpleNamespace(**{**vars(self.args), "resume": True})
        with patch.object(parallel_cases, "spawn_case", side_effect=held_spawn), ThreadPoolExecutor(1) as pool:
            owner = pool.submit(parallel_cases.run, self.args)
            try:
                self.assertTrue(owner_ready.wait(10))
                with self.assertRaisesRegex(ValueError, "already locked"):
                    parallel_cases.run(resume)
                self.assertFalse(self.path.exists())
                self.assertEqual(list(self.path.parent.glob("supervisor-logs-resume-*")), [])
            finally:
                release_owner.set()
            self.assertEqual(owner.result(timeout=15), 0)
        previous = self.path.read_bytes()
        self.assertEqual(parallel_cases.run(resume), 0)
        snapshots = list(self.path.parent.glob("supervisor-logs-resume-*/previous-supervisor.json"))
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(snapshots[0].read_bytes(), previous)

    def test_supervisor_releases_ownership_after_launch_error(self):
        with patch.object(parallel_cases, "spawn_case", side_effect=OSError("synthetic launch failure")):
            self.assertEqual(parallel_cases.run(self.args), 1)
        self.assertIn("synthetic launch failure", self.status()["stop_reason"])
        self.args.resume = True
        self.assertEqual(parallel_cases.run(self.args), 0)


if __name__ == "__main__":
    unittest.main()
