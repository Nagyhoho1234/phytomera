"""Contract, split, source and reproducibility checks for Orange v1."""

import copy
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from . import model, source
from .__main__ import assess, code_pin, write_artifacts


def simulated_weeks(protocol):
    weeks = []
    for trial, family, role in source.trial_folders(protocol):
        for index in range(1, int(family["id"]) + 1):
            weeks.append({
                "sample": f"{trial}/{index}",
                "group": f"Dataset{trial}_Orange",
                "trial": trial,
                "family": family["id"],
                "role": role,
                "calendar": "Monday",
                "observed_percent_exact": str(8 + index),
                "source_rows": [f"{trial}.csv:{index}"],
            })
    return weeks


class OrangeDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract, *_ = source.pins()
        cls.protocol = cls.contract["dwarf_dmc_protocol"]
        cls.common = cls.contract["common_reporting"]

    def test_exact_weighted_median_interval_and_equal_folder_weight(self):
        self.assertEqual(model.weighted_median([[1, 2, 2, 2], [9]]), Fraction(11, 2))
        folders = {"1": [simulated_weeks(self.protocol)[0]], "2": [
            {
                **simulated_weeks(self.protocol)[1],
                "observed_percent_exact": str(value),
            } for value in (8, 8, 8, 16)
        ]}
        self.assertEqual(model.fit(folders, ["1", "2"], model.MEAN), Fraction(19, 2))
        self.assertEqual(model.fit(folders, ["1", "2"], model.MEDIAN), 9)

    def test_inner_tie_prefers_median(self):
        weeks = [{**week, "observed_percent_exact": "10"} for week in simulated_weeks(self.protocol)]
        low, _ = model.fold_data(weeks, self.protocol)
        result = model.select(low, list(low), Fraction("1e-12"))
        self.assertEqual(result["selected_estimator"], model.MEDIAN)
        self.assertEqual(set(result["inner_objective_mae_pp"].values()), {0})

    def test_high_dli_never_changes_selection_or_parameters(self):
        weeks = simulated_weeks(self.protocol)
        _, _, original = model.calendar_assessment(weeks, self.protocol, self.common)
        for week in weeks:
            if week["role"] == "challenge":
                week["observed_percent_exact"] = "80"
        _, _, changed = model.calendar_assessment(weeks, self.protocol, self.common)
        self.assertEqual(original, changed)
        for held, result in original["family_deletions"].items():
            self.assertNotIn(held, result["training_folders"])
            self.assertEqual(len(result["training_folders"]), 3)
            for fold in result["inner_folds"]:
                self.assertEqual(len(fold["training_folders"]), 2)
                self.assertNotIn(held, fold["training_folders"])
                self.assertNotIn(fold["held_calibration_folder"], fold["training_folders"])

    def test_fold_rejects_missing_duplicate_wrong_role_and_invalid_dmc(self):
        weeks = simulated_weeks(self.protocol)
        for invalid in (
            [week for week in weeks if week["trial"] != "1"],
            [*weeks, weeks[0]],
            [{**weeks[0], "role": "challenge"}, *weeks[1:]],
            [{**weeks[0], "observed_percent_exact": "0"}, *weeks[1:]],
            [{**weeks[0], "observed_percent_exact": "101"}, *weeks[1:]],
            [{**weeks[0], "group": "Dataset1_Red"}, *weeks[1:]],
        ):
            with self.subTest(invalid=invalid[0]), self.assertRaises(ValueError):
                model.fold_data(invalid, self.protocol)
        low, high = model.fold_data(weeks, self.protocol)
        with self.assertRaisesRegex(ValueError, "low-DLI folders"):
            model.fit({**low, **high}, ["1a", "2"], model.MEDIAN)

    def test_gate_requires_each_folder_calendar_and_design(self):
        scores = {
            calendar: {stage: [
                {"trial": trial, "disposition": "selected", "mae_pp": 1.0,
                 "mae_pp_exact": "1", "n": 3, "estimator": model.MEDIAN}
                for trial in self.protocol["challenge_folders"]
            ] for stage in (model.PUBLISHED, model.EXCLUDED)}
            for calendar in source.WEEKDAYS
        }
        rules = self.protocol["gate"]
        trials = self.protocol["challenge_folders"]
        result = model.gate(scores, {}, rules, trials)
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["checks"]), 12)
        scores["Thursday"][model.EXCLUDED][0]["mae_pp_exact"] = "10000000000001/10000000000000"
        result = model.gate(scores, {}, rules, trials)
        self.assertFalse(result["passed"])
        self.assertEqual(sum(not row["passed"] for row in result["checks"]), 1)
        scores["Monday"][model.PUBLISHED].pop()
        self.assertEqual(sum(not row["passed"] for row in model.gate(scores, {}, rules, trials)["checks"]), 2)

    def test_week_median_excludes_duplicate_ratios_in_both_origins(self):
        foundation = {
            "eligible": True, "trial": "1", "group": "Dataset1_Orange",
            "role": "calibration", "family": "1",
        }
        rows = [
            {**foundation, "date": date, "dmc_percent_exact": value, "source_ref": str(index)}
            for index, (date, value) in enumerate((
                ("2022-10-03", "8"), ("2022-10-04", "8.0"), ("2022-10-06", "10"),
            ))
        ]
        rows.append({**rows[0], "eligible": False, "dmc_percent_exact": "20"})
        monday, = source.weekly_rows(rows, "Monday")
        self.assertEqual(Fraction(monday["observed_percent_exact"]), 9)
        self.assertEqual(monday["source_rows"], ["0", "1", "2"])
        self.assertEqual(monday["duplicate_fraction_rows"], 1)
        self.assertTrue(monday["multivalue_week"])
        thursdays = source.weekly_rows(rows, "Thursday")
        self.assertEqual([Fraction(week["observed_percent_exact"]) for week in thursdays], [8, 10])


class OrangeCustodyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract, cls.exposure, cls.manifest, _, _ = source.pins()
        cls.revision = source.git("log", "-1", "--format=%H", "HEAD", "--", source.CODE_DIR).decode().strip()
        cls.project_root = Path(os.environ["CROPSIM_EVIDENCE_ROOT"])
        cls.archive_tool = os.environ.get("CROPSIM_TEST_ARCHIVE_TOOL", "tar")

    def test_actual_retained_source_and_deterministic_assessment(self):
        first = assess(self.project_root, self.archive_tool, self.revision)
        self.assertEqual(first, assess(self.project_root, self.archive_tool, self.revision))
        observations = json.loads(first["observations.json"])
        scores = json.loads(first["scores.json"])
        run = json.loads(first["calibration-manifest.json"])
        self.assertEqual(len(run["inputs"]["production_members"]), 7)
        self.assertEqual(len(scores["gate"]["checks"]), 12)
        self.assertEqual(run["exposure"]["prospective_eligible_cohorts"], [])
        self.assertEqual(run["code"]["revision"], self.revision)
        self.assertTrue(all(row["cultivar"] == source.CULTIVAR for row in observations["raw_production_rows"]))
        for calendar, old in scores["historical_fixed_comparison"]["calendars"].items():
            old = {row["group"]: row for row in old["orange_folder_metrics"]}
            checks = scores["calendars"][calendar][model.FITTED] + scores["calendars"][calendar][model.PUBLISHED]
            for row in checks:
                if row["estimator"] == "fixed_5_6":
                    reference = old[row["group"]]
                    self.assertEqual(row["n"], reference["n"])
                    self.assertAlmostEqual(row["mae_pp"], reference["mae"], places=12)
        locators = {row["source_ref"] for row in observations["raw_production_rows"] if row["eligible"]}
        residuals = list(csv.DictReader(io.StringIO(first["residuals.csv"].decode())))
        self.assertTrue(residuals)
        for row in residuals:
            self.assertTrue(set(row["source_ref"].split("|")) <= locators)
            self.assertAlmostEqual(float(row["residual"]), float(row["predicted"]) - float(row["observed"]))

    def test_archive_byte_change_is_rejected_before_decompression(self):
        archive = self.exposure["custody"]["sources"]["dwarf"]["archive"]
        original = (self.project_root / archive).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / archive
            path.parent.mkdir(parents=True)
            path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.assertRaisesRegex(ValueError, "Pinned bytes changed"):
                source.extract(Path(temp), "invalid-tar", self.contract, self.exposure, self.manifest)

    def test_wrong_member_identity_and_checks(self):
        manifest = copy.deepcopy(self.manifest)
        spec = next(
            spec for name, spec in manifest["members"].items()
            if "Dataset1_Orange/Production_" in name
        )
        spec["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "disagree on Dataset1_Orange/Production"):
            source.extract(self.project_root, self.archive_tool, self.contract, self.exposure, manifest)
        with self.assertRaisesRegex(ValueError, "40-hex"):
            code_pin("HEAD")
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing or different"):
                write_artifacts(output, {"scores.json": b"expected"}, check=True)
            self.assertFalse((output / "scores.json").exists())
            (output / "scores.json").write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "Missing or different"):
                write_artifacts(output, {"scores.json": b"expected"}, check=True)
            self.assertEqual((output / "scores.json").read_bytes(), b"edited")

    def test_existing_output_directory_and_file_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            existing_file = path / "scores.json"
            existing_file.write_bytes(b"preserve")
            for existing in (path, existing_file):
                with self.assertRaisesRegex(ValueError, "fresh output directory"):
                    write_artifacts(existing, {"scores.json": b"replacement"}, check=False)
            self.assertEqual(existing_file.read_bytes(), b"preserve")
            self.assertEqual(list(path.iterdir()), [existing_file])

    def test_redirected_parent_and_existing_output_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "target"
            target.mkdir()
            (target / "scores.json").write_bytes(b"preserve")
            link = base / "redirect"
            if os.name == "nt":
                subprocess.run(
                    ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                    check=True, capture_output=True,
                )
            else:
                link.symlink_to(target, target_is_directory=True)
            try:
                for path, check in ((link, False), (link, True), (link / "nested", False)):
                    with self.assertRaisesRegex(ValueError, "Redirected output path"):
                        write_artifacts(path, {"scores.json": b"preserve"}, check=check)
                self.assertEqual((target / "scores.json").read_bytes(), b"preserve")
                self.assertFalse((target / "nested").exists())
            finally:
                if os.name == "nt":
                    link.rmdir()
                else:
                    link.unlink()

    def test_cli_invalid_inputs_create_no_output_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            output = base / "uncreated" / "artifacts"
            archive = base / self.exposure["custody"]["sources"]["dwarf"]["archive"]
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b"invalid archive")
            for revision, expected in (("HEAD", "40-hex"), (self.revision, "Pinned bytes changed")):
                process = subprocess.run(
                    [
                        sys.executable, "-m", "research.wave4.model_correction.orange",
                        "--project-root", str(base), "--code-revision", revision, "--output", str(output),
                    ],
                    cwd=source.ROOT, capture_output=True, text=True,
                )
                self.assertEqual(process.returncode, 2, process.stderr)
                self.assertIn(expected, process.stderr)
                self.assertFalse(output.parent.exists())


if __name__ == "__main__":
    unittest.main()
