"""Synthetic subprocess tests for the controlled W4 experiment runner."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import controlled_runner as runner

REF = "CTRLPLANT-REF-D1S1"
LOD = "CTRLPLANT-LOD-D1S1"
SHA = "CTRLPLANT-SHA-D1S1"
REV = "123456789abc" + "0" * 28
FIXTURE = Path(__file__).parent / "fixtures_b" / "fake_cropsim.py"


class RunnerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.inputs = self.folder / "inputs"
        self.inputs.mkdir()
        self.output = self.folder / "output"
        cases = []
        for case in (REF, LOD, SHA):
            scenario = {
                "format": "cropsim-w4-controlled-scenario-1", "case_id": case,
                "model_profile": {"id": "twiggy-red-controlled-comparison", "version": 1},
                "initial": {"subdivision_depth": 1}, "parameter_set": "twiggy35-inventory-v1",
                "demand_rule": "daily-increment", "source_rule": "patch-leaf-response",
                "provenance": {"/days": "test unicode – and a string containing: \" , {}"},
                "days": [{"day": day, "events": [{"kind": "thin_fruit", "organ_id": 34}]
                          if case == LOD and day == 28 else []} for day in range(1, 81)],
            }
            raw = json.dumps(scenario, ensure_ascii=False).encode()
            name = f"{case}.json"
            (self.inputs / name).write_bytes(raw)
            cases.append({"case_id": case, "depth": 1, "input_path": name, "input_raw_sha256": hashlib.sha256(raw).hexdigest(),
                          "demand_rule": "daily-increment", "source_rule": "patch-leaf-response"})
        (self.inputs / "manifest.json").write_text(json.dumps({
            "schema_version": "controlled-cases-1", "base_file_sha256": runner.BASE_SHA,
            "base_revision": "b8fa660", "synthetic": False, "cases": cases,
        }), encoding="utf-8")

    def run_recipe(self, case=SHA, **kwargs):
        options = {"cases": [case], "depths": [1], "executable": FIXTURE, "source_revision": REV,
                   "compiler": "msvc fake", "synthetic": True, **kwargs}
        return runner.run_experiment(self.inputs, self.output, **options)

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
        self.assertEqual(artifact["sha256"], repeat["sha256"])
        retained = runner._verified_artifact(self.output, artifact)
        self.assertEqual(len([v for key, _, v in runner.iter_bundle(retained) if key == "daily_hashes"]), 81)
        self.assertEqual(direct["artifacts"]["scenario"]["sha256"], direct["input_raw_sha256"])
        with patch.object(runner, "_invoke", side_effect=AssertionError("resumed valid evidence was executed again")):
            resumed = self.run_recipe(LOD, resume=True)
        self.assertEqual(manifest["runs"], resumed["runs"])
        self.assertEqual(resumed["history"], [])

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
        def interrupted(command, stdout, stderr, timeout, cwd):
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
        value = json.loads(bundle.read_text(encoding="utf-8"))
        self.assertEqual(value.pop("days"), [])
        broken.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(runner.EvidenceError, "missing bundle envelope fields"):
            runner._inspect_bundle(broken, value["scenario"], 0, checkpoint["build"], "checkpoint")


if __name__ == "__main__":
    unittest.main()
