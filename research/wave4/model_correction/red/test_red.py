"""Exercise the actual Red source, grouped selection and replay checks."""

import copy
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from . import protocol, source
from .__main__ import artifacts, output_directory, residual_csv


def week(value, folder="1", sample=1):
    return {"sample": f"{folder}-{sample}", "observed": Fraction(value), "source_rows": [f"{folder}:1"], "distinct_dmc_pct": [Fraction(value)],
            "duplicate_fraction_rows": 0}


class DesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inputs, _ = source.frozen_inputs()
        cls.contract = inputs["contract"]
        cls.design = cls.contract["dwarf_dmc_protocol"]

    def test_exact_weighted_median_interval_and_equal_folder_mean(self):
        training = {"1": [week(2), week(4)], "2": [week(8), week(10), week(12), week(14)]}
        self.assertEqual(protocol.parameter(training, protocol.MEDIAN), 6)
        self.assertEqual(protocol.parameter(training, protocol.MEAN), 7)
        with self.assertRaisesRegex(ValueError, "at least two"):
            protocol.parameter({"1": [week(1)]}, protocol.MEDIAN)
        with self.assertRaisesRegex(ValueError, "0 < weekly DMC"):
            protocol.parameter({"1": [week(0)], "2": [week(2)]}, protocol.MEAN)

    def test_distinct_ratios_and_week_origins(self):
        rows = [{"folder": "1", "cohort": "Dataset1_Red", "eligible": True, "row": f"member:{index}",
                 "date": day, "dmc_fraction": value}
                for index, (day, value) in enumerate(
                    [("2022-01-03", "0.1"), ("2022-01-05", "0.1"), ("2022-01-06", "0.3")])]
        monday, = source.weekly_groups(rows, ["1"], 0)["1"]
        self.assertEqual(monday["observed"], 20)
        self.assertEqual(monday["duplicate_fraction_rows"], 1)
        self.assertEqual(monday["source_rows"], ["member:0", "member:1", "member:2"])
        self.assertEqual([row["observed"] for row in source.weekly_groups(rows, ["1"], 3)["1"]], [10, 30])
        with self.assertRaisesRegex(ValueError, "missing eligible"):
            source.weekly_groups(rows, ["1", "2"], 3)

    def test_closed_domain(self):
        protocol.validate_domain(source.STUDY, source.CULTIVAR, True, "1a", self.design)
        for args in ((source.STUDY, "F13469B Orange", True, "1a"),
                     (source.STUDY, source.CULTIVAR, False, "1a"),
                     (source.STUDY, source.CULTIVAR, 1, "1a"),
                     ("other source", source.CULTIVAR, True, "1a"),
                     (source.STUDY, source.CULTIVAR, True, "4a")):
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, "outside"):
                protocol.validate_domain(*args, self.design)

    def test_tied_loss_prefers_median(self):
        values = {folder: [week(10, folder)] for folder in self.design["calibration_folders"]}
        selected = protocol.fit(values, Fraction("1e-12"))
        self.assertEqual(selected["selected_estimator"], protocol.MEDIAN)
        self.assertEqual(selected["fits"][protocol.MEAN]["disposition"], "not_selected")

    def test_group_integrity_and_challenge_not_used_by_selection(self):
        folders = self.design["calibration_folders"] + self.design["challenge_folders"]
        groups = {folder: [week(11, folder)] for folder in folders}
        weekly = {"Monday": groups, "Thursday": copy.deepcopy(groups)}
        scores, fits, gate, residuals = protocol.assess(weekly, self.contract)
        self.assertTrue(gate["met"])
        self.assertEqual(gate["required_checks"], 12)
        for folder in self.design["calibration_folders"]:
            fit = fits["Monday"]["family_deletions"][folder]
            self.assertNotIn(folder, fit["training_folders"])
            for fold in fit["inner_folds"]:
                self.assertNotIn(folder, fold["training_folders"])
                self.assertNotIn(fold["calibration_folder_held_out"], fold["training_folders"])
                self.assertEqual(len(fold["training_folders"]), 2)
        for result in scores["Thursday"][protocol.EXCLUDED]["folders"]:
            self.assertNotIn(result["family"], result["training_folders"])
            self.assertEqual(len(result["training_folders"]), 3)
        weekly["Monday"]["1a"][0]["observed"] = Fraction(12)
        self.assertTrue(protocol.assess(weekly, self.contract)[2]["met"])
        weekly["Monday"]["1a"][0]["observed"] = Fraction("12.000000000001")
        changed_scores, changed_fits, changed_gate, rerun_residuals = protocol.assess(weekly, self.contract)
        self.assertEqual(changed_fits, fits)
        self.assertEqual(changed_scores["Thursday"], scores["Thursday"])
        self.assertFalse(changed_gate["met"])
        self.assertEqual(changed_gate["disposition"], "retrospective_only")
        self.assertEqual(len(changed_gate["failed_checks"]), 2)
        self.assertNotEqual(residual_csv(residuals), residual_csv(rerun_residuals))
        del weekly["Thursday"]["3a"]
        with self.assertRaisesRegex(ValueError, "incorrect group membership"):
            protocol.assess(weekly, self.contract)

    def test_rejects_bad_commit_or_working_blob(self):
        with self.assertRaisesRegex(ValueError, "full lowercase"):
            source.code_identity("HEAD")
        relative = source.FROZEN["contract"][1]
        with self.assertRaisesRegex(ValueError, "unapproved working file"):
            source.check_git_pin(source.REPO, source.FROZEN["contract"][0], relative, "0" * 64)

    def test_production_shape_duplicate_key_and_out_of_range(self):
        columns = list(source.RAW_COLUMNS)
        base = "2022-01-01;F12414;1;2;3;"
        spec = {"raw_header": columns, "header_row_lines": [1], "blank_rows": 0,
                "expected_data_rows": 2, "sha256": "test"}
        member = "Dataset1_Red/example.csv"
        header = ";".join(columns) + "\n"
        with self.assertRaisesRegex(ValueError, "duplicate Red harvest date"):
            list(source.read_production(member, spec, (header + base + "10%\n" + base + "0.11\n").encode(), "test"))
        new_day = base.replace("2022-01-01", "2022-01-02")
        with self.assertRaisesRegex(ValueError, "out of range"):
            list(source.read_production(member, spec, (header + base + "10%\n" + new_day + "110%\n").encode(), "test"))
        rows = list(source.read_production(member, spec, (header + base + "10%\n" + new_day + "0\n").encode(), "test"))
        self.assertEqual(Fraction(rows[0]["dmc_fraction"]), Fraction("0.1"))
        self.assertEqual(rows[0]["raw"][source.historical.DRY_MATTER], "10%")
        self.assertFalse(rows[1]["eligible"])


