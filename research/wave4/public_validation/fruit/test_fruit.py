import os
from pathlib import Path
import tempfile
import unittest
from decimal import Decimal

from .extract import extract, observation_fields
from .score import DIAMETER_ID, diameter_mm, limits, profile, verify_native


class ObservationRules(unittest.TestCase):
    def test_numeric_fields_preserve_decimal_and_reject_bad_pairs(self):
        complete = {"F": Decimal("46"), "G": Decimal("52.7"), "H": Decimal("3.17")}
        fields, issues = observation_fields(complete)
        self.assertEqual(fields, {"diameter_mm": "46", "fresh_weight_g": "52.7", "dry_weight_g": "3.17"})
        self.assertEqual(issues, [])
        self.assertEqual(observation_fields({"F": Decimal("46"), "G": Decimal("52.7")})[1],
                         ["missing_dry_weight_g"])
        self.assertEqual(observation_fields(complete | {"H": Decimal("99")})[1],
                         ["dry_weight_above_fresh_weight"])
        self.assertEqual(observation_fields(complete | {"H": "3.17"})[1], ["invalid_dry_weight_g"])

    def test_archived_bytes_must_match(self):
        with tempfile.TemporaryDirectory() as temporary:
            file = Path(temporary) / "Mendeley_9hyv69sm82-1.zip"
            file.write_bytes(b"modified deposit")
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                extract(file)

    @unittest.skipUnless(os.environ.get("W4_FRUIT_ARCHIVE"), "retained Mendeley archive not supplied")
    def test_real_workbook_group_and_row_round_trip(self):
        result = extract(Path(os.environ["W4_FRUIT_ARCHIVE"]))
        self.assertEqual((result["count_complete"], result["count_excluded"]), (166, 263))
        observations = result["observations"]
        keys = [row["sample_id"] for row in observations]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sum(row["role"] == "holdout" for row in observations), 84)
        self.assertEqual(len({row["group"] for row in observations}), 14)
        record = next(row for row in observations if row["source_row"] == 29)
        self.assertEqual((record["sample_id"], record["diameter_mm"], record["fresh_weight_g"],
                          record["dry_weight_g"]), ("2020-06-29/DAA21/zone2/b/1", "46", "52.7", "3.17"))


class ScoringRules(unittest.TestCase):
    def test_diameter_unit_conversion_and_cap(self):
        self.assertEqual(diameter_mm(75), 52)
        self.assertEqual(diameter_mm(150), 52)
        self.assertAlmostEqual(diameter_mm(75 / 8), 26)

    def test_equal_date_weight_and_pooled_row_rmse(self):
        rows = [
            {"group": "date1", "zone": 1, "residual": 4},
            {"group": "date2", "zone": 1, "residual": -1},
            {"group": "date2", "zone": 2, "residual": -1},
            {"group": "date2", "zone": 2, "residual": -1},
        ]
        result = profile(rows)
        self.assertEqual(result["date_balanced_bias"], 1.5)
        self.assertEqual(result["date_balanced_mae"], 2.5)
        self.assertAlmostEqual(result["row_pooled_rmse"], (19 / 4) ** 0.5)
        self.assertEqual(result["leave_one_date_out"], {"bias": [-1, 4], "mae": [1, 4]})

    def test_domain_coverage_is_separate_and_thresholds_inclusive(self):
        contract = {"id": DIAMETER_ID, "mae_limit": 5, "absolute_bias_limit": 3,
                    "minimum_attainable_mass_fraction": .8}
        summary = {"date_balanced_mae": 5, "date_balanced_bias": -3}
        self.assertEqual([x["passed"] for x in limits(summary, contract, .8)], [True, True, True])
        self.assertEqual([x["passed"] for x in limits(summary, contract, .79)], [True, True, False])

    @unittest.skipUnless(os.environ.get("W4_FRUIT_WITNESS"), "retained native witness not supplied")
    def test_real_witness_has_parity_at_distinct_masses(self):
        evidence = verify_native(Path(os.environ["W4_FRUIT_WITNESS"]))
        self.assertEqual(set(evidence["variants"]), {"F", "B", "S"})
        for variant in evidence["variants"].values():
            self.assertLessEqual(variant["parity_error"], variant["parity_tolerance"])


if __name__ == "__main__":
    unittest.main()
