"""Exercise the W4 profile through the actual run CLI and its on-disk bundle."""

import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXE = Path(sys.argv.pop(1)).resolve()
FIXTURES = Path(sys.argv.pop(1)).resolve()
SCENARIO = json.loads((FIXTURES / "coupled-two-day.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((FIXTURES / "coupled-two-day-expected.json").read_text(encoding="utf-8"))


class ProfileCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="cropsim_w4_")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "\u00e1rv\u00edz_\u6d4b\u8bd5"
        self.path.mkdir()
        self.source = self.save_json("scenario_\u0171.json", SCENARIO)

    def save_json(self, name, data):
        path = self.path / name
        path.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
        return path

    def cli(self, source, *args):
        return subprocess.run(
            [str(EXE), "run", str(source), *map(str, args)], cwd=self.path,
            capture_output=True, encoding="utf-8", timeout=60, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def successful(self, source, *args):
        result = self.cli(source, *args)
        self.assertEqual(result.returncode, 0, (args, result.stderr, result.stdout))
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def failed(self, source, *args, status=2):
        result = self.cli(source, *args)
        self.assertEqual(result.returncode, status, (args, result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        return result.stderr.lower()

    def bundle(self, source, name, *args, hashes=True):
        path = self.path / name
        if hashes:
            args = (*args, "--hash-every-day")
        snapshot = self.successful(source, *args, "--out", path)
        bundle = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(snapshot, bundle["snapshots"][bundle["committed_day"]])
        self.assertEqual(snapshot, bundle["closing_state"])
        return path, bundle

    def test_run_replays_all_splits_and_carries_only_real_reserve(self):
        full_path, full = self.bundle(self.source, "full_\u7ed3\u679c.csrun")
        self.assertEqual(full["format"], "cropsim-w4-run-1")
        self.assertEqual(full["committed_day"], 2)
        self.assertEqual(full["scenario"]["model_profile"], SCENARIO["model_profile"])
        self.assertEqual(full["scenario"]["provenance"], SCENARIO["provenance"])
        self.assertEqual(len(full["daily_hashes"]), 3)
        self.assertEqual(len({json.dumps(value) for value in full["daily_hashes"]}), 3)
        for day, expected in zip(full["days"], EXPECTED["days"], strict=True):
            for field, value in expected.items():
                if value == 0:
                    self.assertEqual(day[field], 0, field)
                else:
                    self.assertTrue(math.isclose(day[field], value, rel_tol=1e-10, abs_tol=1e-10), field)
        self.assertEqual(full["days"][0]["reserve_exhaustion_roundoff_ch2o_mg"], 2**-52)
        self.assertEqual(full["days"][1]["reserve_exhaustion_roundoff_ch2o_mg"], 0)
        closing = EXPECTED["closing"]
        organ = full["closing_state"]["internodes"][0]
        self.assertTrue(math.isclose(organ["age_degree_days"], closing["age_degree_days"], rel_tol=1e-10))
        self.assertEqual(organ["structural_dm_mg"], closing["structural_dm_mg"])
        self.assertFalse(full["closing_state"]["source_leaves"][0]["active"])
        self.assertEqual(self.successful(self.source), full["closing_state"])
        for split in range(3):
            with self.subTest(split=split):
                prefix, data = self.bundle(self.source, f"prefix-{split}.csrun", "--days", split)
                self.assertEqual(data["committed_day"], split)
                self.assertEqual(data["daily_hashes"], full["daily_hashes"][: split + 1])
                resumed, replay = self.bundle(prefix, f"resume-{split}.csrun", "--days", 2)
                self.assertEqual(replay, full)
                self.assertEqual(resumed.read_bytes(), full_path.read_bytes())
        unsealed, data = self.bundle(self.source, "no-hash.csrun", "--days", 1, hashes=False)
        self.assertNotIn("daily_hashes", data)
        _, resumed = self.bundle(unsealed, "added-hashes.csrun")
        self.assertEqual(resumed, full)

    def test_state_identity_and_hashes_survive_equivalent_record_order(self):
        payload = json.loads((FIXTURES / "heterogeneous-patches.json").read_text(encoding="utf-8"))
        first = self.save_json("unsorted.json", payload)
        payload["initial"]["source_leaves"].reverse()
        payload["initial"]["internodes"].reverse()
        for leaf in payload["initial"]["source_leaves"]:
            leaf["patches"].reverse()
        for interval in payload["days"][0]["intervals"]:
            interval["patches"].reverse()
        second = self.save_json("another-order.json", payload)
        _, a = self.bundle(first, "first.csrun")
        _, b = self.bundle(second, "second.csrun")
        for key in ("snapshots", "days", "closing_state", "daily_hashes"):
            self.assertEqual(a[key], b[key])
        self.assertEqual([o["id"] for o in a["closing_state"]["internodes"]], [5, 91])

    def test_resume_rejects_bad_target_and_inconsistent_bundle_records(self):
        prefix, run = self.bundle(self.source, "prefix.csrun", "--days", 1)
        for args in [(self.source, "--days", 3), (self.source, "--days", -1), (prefix, "--days", 0)]:
            with self.subTest(args=args):
                self.failed(*args)
        edits = [
            ("snapshots", 0, "reserve_ch2o_mg"), ("snapshots", 1, "cumulative_gross_ch2o_mg"),
            ("days", 0, "reserve_exhaustion_roundoff_ch2o_mg"), ("days", 0, "total_allocation_ch2o_mg"),
            ("closing_state", "source_leaves", 0, "active"), ("closing_state", "internodes", 0, "rank"),
            ("closing_state", "internodes", 0, "age_degree_days"), ("daily_hashes", 1, 0),
            ("implementation", "profile_revision"),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                changed = copy.deepcopy(run)
                target = changed
                for step in edit[:-1]:
                    target = target[step]
                value = target[edit[-1]]
                target[edit[-1]] = not value if isinstance(value, bool) else value + 1
                bad = self.save_json("edited.csrun", changed)
                existing = self.path / "existing.csrun"
                existing.write_bytes(b"old accepted bytes\x00\xff")
                before = set(self.path.iterdir())
                self.failed(bad, "--days", 2, "--out", existing)
                self.assertEqual(existing.read_bytes(), b"old accepted bytes\x00\xff")
                self.assertEqual(set(self.path.iterdir()), before)

    def test_strict_json_rejects_duplicate_members_and_unknown_formats(self):
        valid = json.dumps(SCENARIO)
        duplicates = [
            valid.replace('"format": "cropsim-w4-scenario-1"',
                          '"format": "cropsim-w4-scenario-1", "format": "cropsim-w4-scenario-1"', 1),
            valid.replace('"capacity_ch2o_mg": 10',
                          '"capacity_ch2o_mg": 10, "capacity_ch2o_mg": 10', 1),
            valid.replace('"leaf_id": 19', '"leaf_id": 19, "leaf_id": 19', 1),
        ]
        for payload in duplicates:
            with self.subTest(payload=payload):
                path = self.path / "duplicates.json"
                self.assertNotEqual(payload, valid)
                path.write_text(payload, encoding="utf-8")
                self.assertIn("duplicate", self.failed(path))
        for tag in ("cropsim-w4-scenario-2", "cropsim-w4-run-99"):
            with self.subTest(tag=tag):
                bad = self.save_json("unsupported.json", SCENARIO | {"format": tag})
                self.assertIn("unsupported", self.failed(bad))
        path = self.path / "almost.json"
        path.write_text(valid.replace('"capacity_ch2o_mg": 10', '"capacity_ch2o_mg": 1e309', 1), encoding="utf-8")
        self.failed(path)

    def test_late_overflow_preserves_existing_bundle_and_rejects_partial_result(self):
        payload = copy.deepcopy(SCENARIO)
        payload["initial"].update(reserve_ch2o_mg=0, source_leaves=[], internodes=[])
        for day in payload["days"]:
            day.update(deactivate_leaf_ids=[], intervals=[], maintenance_requested_ch2o_mg=sys.float_info.max * .75)
        bad = self.save_json("late-overflow.json", payload)
        prefix, data = self.bundle(bad, "accepted-prefix.csrun", "--days", 1)
        self.assertEqual(data["committed_day"], 1)
        original = prefix.read_bytes()
        listing = set(self.path.iterdir())
        diagnostic = self.failed(prefix, "--days", 2, "--out", prefix)
        self.assertRegex(diagnostic, r"day\s+2\b")
        self.assertEqual(prefix.read_bytes(), original)
        self.assertEqual(set(self.path.iterdir()), listing)
        destination = self.path / "should-not-exist.csrun"
        self.assertRegex(self.failed(bad, "--out", destination), r"day\s+2\b")
        self.assertFalse(destination.exists())
        self.assertEqual(set(self.path.iterdir()), listing)
        vanished = copy.deepcopy(payload)
        vanished["days"][1]["maintenance_requested_ch2o_mg"] = 1
        self.assertRegex(self.failed(self.save_json("late-rounded-away.json", vanished)), r"day\s+2\b")

    def test_replaces_existing_file_and_cleans_failed_staging_file(self):
        target = self.path / "replacement.csrun"
        target.write_bytes(b"old accepted bytes\x00\xff")
        self.successful(self.source, "--out", target)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["committed_day"], 2)
        directory = self.path / "directory-client-output.csrun"
        directory.mkdir()
        child = directory / "original"
        child.write_bytes(b"keep")
        before = set(self.path.iterdir())
        self.failed(self.source, "--out", directory, status=3)
        self.assertEqual(child.read_bytes(), b"keep")
        self.assertEqual(set(self.path.iterdir()), before)

    def test_legacy_template_remains_relative_to_its_document(self):
        source_tree = FIXTURES.parents[3] / "data" / "crops" / "tomato"
        destination = self.path / "relative crop"
        shutil.copytree(source_tree, destination)
        legacy = self.path / "legacy.yaml"
        legacy.write_text('template: "relative crop/tomato.yaml"\nparamset: calypso\nvariant: B\nseed: 42\n',
                          encoding="utf-8")
        path = self.path / "legacy.csrun"
        snapshot = self.successful(legacy, "--days", 2, "--out", path, "--hash-every-day")
        bundle = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn(bundle["format"], ("cropsim-run-2", "cropsim-run-3"))
        self.assertEqual(bundle["last_day"], 2)
        self.assertEqual(bundle["snapshot"], snapshot)
        self.assertEqual(len(bundle["daily_hashes"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
