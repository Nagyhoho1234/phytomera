from collections import Counter
import copy
from decimal import Decimal
import os
from pathlib import Path
import tempfile
import unittest

from research.wave4.public_validation.custody import read_json, file_identity

from .evaluate import CONTRACT_BYTES, CONTRACT_SHA256, score
from .source import CONTRACT, extract, extract_rows
from .witness import EXAMPLES, check_native


class LeafAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = read_json(CONTRACT)
        cls.observations = read_json(EXAMPLES / "observations.json")["evaluation_rows"]

    def _table(self):
        rows = {1: dict(zip("ABCDEFGH", self.contract["columns"]))}
        for item in self.observations:
            rows[item["source_row"]] = dict(zip("ABCDEFGH", (
                Decimal(item["dap"]), item["plant"], item["leaf"], Decimal(item["fresh_weight_g"]),
                Decimal(item["dry_weight_g"]), Decimal(item["fresh_weight_percent_as_reported"]),
                Decimal(item["dry_weight_percent_as_reported"]), Decimal(item["area_m2"]),
            )))
        return rows

    def test_exact_row_mapping_and_percent_columns(self):
        actual = extract_rows(self._table(), self.contract)
        self.assertEqual(actual, self.observations)
        self.assertEqual(actual[0]["sample_id"], "DAP46/Extra1/a")
        self.assertEqual(Decimal(actual[0]["dry_weight_g"]), Decimal("0.08"))
        self.assertEqual(Decimal(actual[0]["dry_weight_percent_as_reported"]), Decimal("3.6040000000000001"))
        self.assertEqual(Counter(row["dap"] for row in actual), {46: 16, 57: 10, 71: 12, 85: 13})

    def test_altered_archive_or_row_is_rejected(self):
        for mutation, match in (
            ({"A": Decimal("46.5")}, "non-integral DAP"),
            ({"C": "b"}, "duplicate plant"),
            ({"E": Decimal("0")}, "finite positive"),
            ({"E": Decimal("50")}, "exceeds fresh weight"),
            ({"H": Decimal("NaN")}, "finite positive"),
        ):
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, match):
                rows = self._table()
                rows[2].update(mutation)
                extract_rows(rows, self.contract)
        with self.assertRaisesRegex(ValueError, "incomplete source row"):
            rows = self._table()
            del rows[2]["E"]
            extract_rows(rows, self.contract)
        with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
            with tempfile.TemporaryDirectory() as work:
                source = read_json(EXAMPLES / "observations.json")["archive"]
                archive = Path(work) / source["path"]
                archive.parent.mkdir(parents=True)
                archive.write_bytes(b"modified source")
                extract(Path(work), self.contract)

    def test_residuals_apply_g_to_mg_tissue_and_area_factors_in_order(self):
        slope = 0.00002172114
        rows, diagnostic = score(self.observations, slope, self.contract)
        self.assertEqual(len(rows), 612)
        robust = diagnostic["robust_case_id"]
        sample = next(row for row in rows if row["source_row"] == 2 and row["case_id"] == robust)
        observed = (0.014207 - 0.0000005) * 0.90
        predicted = slope * 1000 * (0.08 + 0.005) * 1.10 * 2 / 0.75
        self.assertAlmostEqual(sample["comparison_area_m2"], observed, delta=1e-14)
        self.assertAlmostEqual(sample["native_upper_area_m2"], predicted, delta=1e-14)
        self.assertAlmostEqual(sample["observed_minus_upper_m2"], observed - predicted, delta=1e-14)
        self.assertEqual(diagnostic["verdict"], "inconclusive")
        decision = diagnostic["cases"][-1]
        for scope, n in (("all_dates", 51), ("without_dap71", 39)):
            summary = decision[scope]
            self.assertEqual(summary["n_rows"], n)
            self.assertEqual(summary["n_exceed"], 9)
            self.assertEqual(summary["n_exceeding_plant_groups"], 3)
            self.assertEqual(summary["n_exceeding_dap"], 1)
            groups = summary["by_plant_dap"].values()
            expected = sum(group["mean_positive_excess_m2"] for group in groups) / len(groups)
            self.assertAlmostEqual(summary["equal_plant_group_mean_positive_excess_m2"], expected, delta=1e-14)

    def test_decision_requires_two_dates_without_ambiguous_dap71(self):
        rows = copy.deepcopy(self.observations)
        slope = self.contract["operator"]["reference_area_m2_per_mg"]
        ambiguous = next(row for row in rows if row["dap"] == 71)
        ambiguous["area_m2"] = "0.91"
        _, decision = score(rows, slope, self.contract)
        self.assertEqual(decision["cases"][-1]["all_dates"]["n_exceeding_dap"], 2)
        self.assertEqual(decision["verdict"], "inconclusive")
        verified = next(row for row in rows if row["dap"] == 57)
        verified["area_m2"] = "0.91"
        _, decision = score(rows, slope, self.contract)
        self.assertEqual(decision["verdict"], "fail")
        self.assertFalse(decision["empirical_predictive_pass"])

    def test_result_pins_contract_and_evidence_and_residual_direction(self):
        result = read_json(EXAMPLES / "result.json")
        self.assertEqual(file_identity(CONTRACT), {"sha256": CONTRACT_SHA256, "size_bytes": CONTRACT_BYTES})
        for item in result["artifacts"]:
            root = EXAMPLES.parents[3]
            self.assertEqual(file_identity(root / item["path"]), {
                "sha256": item["sha256"], "size_bytes": item["size_bytes"],
            })
        for row in result["residuals"]:
            self.assertAlmostEqual(row["residual"], row["predicted"] - row["observed"], delta=1e-14)

    @unittest.skipUnless(os.environ.get("CROPSIM_LEAF_LITERATURE_WORK"), "requires retained Mendeley source")
    def test_retained_archive_reproduces_observations(self):
        work = Path(os.environ["CROPSIM_LEAF_LITERATURE_WORK"])
        actual = extract(work, self.contract)
        expected = read_json(EXAMPLES / "observations.json")
        self.assertEqual(actual, expected)
        self.assertEqual(Counter(row["identity"] for row in actual["overlap_check_only"]),
                         {"suffix candidate and matching masses": 12, "exact key and masses": 39})

    @unittest.skipUnless(os.environ.get("CROPSIM_LEAF_NATIVE_OUT"), "requires retained native bundles")
    def test_retained_bundles_reproduce_active_native_sla_and_toolchain_parity(self):
        roots = Path(os.environ["CROPSIM_LEAF_BUILDS"])
        builds = {"msvc": roots / "install/msvc/Release/bin", "clang": roots / "build/clang/bin/Release"}
        native = Path(os.environ["CROPSIM_LEAF_NATIVE_OUT"])
        witness = check_native(native, builds, self.contract["operator"])
        self.assertEqual(witness, read_json(EXAMPLES / "native_readback.json"))
        for run in witness["runs"].values():
            readback = run["organ_readback"]
            self.assertEqual(readback["positive_foliage_records"], 10)
            self.assertEqual(readback["nonfoliar_zero_area_records"], 8)
            self.assertEqual(readback["distinct_positive_foliage_masses"], 5)
