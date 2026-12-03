"""Contract, custody and replay checks for the offline Reference summary."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import __main__ as agc


HEADER = "%time,Flavour,TSS,Acid,%Juice,Bite,Weight\tDMC_fruit"
FIT_DATES = (43908, 43922, 43936, 43950, 43964, 43980)
GATE = {"required_dates": 6, "max_mae_pp": 1, "max_absolute_error_pp": 2}


def quality_data(dmc=("nan", "nan", "8", "6", "6", "5", "7", "9"), *, weight="excluded"):
    data = [HEADER]
    for day, value in zip(agc.QUALITY_DATES, dmc):
        data.append(f"{day},1,2,3,4,5,{weight},{value}")
    return ("\r\n".join(data) + "\r\n").encode("ascii")


def cli(archive, output, revision, seven_zip):
    return subprocess.run(
        [sys.executable, "-m", "research.wave4.model_correction.agc",
         "--archive", str(archive), "--out", str(output), "--code-revision", revision,
         "--seven-zip", seven_zip],
        capture_output=True, check=False, cwd=agc.ROOT, timeout=60,
    )


class ReferenceTests(unittest.TestCase):
    def test_exact_locators_and_excluded_weight(self):
        tested, missing = agc.parse_reference(quality_data(), FIT_DATES)
        locators = [row for row, _ in tested]
        self.assertEqual([row["source_line"] for row in locators], list(range(4, 10)))
        self.assertEqual([row["excel_day"] for row in missing], [43880, 43894])
        self.assertEqual(locators[0]["observed_on"], "2020-03-18")
        self.assertEqual(locators[-1]["observed_on"], "2020-05-29")
        self.assertTrue(all(row["source_member"] == agc.MEMBER
                            and row["source_field_one_based"] == 8 for row in locators))
        self.assertEqual((tested, missing), agc.parse_reference(quality_data(weight="900"), FIT_DATES))

    def test_malformed_header_row_and_dates(self):
        raw = quality_data()
        for invalid in (
            raw.replace(b"Weight\tDMC_fruit", b"Weight,DMC_fruit"),
            raw.replace(b",excluded,8", b",8"),
            raw.replace(b"43922", b"43908"),
            raw.replace(b"43950", b"43951"),
            raw + raw.splitlines()[-1] + b"\n",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    agc.parse_reference(invalid, FIT_DATES)
        with self.assertRaisesRegex(ValueError, "fit dates differ"):
            agc.parse_reference(raw, FIT_DATES[:-1])

    def test_malformed_dmc_and_missing_pattern(self):
        for invalid in ("nan", "inf", "101", "0", "-1", "bad", ""):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, r"TomQuality.csv:4:"):
                    agc.parse_reference(quality_data(("nan", "nan", invalid, "6", "6", "5", "7", "9")),
                                        FIT_DATES)
        with self.assertRaisesRegex(ValueError, "expected missing DMC"):
            agc.parse_reference(quality_data(("9", "nan", "8", "6", "6", "5", "7", "9")), FIT_DATES)

    def test_exact_split_membership_parameters_and_scores(self):
        tested, _ = agc.parse_reference(quality_data(), FIT_DATES)
        manifest, scores, residuals = agc.assess(tested, GATE)
        self.assertEqual(manifest["all_date_fit"]["splits"][0]["prediction_pct_fw"], 6.5)
        self.assertEqual([row["prediction_pct_fw"] for row in manifest["leave_one_date_out"]["splits"]],
                         [6, 7, 7, 7, 6, 6])
        pairs = manifest["adjacent_pair_deletion"]["splits"]
        self.assertEqual([row["score_excel_days"] for row in pairs],
                         [(43908, 43922), (43936, 43950), (43964, 43980)])
        self.assertEqual([row["prediction_pct_fw"] for row in pairs], [6.5, 7.5, 6])
        for split in manifest["leave_one_date_out"]["splits"] + pairs:
            self.assertFalse(set(split["fit_excel_days"]) & set(split["score_excel_days"]))
            self.assertEqual(set(split["fit_excel_days"]) | set(split["score_excel_days"]), set(FIT_DATES))
        self.assertEqual(len(residuals), 36)
        self.assertEqual(scores["all_date_fit"]["max_absolute_error_pp"], 2.5)
        self.assertEqual(scores["all_date_fit"]["mae_pp"], 7 / 6)
        self.assertAlmostEqual(scores["leave_one_date_out"]["bias_pp"], -1 / 3)
        self.assertEqual(scores["leave_one_date_out"]["mae_pp"], 10 / 6)
        self.assertEqual(scores["adjacent_pair_deletion"]["mae_pp"], 10 / 6)
        self.assertFalse(scores["all_date_fit"]["passes_thresholds"])
        self.assertEqual(scores["baseline_5_6"]["bias_pp"], -37 / 30)
        with self.assertRaisesRegex(ValueError, "six unique"):
            agc.assess(tested[:-1] + tested[:1], GATE)

    def test_inclusive_thresholds_use_percentage_points(self):
        tested, _ = agc.parse_reference(quality_data(("nan", "nan", "6", "6", "8", "8", "8", "10")),
                                        FIT_DATES)
        _, scores, _ = agc.assess(tested, GATE)
        self.assertEqual(scores["all_date_fit"]["mae_pp"], 1)
        self.assertEqual(scores["all_date_fit"]["max_absolute_error_pp"], 2)
        self.assertTrue(scores["all_date_fit"]["passes_thresholds"])


class CustodyTests(unittest.TestCase):
    def test_wrong_archive_or_publisher_hash_stops_before_extraction(self):
        inputs = agc.checked_json(agc.INPUTS)
        member = inputs["quality_tables"]["Reference"]
        data = b"fixture"
        pin = {
            "path": inputs["archive"]["path"], "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data), "publisher_md5": "0" * 32,
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "wrong.7z"
            archive.write_bytes(data)
            with patch.object(agc.subprocess, "run") as child:
                with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                    agc.read_member(archive, inputs["archive"], member, "unused")
                with self.assertRaisesRegex(ValueError, "publisher MD5"):
                    agc.read_member(archive, pin, member, "unused")
                child.assert_not_called()

    def test_changed_contract_and_malformed_code_pin_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = root / agc.CONTRACT["path"]
            contract.parent.mkdir(parents=True)
            contract.write_bytes((agc.ROOT / agc.CONTRACT["path"]).read_bytes()[:-1] + b" ")
            with patch.object(agc, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                    agc.checked_json(agc.CONTRACT)
        with self.assertRaisesRegex(ValueError, "full lowercase"):
            agc.code_identity("HEAD")


@unittest.skipUnless(os.environ.get("CROPSIM_AGC_TEST_ARCHIVE")
                     and os.environ.get("CROPSIM_AGC_TEST_CODE_REVISION"),
                     "retained archive and frozen code revision required for CLI replay")
class ReplayTests(unittest.TestCase):
    def test_end_to_end_determinism_and_error_exit(self):
        archive = Path(os.environ["CROPSIM_AGC_TEST_ARCHIVE"])
        revision = os.environ["CROPSIM_AGC_TEST_CODE_REVISION"]
        seven_zip = os.environ.get("CROPSIM_AGC_TEST_7Z", "7z")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            caches = []
            for name in ("first", "second"):
                output = root / name
                result = cli(archive, output, revision, seven_zip)
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
                caches.append((output / "result.json").read_bytes())
            self.assertEqual(*caches)
            saved = agc.ROOT / "examples/research/model_correction/agc/result.json"
            if saved.exists():
                self.assertEqual(caches[0], saved.read_bytes())
            receipt = json.loads(caches[0])
            self.assertEqual(receipt["calibration_manifest"]["code"]["revision"], revision)
            self.assertEqual(receipt["source"]["cohort"]["crop_key"], "bleiswijk-2019-2020/Reference")
            self.assertFalse(receipt["native_admission"])
            self.assertFalse(receipt["prospective_eligible"])
            self.assertEqual(len(receipt["residuals"]), 36)

            wrong_archive = root / "changed.7z"
            wrong_archive.write_bytes(archive.read_bytes()[:-1])
            for bad_archive, bad_revision, bad_extractor in (
                (wrong_archive, revision, seven_zip),
                (archive, agc.ADMISSION_BASE, seven_zip),
                (archive, revision, str(root / "absent-7z")),
            ):
                failed = cli(bad_archive, root / "failure", bad_revision, bad_extractor)
                self.assertEqual(failed.returncode, 2, failed.stderr.decode(errors="replace"))
                self.assertIn(b"AGC assessment failed", failed.stderr)
                self.assertFalse((root / "failure").exists())
            duplicate = cli(archive, root / "first", revision, seven_zip)
            self.assertEqual(duplicate.returncode, 2, duplicate.stderr.decode(errors="replace"))
            self.assertEqual((root / "first/result.json").read_bytes(), caches[0])


if __name__ == "__main__":
    unittest.main()
