from contextlib import redirect_stderr, redirect_stdout
import io
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from . import run


def row(day, number, fresh, dry, *, cohort="summer", zone=1):
    return {
        "sample_id": f"{day}/DAA21/zone{zone}/a/{number}",
        "source_row": number, "date": day, "cohort": cohort, "zone": zone,
        "fresh_weight_g": str(fresh), "dry_weight_g": str(dry), "diameter_mm": "23.5",
    }


def summer_fixture():
    return [
        row(f"2020-07-{day:02}", 12 * day + index, 10 * day + index, 2 * day + index / 10,
            zone=1 + index % 2)
        for day in range(1, 8)
        for index in range(12 if day < 7 else 10)
    ]


def prediction(model, fw, **overrides):
    options = {"source": run.SOURCE, "assay": run.ASSAY, "unit": "g"} | overrides
    return model.predict(fw, **options)


class CalibrationTests(unittest.TestCase):
    def test_equal_date_weight_with_unequal_row_counts(self):
        rows = [row("a", 1, 10, 1), row("b", 2, 20, 6), row("b", 3, 10, 5), row("c", 4, 30, 12)]
        result = run.fit(rows)
        expected = (10 + (120 + 50) / 2 + 360) / (100 + (400 + 100) / 2 + 900)
        self.assertAlmostEqual(result["coefficient"], expected)
        self.assertNotAlmostEqual(result["coefficient"], (10 + 120 + 50 + 360) / 1500)
        self.assertEqual(result["training_fw_interval_g"], [10, 30])

    def test_invalid_fits_are_rejected(self):
        valid = [row(day, i, 10, 1) for i, day in enumerate("abc", start=1)]
        with self.assertRaisesRegex(ValueError, "at least three"):
            run.fit(valid[:2])
        for fw, dw in [(0, 0), (10, -1), (10, 20), (math.inf, 1), (10, math.nan)]:
            with self.subTest(fw=fw, dw=dw), self.assertRaisesRegex(ValueError, "paired weights"):
                run.fit(valid[:2] + [row("c", 3, fw, dw)])
        with self.assertRaisesRegex(ValueError, "denominator"):
            run.fit([row(day, i, 1e-250, 1e-251) for i, day in enumerate("abc", start=1)])
        with self.assertRaisesRegex(ValueError, "strictly between"):
            run.fit([row(day, i, 10, 10) for i, day in enumerate("abc", start=1)])

    def test_fall_outcomes_do_not_enter_summer_calibration(self):
        summer = summer_fixture()
        expected = run.calibrate({"observations": summer}, {})
        fall = [row("2020-09-01", 100, 1, "invalid", cohort="fall")]
        self.assertEqual(expected, run.calibrate({"observations": summer + fall}, {}))

    def test_fold_excludes_both_zones_and_uses_its_own_fw_domain(self):
        result = run.calibrate({"observations": summer_fixture()}, {})
        first = result["summer_folds"][0]
        self.assertEqual(first["fit"]["training_dates_count"], 6)
        self.assertEqual(first["fit"]["training_rows_count"], 70)
        self.assertEqual(len(first["held_out_source_rows"]), 12)
        self.assertNotIn(first["held_out_date"], first["fit"]["training_source_rows_by_date"])
        self.assertEqual(first["fit"]["training_fw_interval_g"][0], 20)
        self.assertEqual(result["locked_fit"]["training_fw_interval_g"][0], 10)

    def test_mutated_archive_fails_byte_verification(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(run, "verify_code_revision", return_value={}):
            archive = Path(temporary) / "archive.zip"
            archive.write_bytes(b"modified deposit")
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                run.load_evidence(archive, "ignored")

    def test_contract_mismatch_fails_before_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_bytes(b'{"max_mae_g": 1.0}')
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                run.read_pinned(path, next(iter(run.CONTRACT_PINS.values()))[1])

    def test_tampered_calibration_aborts_before_assessment(self):
        with (tempfile.TemporaryDirectory() as temporary,
              patch.object(run, "load_evidence", return_value=({"observations": summer_fixture()}, {}, {})),
              patch.object(run, "assess") as assess,
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr):
            lock = Path(temporary) / "lock.json"
            args = ["--archive", "unused", "--code-revision", "unused"]
            run.main(["calibrate", *args, "--out", str(lock)])
            lock.write_bytes(lock.read_bytes().replace(b"fw_proportional", b"changed", 1))
            output = Path(temporary) / "assessment"
            with self.assertRaises(SystemExit) as failure:
                run.main(["assess", *args, "--calibration", str(lock), "--out", str(output)])
            self.assertEqual(failure.exception.code, 2)
            self.assertIn("calibration lock does not match", stderr.getvalue())
            assess.assert_not_called()
            self.assertFalse(output.exists())


class DomainAndScoreTests(unittest.TestCase):
    def test_both_domain_edges_are_inclusive_without_clamping(self):
        model = run.Fit(0.05, 35, 205)
        self.assertEqual(prediction(model, 35), 1.75)
        self.assertEqual(prediction(model, 205), 10.25)
        self.assertIsNone(prediction(model, math.nextafter(35, 0)))
        self.assertIsNone(prediction(model, math.nextafter(205, math.inf)))

    def test_wrong_context_yields_no_prediction(self):
        model = run.Fit(0.05, 35, 205)
        for kwargs in ({"source": "not-hoogstraten"}, {"assay": "structural_dw"}, {"unit": "kg"}):
            with self.subTest(kwargs=kwargs):
                self.assertIsNone(prediction(model, 80, **kwargs))

    def test_invalid_weight_fails(self):
        model = run.Fit(0.05, 35, 205)
        for weight in (0, -1, math.inf, math.nan, True, "80"):
            with self.subTest(weight=weight), self.assertRaisesRegex(ValueError, "positive finite"):
                prediction(model, weight)

    def test_scoring_uses_identical_rows_and_keeps_rejected_denominator(self):
        model = run.Fit(0.05, 35, 205)
        rows = run.score_rows([row("a", 1, 25, 2), row("a", 2, 40, 4), row("b", 3, 206, 12)], model)
        self.assertEqual(rows[0]["outside_reason"], "below_training_fw_minimum")
        self.assertEqual(rows[2]["outside_reason"], "above_training_fw_maximum")
        self.assertEqual(rows[0]["comparisons"], {})
        self.assertEqual(rows[2]["comparisons"], {})
        self.assertEqual(rows[1]["comparisons"][run.CANDIDATE], {"prediction_g": 2, "residual_g": -2})
        summary = run.evaluation(rows)
        self.assertEqual(summary["coverage"]["eligible"], 3)
        self.assertEqual(summary["coverage_by_date"]["b"]["supported"], 0)
        self.assertTrue(all(metrics["n"] == 1 for metrics in summary["metrics"].values()))

    def test_date_balanced_mae_bias_and_pooled_rmse_differ(self):
        model = run.Fit(0.05, 35, 205)
        rows = run.score_rows([row("a", 1, 100, 1), row("b", 2, 100, 6), row("b", 3, 100, 6)], model)
        result = run.evaluation(rows)["metrics"][run.CANDIDATE]
        self.assertEqual(result["date_balanced_bias"], 1.5)
        self.assertEqual(result["date_balanced_mae"], 2.5)
        self.assertAlmostEqual(result["row_pooled_rmse"], math.sqrt(6))

    def test_gate_thresholds_and_required_folds(self):
        candidate = {"date_balanced_mae": 0.5, "date_balanced_bias": -0.3, "dates": 7}
        baseline = {"date_balanced_mae": 0.7}
        challenge = {"coverage": {"fraction": 0.8}, "metrics": {
            run.CANDIDATE: candidate, run.BASELINE: baseline,
        }}
        folds = [{"coverage": {"supported": 1}} for _ in range(7)]
        thresholds = {"max_mae_g": 0.5, "max_absolute_bias_g": 0.3,
                      "required_fall_dates_with_any_supported_row": 7, "min_supported_fall_fraction": 0.8}
        self.assertTrue(all(check["passed"] for check in run.gate(challenge, folds, thresholds)))
        baseline["date_balanced_mae"] = 0.5000000000005
        folds[0]["coverage"]["supported"] = 0
        self.assertEqual([check["passed"] for check in run.gate(challenge, folds, thresholds)],
                         [True, True, True, True, False, False])


if __name__ == "__main__":
    unittest.main()
