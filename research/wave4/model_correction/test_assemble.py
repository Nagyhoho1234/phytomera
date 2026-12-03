"""Verify exact assembly counts, thresholds, custody, and rejection behavior."""

from collections import Counter
from pathlib import Path
import subprocess
import tempfile
import unittest

from .assemble import _pin, _residual, assemble
from .report import REPO, _assessment_rows, _check_candidates, _json_text


class AssemblyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        git = subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, check=True, text=True,
        )
        cls.revision = git.stdout.strip()
        cls.envelope = assemble(cls.revision)
        cls.assessments = {row["id"]: row for row in cls.envelope["assessments"]}

    def test_exact_reviewed_bytes_normalize_deterministically(self):
        self.assertEqual(_json_text(self.envelope), _json_text(assemble(self.revision)))
        self.assertEqual(len(self.envelope["artifacts"]), 53)
        self.assertEqual(len(self.envelope["candidates"]), 20)
        self.assertEqual(Counter(row["kind"] for row in self.assessments.values()), {
            "fitted_adequacy": 22, "retrospective_transfer": 47, "unsupported_endpoint": 4,
            "prospective_validation": 1, "numerical_parity": 1,
        })
        artifacts = {artifact["id"]: artifact for artifact in self.envelope["artifacts"]}
        candidates = _check_candidates(self.envelope["candidates"], artifacts, REPO)
        _, rows = _assessment_rows(list(self.assessments.values()), artifacts, candidates)
        self.assertEqual(len(rows), 3536)
        for held in ("prospective", "native"):
            self.assertEqual(self.assessments[held]["status"], "pending")
            self.assertFalse(self.assessments[held]["metrics"])

    def test_dwarf_gates_preserve_all_12_checks_per_cultivar(self):
        for source in ("red", "orange"):
            rows = [
                metric for stage in ("published_role_challenge", "family_excluded_challenge")
                for metric in self.assessments[f"{source}-policy-{stage}"]["metrics"]
                if "criterion" in metric
            ]
            self.assertEqual(len(rows), 12)
            failed = [row for row in rows if not row["met"]]
            self.assertEqual(len(failed), 4)
            self.assertTrue(all("3a" in row["group"] and row["value"] > 1 for row in failed))
            weighted = self.assessments[f"{source}-cohort_weighted_mean-nested_calibration"]
            fixed = self.assessments[f"{source}-fixed_5_6-nested_calibration"]
            self.assertGreater(len(weighted["residuals"]), 0)
            self.assertEqual(len(weighted["residuals"]), len(fixed["residuals"]))
            aggregation = [metric for metric in weighted["metrics"]
                           if metric["metric"] in {"equal_folder_mae_pp", "supporting_weeks"}]
            self.assertEqual(len(aggregation), 4)
            self.assertTrue(all(metric["n"] == 4 for metric in aggregation))

    def test_belgian_fall_and_agc_crop_limits_are_visible(self):
        belgian = self.assessments["belgian-fw-proportional-fall_challenge"]
        supported = [row for row in belgian["residuals"] if row["in_support"]]
        excluded = [row for row in belgian["residuals"] if not row["in_support"]]
        self.assertEqual((len(supported), len(excluded)), (81, 3))
        self.assertTrue(all(row["predicted"] is None and row["reason"] for row in excluded))
        gates = [metric for metric in belgian["metrics"] if "met" in metric]
        self.assertEqual(sum(not metric["met"] for metric in gates), 3)
        coverage = next(metric for metric in gates if metric["metric"] == "fall_supported_row_fraction")
        self.assertEqual(coverage["n"], 84)
        self.assertAlmostEqual(coverage["value"], 81 / 84)
        baseline = self.assessments["belgian-fixed-056-fall_challenge"]
        original = self.assessments["belgian-fixed-056-historical_full_fall"]
        self.assertAlmostEqual(baseline["metrics"][1]["value"], 0.9008561111111112)
        self.assertAlmostEqual(original["metrics"][1]["value"], 0.8996950000000001)
        agc_fit = self.assessments["agc-all_date_fit"]
        agc_deletion = self.assessments["agc-leave_one_date_out"]
        self.assertEqual(agc_fit["kind"], "fitted_adequacy")
        self.assertEqual(agc_deletion["kind"], "fitted_adequacy")
        adjacent = self.assessments["agc-adjacent_pair_deletion"]
        self.assertTrue(all("sensitivity only" in metric["criterion"]
                            for metric in adjacent["metrics"] if "criterion" in metric))
        self.assertIn("one managed crop", agc_fit["finding"])
        self.assertEqual(sum(len(row["residuals"]) for key, row in self.assessments.items()
                             if key.startswith("agc-")), 36)

    def test_refuses_missing_git_pin_and_inconsistent_source_residual(self):
        with self.assertRaisesRegex(ValueError, "unavailable assembly input"):
            assemble("0" * 40)
        with self.assertRaisesRegex(ValueError, "source residual differs"):
            _residual("row", "group", "g", 2, 1, "sheet row 1", 1)

    def test_refuses_changed_integrated_file_even_when_pinned_blob_exists(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary)
            args = ["git", "-C", str(repo)]
            subprocess.run([*args, "init", "--quiet"], check=True)
            path = repo / "evidence.json"
            path.write_bytes(b"frozen evidence")
            subprocess.run([*args, "add", "evidence.json"], check=True)
            subprocess.run([*args, "-c", "user.name=Assembly Test", "-c",
                            "user.email=assembly-test@localhost", "commit", "-qm", "Evidence"],
                           check=True)
            revision = subprocess.check_output([*args, "rev-parse", "HEAD"], text=True).strip()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                _pin(repo, [], "evidence", "result", "evidence.json", revision)


if __name__ == "__main__":
    unittest.main()