class OutputGuardTests(unittest.TestCase):
    def test_existing_bytes_preserved_and_check_is_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            output = project / "other-study"
            output.mkdir()
            existing = output / "scores.json"
            existing.write_bytes(b"untouched evidence")
            command = [sys.executable, "-m", "research.wave4.model_correction.red",
                       "--project-root", str(project), "--code-revision", "HEAD", "--output", str(output)]
            result = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"fresh output directory", result.stderr)
            check = subprocess.run([*command, "--check"], capture_output=True, check=False)
            self.assertEqual(check.returncode, 2)
            self.assertIn(b"full lowercase Git commit", check.stderr)
            self.assertEqual(list(output.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b"untouched evidence")

    def test_rejects_redirected_parent_and_existing_sentinel_is_intact(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            real = project / "private-results"
            real.mkdir()
            sentinel = real / "scores.json"
            sentinel.write_bytes(b"preserve")
            redirect = project / "redirect"
            if os.name == "nt":
                script = "New-Item -ItemType Junction -Path '%s' -Target '%s' | Out-Null"
                paths = tuple(str(path).replace("'", "''") for path in (redirect, real))
                subprocess.run(["powershell", "-NoProfile", "-Command", script % paths],
                               check=True, capture_output=True)
            else:
                redirect.symlink_to(real, target_is_directory=True)
            for check in (False, True):
                with self.assertRaisesRegex(ValueError, "redirected output path"):
                    output_directory(redirect / "new-results", project, check=check)
            self.assertFalse((real / "new-results").exists())
            self.assertEqual(sentinel.read_bytes(), b"preserve")

    def test_rejects_retained_input_and_historical_output_directories(self):
        project = Path.cwd()
        for path in (project / "literature" / "new-results",
                     source.REPO / "examples/research/public_validation/new-results"):
            with self.assertRaisesRegex(ValueError, "outside retained input"):
                output_directory(path, project, check=False)


class RetainedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = Path(os.environ["CROPSIM_PROJECT_ROOT"])
        cls.revision = os.environ["CROPSIM_RED_CODE_REVISION"]
        cls.tool = os.getenv("CROPSIM_DWARF_ARCHIVE_TOOL", "tar")
        cls.inputs, _ = source.frozen_inputs()

    def test_actual_archive_matches_historical_week_locators_and_dmc(self):
        data, _ = artifacts(self.project, self.revision, self.tool)
        observations = json.loads(data["observations.json"])
        historical = json.loads((source.REPO / "examples/research/public_validation/dwarf/details.json").read_bytes())
        dmc = historical["tests"]["dwarf_fruit_dmc"]
        self.assertEqual(len(observations["production_members"]), 7)
        self.assertEqual(sum(not row["eligible"] for row in observations["production_rows"]), 17)
        for calendar, legacy in (("Monday", "rows"), ("Thursday", "shifted_weeks")):
            prior = {row["sample_id"]: (row["observed"], row["source_rows"])
                     for row in dmc[legacy] if row["group"].endswith("_Red")}
            current = {week["sample"]: (week["observed"], week["source_rows"])
                       for folder in observations["weekly"][calendar].values() for week in folder}
            self.assertEqual(current, prior)

    def test_replay_is_exact_and_residual_direction_matches(self):
        first, _ = artifacts(self.project, self.revision, self.tool)
        second, _ = artifacts(self.project, self.revision, self.tool)
        self.assertEqual(first, second)
        for residual in csv.DictReader(first["residuals.csv"].splitlines()):
            self.assertAlmostEqual(float(residual["residual"]),
                                   float(residual["predicted"]) - float(residual["observed"]), places=12)
        result = json.loads(first["scores.json"])
        self.assertEqual(result["assessment_label"], "previously exposed retrospective assessment")

    def test_mutated_archive_is_rejected_before_extraction(self):
        custody = self.inputs["exposure"]["custody"]
        archive = custody["sources"]["dwarf"]["archive"]
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            retained = project / Path(archive).parent
            retained.mkdir(parents=True)
            for filename in self.inputs["source_manifest"]["retained_files"]:
                shutil.copyfile(self.project / Path(archive).parent / filename, retained / filename)
            pinned = project / archive
            data = pinned.read_bytes()
            pinned.write_bytes(bytes([data[0] ^ 1]) + data[1:])
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                source.extract(project, self.inputs, self.tool)


if __name__ == "__main__":
    unittest.main()
