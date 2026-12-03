import math
import os
import tempfile
import unittest
from pathlib import Path

from research.wave4.public_validation.agc.observations import ROOT
from research.wave4.public_validation.agc.score import (
    EXAMPLE,
    error_metrics,
    evaluate,
    reference_values,
)
from research.wave4.public_validation.custody import read_json


class TransferTests(unittest.TestCase):
    def test_equal_weight_error_metrics_and_sign(self):
        metrics = error_metrics(3, [("first", 1), ("second", 3), ("third", 7)])
        self.assertAlmostEqual(metrics["bias"], -2 / 3)
        self.assertAlmostEqual(metrics["MAE"], 2)
        self.assertAlmostEqual(metrics["RMSE"], math.sqrt(20 / 3))
        self.assertAlmostEqual(metrics["maximum absolute error"], 4)

    def test_reference_only_and_exact_dates_required(self):
        contract = {
            "roles": {"evaluation_compartment": "Reference", "calibration": []},
            "dmc": {"expected_excel": [43908], "pass_if": {"n_dates": 1}},
        }
        reference = {
            "id": "Reference/2020-03-18", "compartment": "Reference", "excel_day": 43908,
            "management_group": "Reference", "analysis_role": "reserved_reference",
            "values": {"dry_matter_content_pct": 12.0},
        }
        unavailable = {**reference, "excel_day": 43880, "values": {"dry_matter_content_pct": None}}
        excluded = {**reference, "compartment": "TheAutomators", "id": "TheAutomators/2020-03-18"}
        self.assertEqual(reference_values({"rows": [excluded, unavailable, reference]}, contract),
                         [("Reference/2020-03-18", 12)])
        with self.assertRaisesRegex(ValueError, "cohort is incomplete"):
            reference_values({"rows": [excluded, unavailable]}, contract)
        with self.assertRaisesRegex(ValueError, "unexpected dates"):
            reference_values({"rows": [reference, reference]}, contract)

    @unittest.skipUnless(os.environ.get("CROPSIM_AGC_TEST_NATIVE_RUN"), "set CROPSIM_AGC_TEST_NATIVE_RUN for native replay")
    def test_checked_result_replays_verified_bundle(self):
        native_run = Path(os.environ["CROPSIM_AGC_TEST_NATIVE_RUN"])
        repo = Path(os.environ.get("CROPSIM_AGC_TEST_REPO", ROOT)).resolve()
        committed = ROOT / EXAMPLE / "result.json"
        with tempfile.TemporaryDirectory() as workdir:
            output = Path(workdir) / "result.json"
            evaluate(repo, native_run, output)
            self.assertEqual(output.read_bytes(), committed.read_bytes())
            result = read_json(output)
            self.assertEqual(result["verdict"], "fail")
            self.assertEqual(len(result["residuals"]), 6)
            self.assertEqual({row["predicted"] for row in result["residuals"]}, {5.6})
            self.assertTrue(all(row["residual"] < 0 for row in result["residuals"]))


if __name__ == "__main__":
    unittest.main()
