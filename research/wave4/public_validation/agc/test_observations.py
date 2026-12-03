import os
import shutil
import tempfile
import unittest
from pathlib import Path

from research.wave4.public_validation.agc.observations import (
    COMPARTMENTS,
    QUALITY_DATES,
    excel_date,
    extract,
    parse_quality,
)
from research.wave4.public_validation.custody import file_identity, read_json


REFERENCE = {"path": "Reference/TomQuality.csv", "analysis_role": "reserved_reference"}
REFERENCE_HEADER = b"%time,\tFlavour, \tTSS,\tAcid,\t%Juice,\tBite,\tWeight\tDMC_fruit"


def example_table(header=REFERENCE_HEADER, *, dates=QUALITY_DATES):
    rows = [header]
    for index, day in enumerate(dates):
        dry_matter = b"nan" if index < 2 else b"9.59"
        rows.append(f"{day},\t76,\t8.7,\t15.8,\t55,\t284,\t7.47,\t".encode() + dry_matter)
    return b"\r\n".join(rows) + b"\r\n"


class ObservationSchemaTests(unittest.TestCase):
    def test_reference_tab_merge_and_positional_fields(self):
        observations = parse_quality(example_table(), "Reference", REFERENCE)
        first, second, third = observations[:3]
        self.assertIsNone(first["values"]["dry_matter_content_pct"])
        self.assertIsNone(second["values"]["dry_matter_content_pct"])
        self.assertEqual(third["values"]["mean_fruit_fresh_weight_g"], 7.47)
        self.assertEqual(third["values"]["dry_matter_content_pct"], 9.59)
        self.assertEqual(third["values"]["tss_brix"], 8.7)
        self.assertEqual(third["values"]["bite_force"], 284)
        self.assertEqual(third["management_group"], "Reference")
        self.assertEqual(third["source_line"], 4)
        self.assertEqual(third["id"], "Reference/2020-03-18")

    def test_date_basis_and_final_interval(self):
        self.assertEqual(excel_date(43880), "2020-02-19")
        self.assertEqual(excel_date(43964), "2020-05-13")
        self.assertEqual(excel_date(43980), "2020-05-29")
        self.assertEqual(excel_date(43510), "2019-02-14")
        with self.assertRaises(ValueError):
            excel_date(43908.25)

    def test_rejects_changed_header_and_truncated_record(self):
        with self.assertRaisesRegex(ValueError, "unexpected columns"):
            parse_quality(example_table(REFERENCE_HEADER.replace(b"Weight\t", b"Weight,")),
                          "Reference", REFERENCE)
        with self.assertRaisesRegex(ValueError, "expected 8 fields"):
            parse_quality(example_table().replace(b"7.47,\t9.59", b"7.47"), "Reference", REFERENCE)

    def test_rejects_duplicate_date_and_unexpected_missingness(self):
        with self.assertRaisesRegex(ValueError, "quality dates differ"):
            parse_quality(example_table(dates=QUALITY_DATES[:-1] + (43964,)), "Reference", REFERENCE)
        with self.assertRaisesRegex(ValueError, "unexpected dry matter availability"):
            parse_quality(example_table().replace(b"9.59", b"NaN", 1), "Reference", REFERENCE)
        with self.assertRaisesRegex(ValueError, "non-finite"):
            parse_quality(example_table().replace(b"7.47", b"NaN", 1), "Reference", REFERENCE)

    def test_rejects_tampered_archive_before_launching_extractor(self):
        with tempfile.TemporaryDirectory() as workdir:
            path = Path(workdir)
            archive = path / "bad.7z"
            archive.write_bytes(b"not the frozen archive")
            with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
                extract(archive, path / "result", seven_zip="nonexistent-7z")
            self.assertFalse((path / "result").exists())

    @unittest.skipUnless(os.environ.get("CROPSIM_AGC_TEST_ARCHIVE"), "set CROPSIM_AGC_TEST_ARCHIVE for archive replay")
    def test_actual_archive_reproducibility(self):
        archive = Path(os.environ["CROPSIM_AGC_TEST_ARCHIVE"])
        seven_zip = os.environ.get("CROPSIM_AGC_TEST_7Z") or shutil.which("7z") or "7z"
        with tempfile.TemporaryDirectory() as workdir:
            first = Path(workdir) / "first"
            second = Path(workdir) / "second"
            extract(archive, first, seven_zip=seven_zip)
            extract(archive, second, seven_zip=seven_zip)
            for name in ("observations.json", "data_manifest.json"):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            data = read_json(first / "observations.json")
            manifest = read_json(first / "data_manifest.json")
            self.assertEqual(manifest["observations"], {
                "path": "observations.json", **file_identity(first / "observations.json"),
            })
            rows = data["rows"]
            self.assertEqual(len({row["id"] for row in rows}), 48)
            self.assertEqual(data["summary"]["n_rows_by_group"], dict.fromkeys(COMPARTMENTS, 8))
            self.assertEqual(data["summary"]["n_missing_by_field"]["dry_matter_content_pct"], 12)
            self.assertEqual({row["analysis_role"] for row in rows if row["compartment"] == "TheAutomators"},
                             {"prior_external_validation"})
            context = data["reference_context"]
            self.assertEqual(context["source_date_anomaly"]["excel_day"], 43510)
            self.assertEqual(len(context["quality_dates_with_harvest_rows"]), 8)
            self.assertEqual(context["harvest_denom_available"], 7)
            self.assertIsNone(context["quality_dates_with_harvest_rows"][0]["class_A_fruit_count"])


if __name__ == "__main__":
    unittest.main()
