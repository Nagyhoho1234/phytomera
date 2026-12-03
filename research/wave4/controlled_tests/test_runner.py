"""Synthetic subprocess tests for the controlled W4 experiment runner."""

import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import controlled_runner as runner

REF = "CTRLPLANT-REF-D1S1"
LOD = "CTRLPLANT-LOD-D1S1"
SHA = "CTRLPLANT-SHA-D1S1"
REV = "123456789abc" + "0" * 28
FIXTURE = Path(__file__).parent / "fixtures_b" / "fake_cropsim.py"


class RunnerTest(unittest.TestCase):
    def test_waiting_observer_cannot_enter_an_active_experiment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            acquired = threading.Event()
            errors = []

            def contender():
                try:
                    with runner._exclusive(root, wait_seconds=2):
                        acquired.set()
                except (OSError, runner.EvidenceError) as error:
                    errors.append(error)

            with runner._exclusive(root):
                thread = threading.Thread(target=contender)
                thread.start()
                self.assertFalse(acquired.wait(.2))
            thread.join(3)
            self.assertFalse(thread.is_alive())
            self.assertTrue(acquired.is_set())
            self.assertEqual(errors, [])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.inputs = self.folder / "inputs"
        self.inputs.mkdir()
        self.output = self.folder / "output"
        cases = []
        extra_cases = sorted(runner.CANONICAL_CASE_IDS - {REF, LOD, SHA})
        for case in (REF, LOD, SHA, *extra_cases):
            demand = "daily-increment" if case[-3] == "1" else "absolute-headroom"
            source = "patch-leaf-response" if case.endswith("S1") else "linear-beer-quantum-slope"
            scenario = {
                "format": "cropsim-w4-controlled-scenario-1", "case_id": case,
                "model_profile": {"id": "twiggy-red-controlled-comparison", "version": 1},
                "initial": {"subdivision_depth": 1}, "parameter_set": "twiggy35-inventory-v1",
                "demand_rule": demand, "source_rule": source,
                "provenance": {"/days": "test unicode – and a string containing: \" , {}"},
                "days": [{"day": day, "events": [{"kind": "thin_fruit", "organ_id": 34}]
                          if "-LOD-" in case and day == 28 else []} for day in range(1, 81)],
            }
            raw = json.dumps(scenario, ensure_ascii=False).encode()
            name = f"{case}.json"
            (self.inputs / name).write_bytes(raw)
            cases.append({"case_id": case, "depth": 1, "input_path": name, "input_raw_sha256": hashlib.sha256(raw).hexdigest(),
                          "demand_rule": demand, "source_rule": source})
        (self.inputs / "manifest.json").write_text(json.dumps({
            "schema_version": "controlled-cases-1", "base_file_sha256": runner.BASE_SHA,
            "base_revision": "b8fa660", "synthetic": False, "cases": cases,
        }), encoding="utf-8")

    def run_recipe(self, case=SHA, **kwargs):
        options = {"cases": [case], "depths": [1], "executable": FIXTURE, "source_revision": REV,
                   "compiler": "msvc fake", "synthetic": True, **kwargs}
        return runner.run_experiment(self.inputs, self.output, **options)

    def add_depth(self, depth):
        manifest_path = self.inputs / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for descriptor in [item for item in manifest["cases"] if item["depth"] == 1]:
            value = json.loads((self.inputs / descriptor["input_path"]).read_text(encoding="utf-8"))
            value["initial"]["subdivision_depth"] = depth
            raw = json.dumps(value).encode()
            name = f"{descriptor['case_id']}-{depth}.json"
            (self.inputs / name).write_bytes(raw)
            manifest["cases"].append({**descriptor, "depth": depth, "input_path": name,
                                      "input_raw_sha256": hashlib.sha256(raw).hexdigest()})
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def receipt(self, manifest, mode, *, boundary=None):
        for path, plan in zip(manifest["runs"], manifest["plan"], strict=True):
            if plan["mode"] == mode and plan["boundary"] == boundary:
                self.assertIsInstance(path, str)
                return json.loads((self.output / path).read_text(encoding="utf-8"))
        self.fail(f"missing receipt {mode}/{boundary}")

    def assert_invalid(self, receipt, error, message=""):
        self.assertEqual(receipt["validation"]["status"], "invalid")
        self.assertEqual(receipt["errors"][0]["code"], error)
        self.assertIn(message, receipt["errors"][0]["message"])

    def test_plan_lod_only_has_reference_dependencies_and_boundaries(self):
        manifest = self.run_recipe(LOD, dry_run=True, executable=None, source_revision=None, compiler=None)
        self.assertIsNone(manifest["build"])
        self.assertTrue(all(isinstance(run, dict) for run in manifest["runs"]))
        self.assertEqual(manifest["plan"][0]["case_id"], REF)
        self.assertEqual(manifest["plan"][0]["mode"], "preflight")
        direct = next(run for run in manifest["plan"] if run["mode"] == "direct")
        self.assertEqual(direct["depends_on"], [manifest["plan"][0]["run_id"]])
        self.assertEqual({run["target_day"] for run in manifest["plan"] if run["mode"] == "checkpoint"},
                         {0, 25, 27, 28, None})
        self.assertTrue(any(run["mode"] == "continuation" and run["target_day"] == 80
                            and run["from_day"] == 27 for run in manifest["plan"]))
        self.assertTrue(any(run["mode"] == "noop" and run["target_day"] == 80 for run in manifest["plan"]))
        self.assertEqual(len(manifest["case_artifacts"]), 2)

    def test_complete_recipe_preserves_raw_archives_and_resumes(self):
        manifest = self.run_recipe(LOD)
        self.assertEqual(manifest["execution_status"], "valid")
        direct = self.receipt(manifest, "direct")
        preflight = self.receipt(manifest, "preflight")
        self.assertTrue(direct["synthetic"])
        self.assertEqual(preflight["preflight"]["lineage"], [18, 16, 2])
        self.assertEqual(direct["lod_export"]["reserve_ch2o_mg"], 2.0)
        self.assertEqual(direct["lod_export"]["fruit_dm_mg"], 7.0)
        self.assertEqual(direct["committed_day"], 80)
        self.assertEqual(direct["first_ripe_day"], 65)
        self.assertEqual(self.receipt(manifest, "continuation", boundary="ripening")["target_day"], 66)
        self.assertEqual(self.receipt(manifest, "plant-v1")["validation"]["status"], "valid")
        artifact = direct["artifacts"]["bundle"]
        repeat = self.receipt(manifest, "repeat")["artifacts"]["bundle"]
        horizon_noop = self.receipt(manifest, "noop", boundary="horizon")
        split = self.receipt(manifest, "continuation", boundary="before-removal")["artifacts"]["bundle"]
        self.assertEqual(artifact, repeat)
        self.assertEqual(artifact, horizon_noop["artifacts"]["bundle"])
        self.assertEqual(artifact, horizon_noop["artifacts"]["checkpoint"])
        self.assertEqual(artifact, split)
        retained = runner._verified_artifact(self.output, artifact)
        self.assertEqual(artifact["compression"], "gzip")
        self.assertLess(artifact["size_bytes"], artifact["raw_size_bytes"])
        extracted = self.folder / "retrieved.csrun"
        runner.restore_bundle_archive(retained, artifact, extracted)
        self.assertEqual(extracted.stat().st_size, artifact["raw_size_bytes"])
        self.assertEqual(hashlib.sha256(extracted.read_bytes()).hexdigest(), artifact["raw_sha256"])
        self.assertEqual(list(runner.iter_bundle(retained)), list(runner.iter_bundle(extracted)))
        with self.assertRaises(FileExistsError):
            runner.restore_bundle_archive(retained, artifact, extracted)
        self.assertFalse(any(self.output.rglob("result.csrun")))
        self.assertFalse(any(self.output.rglob("checkpoint.input.csrun")))
        self.assertEqual(len([v for key, _, v in runner.iter_bundle(retained) if key == "daily_hashes"]), 81)
        self.assertEqual(direct["artifacts"]["scenario"]["sha256"], direct["input_raw_sha256"])
        completed_manifest_bytes = (self.output / "manifest.json").read_bytes()
        with patch.object(runner, "_invoke", side_effect=AssertionError("resumed valid evidence was executed again")):
            resumed = self.run_recipe(LOD, resume=True)
        self.assertEqual((self.output / "manifest.json").read_bytes(), completed_manifest_bytes)
        self.assertEqual(manifest["runs"], resumed["runs"])
        self.assertEqual(resumed["history"], [])

    def test_pilot_pause_reuses_complete_cross_recipe_in_full_plan(self):
        self.add_depth(4)
        secondary = self.folder / "fake_cross.py"
        secondary.write_bytes(FIXTURE.read_bytes() + b"\n# distinct synthetic executable identity\n")
        flags = {"cases": None, "depths": [4], "pilot_first": True, "cross_executable": secondary,
                 "cross_source_revision": REV, "cross_compiler": "clang fake"}
        paused = self.run_recipe(**flags, stop_after_pilot=True)
        pilot = paused["pilot"]
        count = len(pilot["run_ids"])
        self.assertEqual(len(paused["selected_cases"]), 12)
        self.assertEqual(pilot["depth"], 4)
        self.assertEqual({run["depth"] for run in paused["plan"]}, {4})
        self.assertEqual(paused["plan"][0]["mode"], "preflight")
        self.assertEqual(paused["plan"][count - 1]["mode"], "cross-compiler")
        self.assertEqual(paused["plan"][count]["mode"], "preflight")
        self.assertEqual({run["case_id"] for run in paused["plan"][:count]}, {REF})
        self.assertEqual(paused["pilot_status"], "valid")
        self.assertEqual(paused["execution_status"], "inconclusive")
        self.assertEqual(paused["stop_reason"], "pilot-complete")
        self.assertTrue(all(isinstance(run, str) for run in paused["runs"][:count]))
        self.assertEqual(paused["runs"][count:], paused["plan"][count:])
        telemetry = paused["telemetry"]
        receipt = self.receipt(paused, "noop", boundary="horizon")
        observed = receipt["telemetry"]
        raw_size = receipt["artifacts"]["bundle"]["raw_size_bytes"]
        self.assertGreaterEqual(observed["sampled_peak_scratch_bytes"], 2 * raw_size)
        self.assertGreaterEqual(observed["sampled_peak_total_bytes"], observed["sampled_peak_scratch_bytes"])
        self.assertGreater(observed["elapsed_seconds"], receipt["process"]["elapsed_seconds"])
        self.assertGreaterEqual(telemetry["sampled_peak_scratch_bytes"], observed["sampled_peak_scratch_bytes"])
        self.assertGreaterEqual(telemetry["sample_count"], observed["sample_count"])
        self.assertEqual(telemetry["retained_archive_bytes"], runner._tree_bytes(self.output / "archives"))
        controls = sum((self.output / name).stat().st_size for name in ("manifest.json", ".runner.lock"))
        self.assertEqual(telemetry["retained_evidence_bytes"], runner._tree_bytes(self.output) - controls)
        with patch.object(runner, "_execute_one", side_effect=KeyboardInterrupt) as execute:
            with self.assertRaises(KeyboardInterrupt):
                self.run_recipe(**flags, resume=True)
        execute.assert_called_once()
        self.assertEqual(execute.call_args.args[1], paused["plan"][count])
        retained = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(retained["runs"][:count], paused["runs"][:count])
        self.assertEqual(retained["receipt_sha256"], paused["receipt_sha256"])
        with patch.object(runner, "_invoke", side_effect=AssertionError("resumed pilot was rerun")):
            stopped = self.run_recipe(**flags, resume=True, stop_after_pilot=True)
        self.assertEqual(stopped["stop_reason"], "pilot-complete")
        self.assertGreater(stopped["telemetry"]["elapsed_seconds"], telemetry["elapsed_seconds"])
        self.assertAlmostEqual(stopped["telemetry"]["elapsed_seconds"],
                               telemetry["elapsed_seconds"] + stopped["telemetry"]["last_invocation_elapsed_seconds"])
        self.assertGreater(stopped["telemetry"]["last_invocation_elapsed_seconds"], 0)
        self.assertEqual(stopped["telemetry"]["sampled_peak_scratch_bytes"], telemetry["sampled_peak_scratch_bytes"])

    def test_pilot_invalid_preflight_blocks_remaining_cells(self):
        with patch.dict(os.environ, {"W4_FAKE_FAULT": "preflight", "W4_FAKE_TARGET": "--preflight"}):
            manifest = self.run_recipe(cases=None, pilot_first=True)
        count = len(manifest["pilot"]["run_ids"])
        self.assertEqual(manifest["pilot_status"], "invalid")
        self.assertEqual(manifest["stop_reason"], "pilot-incomplete")
        self.assertEqual(manifest["execution_status"], "invalid")
        self.assertEqual(manifest["runs"][count:], manifest["plan"][count:])

    def test_pilot_requires_all_canonical_cases_at_one_depth(self):
        with self.assertRaisesRegex(runner.EvidenceError, "all twelve"):
            self.run_recipe(REF, pilot_first=True)
        with self.assertRaisesRegex(runner.EvidenceError, "requires --pilot-first execution"):
            self.run_recipe(REF, stop_after_pilot=True)
        self.add_depth(4)
        with self.assertRaisesRegex(runner.EvidenceError, "single depth"):
            self.run_recipe(cases=None, depths=[1, 4], pilot_first=True)

    def test_nonzero_timeout_and_missing_or_bad_bundle(self):
        faults = {
            "nonzero": ("nonzero-exit", "17"), "timeout": ("timeout", "time limit"),
            "missing": ("bundle-validation", "missing"), "truncated": ("bundle-validation", "unterminated"),
            "horizon": ("bundle-validation", "prefix"), "case": ("bundle-validation", "case_id"),
            "build": ("bundle-validation", "compiler"), "revision": ("bundle-validation", "source revision"),
            "digest": ("bundle-validation", "digest"),
        }
        for fault, (code, message) in faults.items():
            with self.subTest(fault=fault), patch.dict(os.environ, {"W4_FAKE_FAULT": fault, "W4_FAKE_TARGET": "--direct"}):
                self.output = self.folder / f"out-{fault}"
                manifest = self.run_recipe(timeout=0.1 if fault == "timeout" else 10)
                direct = self.receipt(manifest, "direct")
                if fault == "timeout":
                    self.assertEqual(direct["validation"]["status"], "inconclusive")
                    self.assertEqual(direct["errors"][0]["code"], code)
                    self.assertEqual(manifest["execution_status"], "inconclusive")
                else:
                    self.assert_invalid(direct, code, message)
                    self.assertEqual(manifest["execution_status"], "invalid")
                self.assertIn("stdout", direct["artifacts"])
                self.assertIn("stderr", direct["artifacts"])
                if fault == "horizon":
                    self.assertEqual(direct["committed_day"], 79)

    def test_interruption_preserves_attempt_before_retry(self):
        def interrupted(command, stdout, stderr, timeout, cwd, budget):
            stdout.write_bytes(b"synthetic partial stdout")
            stderr.write_bytes(b"synthetic interrupt")
            return -1, 0.1, ("interrupted", "synthetic keyboard interruption")

        with patch.object(runner, "_invoke", side_effect=interrupted):
            manifest = self.run_recipe()
        direct = self.receipt(manifest, "direct")
        self.assertEqual(direct["status"], "interrupted")
        self.assertEqual(len([p for p in manifest["runs"] if isinstance(p, str)]), 1)
        resumed = self.run_recipe(resume=True)
        self.assertEqual(resumed["execution_status"], "valid")
        self.assertEqual(resumed["history"], manifest["runs"][:1])
        self.assertTrue((self.output / resumed["history"][0]).is_file())

    def test_preflight_invalidates_matched_lod_without_launch(self):
        with patch.dict(os.environ, {"W4_FAKE_FAULT": "preflight", "W4_FAKE_TARGET": "--preflight"}):
            manifest = self.run_recipe(LOD)
        preflight = self.receipt(manifest, "preflight")
        self.assert_invalid(preflight, "bundle-validation", "opening mass")
        direct = self.receipt(manifest, "direct")
        self.assert_invalid(direct, "dependency-failed")
        self.assertIsNone(direct["process"])

    def test_mismatched_opening_and_delivery_fail_lod(self):
        for fault, message in (("prefix", "prefix mismatch"), ("missing-export", "exactly once"),
                               ("double-export", "unexpected opening management")):
            with self.subTest(fault=fault), patch.dict(os.environ, {"W4_FAKE_FAULT": fault, "W4_FAKE_TARGET": "--direct"}):
                self.output = self.folder / fault
                direct = self.receipt(self.run_recipe(LOD), "direct")
                self.assert_invalid(direct, "bundle-validation", message)

    def test_replay_mismatch(self):
        with patch.dict(os.environ, {"W4_FAKE_FAULT": "replay", "W4_FAKE_TARGET": "--repeat"}):
            manifest = self.run_recipe()
        self.assertEqual(self.receipt(manifest, "direct")["validation"]["status"], "valid")
        self.assert_invalid(self.receipt(manifest, "repeat"), "bundle-validation", "prefix mismatch")

    def test_cross_build_is_optional_and_compares_actual_outputs(self):
        secondary = self.folder / "fake_cross.py"
        secondary.write_bytes(FIXTURE.read_bytes() + b"\n# distinct synthetic executable identity\n")
        manifest = self.run_recipe(cross_executable=secondary, cross_source_revision=REV, cross_compiler="clang fake")
        receipt = self.receipt(manifest, "cross-compiler")
        self.assertTrue(receipt["optional"])
        self.assertEqual(receipt["validation"]["status"], "valid")
        self.assertEqual(receipt["build"]["native_metadata"]["toolchain"], "clang")

    def test_ref_forward_matches_preflight_and_plant_v1(self):
        manifest = self.run_recipe(REF)
        direct = self.receipt(manifest, "direct")
        self.assertIn("ref-preflight-prefix-reproduction",
                      {check["name"] for check in direct["validation"]["checks"]})
        self.assertEqual(self.receipt(manifest, "plant-v1")["validation"]["status"], "valid")

    def test_existing_destination_input_and_executable_protection(self):
        self.output.mkdir()
        sentinel = self.output / "keep.txt"
        sentinel.write_text("existing", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.run_recipe(dry_run=True)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "existing")
        self.output = self.inputs / "nested"
        with self.assertRaisesRegex(runner.EvidenceError, "disjoint"):
            self.run_recipe(dry_run=True)
        self.output = self.folder / "unused"
        with self.assertRaisesRegex(runner.EvidenceError, "host-supplied"):
            self.run_recipe(executable_sha256="0" * 64)
        self.assertFalse(self.output.exists())

    def test_alias_escape_and_hardlink_rejected(self):
        external = self.folder / "external"
        external.mkdir()
        alias = self.folder / "alias"
        if os.name == "nt":
            result = subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(alias), str(external)],
                                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            alias.symlink_to(external, target_is_directory=True)
        self.output = alias
        with self.assertRaisesRegex(runner.EvidenceError, "alias"):
            self.run_recipe(resume=True)
        with self.assertRaisesRegex(runner.EvidenceError, "unsafe"):
            runner.safe_path(self.folder, "../escape")
        with self.assertRaisesRegex(runner.EvidenceError, "unsafe"):
            runner.safe_path(self.folder, "file.txt:ads")
        target = self.folder / "target.txt"
        target.write_bytes(b"original")
        link = external / "link.txt"
        os.link(target, link)
        with self.assertRaisesRegex(runner.EvidenceError, "aliased"):
            runner._artifact(self.folder, link)
        self.assertEqual(target.read_bytes(), b"original")

    def test_resume_rejects_artifact_receipt_and_build_tampering(self):
        manifest = self.run_recipe()
        direct = self.receipt(manifest, "direct")
        path = self.output / direct["artifacts"]["bundle"]["path"]
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(runner.EvidenceError, "digest or size mismatch"):
            self.run_recipe(resume=True)
        path.write_bytes(original)
        with self.assertRaisesRegex(runner.EvidenceError, "build identity differs"):
            self.run_recipe(resume=True, source_revision="f" * 40)
        receipt_path = self.output / manifest["runs"][0]
        with receipt_path.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(runner.EvidenceError, "receipt digest mismatch"):
            self.run_recipe(resume=True)

    def test_archive_rejects_unchanged_name_with_different_decompressed_bytes(self):
        raw = b"original verified contents"
        raw_hash = hashlib.sha256(raw).hexdigest()
        path = self.folder / f"{raw_hash}.csrun.gz"
        raw_changed = raw[:-1] + b"!"
        stored = gzip.compress(raw_changed, mtime=0)
        path.write_bytes(stored)
        artifact = {"path": path.name, "compression": "gzip", "sha256": hashlib.sha256(stored).hexdigest(),
                    "size_bytes": len(stored), "raw_sha256": raw_hash, "raw_size_bytes": len(raw)}
        with self.assertRaisesRegex(runner.EvidenceError, "raw digest or size mismatch"):
            runner.verify_bundle_archive(path, artifact)
        destination = self.folder / "rejected-restore.csrun"
        with self.assertRaisesRegex(runner.EvidenceError, "raw digest or size mismatch"):
            runner.restore_bundle_archive(path, artifact, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(path.read_bytes(), stored)

    def test_archive_write_limit_preserves_raw(self):
        raw = self.folder / "result.csrun"
        original = b"new raw staging file"
        raw.write_bytes(original)
        budget = Mock()
        budget.available.return_value = 5
        with self.assertRaises(runner.DiskBudgetError):
            runner._archive_bundle(self.folder, raw, runner._artifact(self.folder, raw), budget)
        self.assertEqual(raw.read_bytes(), original)
        self.assertFalse(list((self.folder / "archives").iterdir()))
        self.assertFalse(list(self.folder.glob(".archive-*.tmp")))

    def test_disk_watchdog_preserves_partial_evidence_then_resumes(self):
        limit = 4 * 1024 * 1024
        with patch.dict(os.environ, {"W4_FAKE_FAULT": "disk", "W4_FAKE_TARGET": "--direct"}):
            manifest = self.run_recipe(max_disk_gb=limit / runner.GIB)
        self.assertEqual(manifest["execution_status"], "inconclusive")
        receipt = self.receipt(manifest, "direct")
        self.assertEqual(receipt["errors"][0]["code"], "disk-budget")
        self.assertLess(runner._tree_bytes(self.output), limit)
        artifact = receipt["artifacts"]["bundle"]
        self.assertGreater(artifact["size_bytes"], 0)
        original = runner._verified_artifact(self.output, artifact)
        self.assertNotIn("compression", artifact)
        resumed = self.run_recipe(resume=True, max_disk_gb=16 * 1024 * 1024 / runner.GIB)
        self.assertEqual(resumed["execution_status"], "valid")
        self.assertEqual(original, runner._verified_artifact(self.output, artifact))
        self.assertEqual(resumed["history"], manifest["runs"][:1])

    def test_disk_monitor_error_stops_spawned_child(self):
        spawned = []
        original_popen = subprocess.Popen
        original_available = runner._DiskBudget.available

        def capture_child(*args, **kwargs):
            child = original_popen(*args, **kwargs)
            spawned.append(child)
            return child

        def available(budget):
            if spawned:
                raise OSError("synthetic filesystem measurement error")
            return original_available(budget)

        with (patch.object(runner.subprocess, "Popen", side_effect=capture_child),
              patch.object(runner._DiskBudget, "available", available),
              patch.dict(os.environ, {"W4_FAKE_FAULT": "timeout", "W4_FAKE_TARGET": "--direct"})):
            manifest = self.run_recipe()
        self.assertEqual(manifest["execution_status"], "inconclusive")
        self.assertEqual(self.receipt(manifest, "direct")["errors"][0]["code"], "disk-monitor")
        self.assertEqual(len(spawned), 1)
        self.assertIsNotNone(spawned[0].poll())

    def test_plan_separates_depth_default_and_working_disk_budget(self):
        path = self.inputs / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        depth1 = manifest["cases"][0]
        original = self.inputs / depth1["input_path"]
        value = json.loads(original.read_text(encoding="utf-8"))
        value["initial"]["subdivision_depth"] = 4
        raw = json.dumps(value).encode()
        (self.inputs / "depth4.json").write_bytes(raw)
        manifest["cases"].append({**depth1, "depth": 4, "input_path": "depth4.json",
                                  "input_raw_sha256": hashlib.sha256(raw).hexdigest()})
        path.write_text(json.dumps(manifest), encoding="utf-8")
        default = runner.plan_experiment(self.inputs)
        self.assertEqual({run["depth"] for run in default["plan"]}, {1})
        fine = runner.plan_experiment(self.inputs, cases=[REF], depths=[4])
        self.assertEqual({run["depth"] for run in fine["plan"]}, {4})
        storage = fine["storage_plan"]
        self.assertLess(storage["retained_archive_estimate_bytes"], storage["distinct_uncompressed_estimate_bytes"])
        self.assertLess(storage["distinct_uncompressed_estimate_bytes"], storage["uncompressed_without_dedup_estimate_bytes"])
        self.assertEqual(storage["working_peak_estimate_bytes"],
                         storage["retained_archive_estimate_bytes"] + storage["temporary_scratch_estimate_bytes"])

    def test_insufficient_preflight_budget_prevents_every_launch(self):
        self.add_depth(4)
        self.add_depth(5)
        with patch.object(runner, "_invoke", side_effect=AssertionError("budget-blocked plan tried to launch")):
            result = self.run_recipe(LOD, depths=[1, 4, 5], synthetic=False, executable=sys.executable, max_disk_gb=1)
        self.assertEqual(result["execution_status"], "inconclusive")
        self.assertIn("available budget", result["storage"]["blocked_reason"])
        self.assertTrue(all(isinstance(run, dict) for run in result["runs"]))
        self.assertFalse((self.output / "runs").exists())
    def test_manifest_input_tampering_blocks_even_planning(self):
        path = self.inputs / f"{SHA}.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(runner.EvidenceError, "raw input hash mismatch"):
            self.run_recipe(dry_run=True)

    def test_snapshot_array_and_empty_array_field_are_distinct(self):
        manifest = self.run_recipe()
        checkpoint = self.receipt(manifest, "checkpoint", boundary="day-0")
        bundle = self.output / checkpoint["artifacts"]["bundle"]["path"]
        broken = self.folder / "bad.csrun"
        with gzip.open(bundle, "rt", encoding="utf-8") as stream:
            value = json.load(stream)
        self.assertEqual(value.pop("days"), [])
        broken.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(runner.EvidenceError, "missing bundle envelope fields"):
            runner._inspect_bundle(broken, value["scenario"], 0, checkpoint["build"], "checkpoint")


if __name__ == "__main__":
    unittest.main()
