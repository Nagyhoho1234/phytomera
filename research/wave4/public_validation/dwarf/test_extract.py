import json
import os
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

from research.wave4.public_validation.dwarf import extract as dwarf


class SourcePrimitives(unittest.TestCase):
    def test_calendar_spellings_use_source_year(self):
        for value in ("1-mrt", "1-03-22", "1-3-2022", "2022-03-01"):
            self.assertEqual(dwarf.source_date(value, 2022), date(2022, 3, 1))
        self.assertEqual(dwarf.source_date("3-May-2021", 2021), date(2021, 5, 3))
        with self.assertRaises(ValueError):
            dwarf.source_date("1-3-2021", 2022)

    def test_dry_matter_encodings(self):
        self.assertEqual(dwarf.fraction("9.1%"), dwarf.number("0.091"))
        self.assertEqual(dwarf.fraction("0.091"), dwarf.number("0.091"))
        self.assertIsNone(dwarf.fraction("NA"))

    def test_custody_rejects_changed_byte_and_wrong_length(self):
        expected = {"size_bytes": 1, "sha256": "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"}
        self.assertEqual(dwarf.checked(b"x", expected, "fixture"), b"x")
        for tampered in (b"y", b"xx"):
            with self.assertRaisesRegex(ValueError, "Pinned bytes changed"):
                dwarf.checked(tampered, expected, "fixture")

    def test_preserves_named_columns_and_source_lines(self):
        spec = {"raw_header": ["id", "DW (g)", ""], "blank_rows": 2,
                "header_row_lines": [2, 4], "expected_data_rows": 1}
        source = b";;\r\nid;DW (g);\r\n1;NA;\r\nid;DW (g);\r\n;;\r\n"
        self.assertEqual(dwarf.csv_rows("fixture", spec, source),
                         [{"source_line": 3, "raw": {"id": "1", "DW (g)": "NA"}}])
        with self.assertRaisesRegex(ValueError, "Unexpected field layout"):
            dwarf.csv_rows("fixture", spec, source.replace(b"1;NA;", b"1;NA;5"))


@unittest.skipUnless(os.environ.get("CROPSIM_DWARF_SOURCE_DIR"), "4TU retained archive path required")
class ActualArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads((dwarf.EXAMPLES / "source_manifest.json").read_text(encoding="utf-8"))
        cls.audit, cls.tables, cls.daily = dwarf.extract(Path(os.environ["CROPSIM_DWARF_SOURCE_DIR"]), manifest,
                                                        os.environ.get("CROPSIM_DWARF_ARCHIVE_TOOL", "tar"))

    def test_exact_frozen_archive_audit(self):
        frozen = json.loads((dwarf.EXAMPLES / "source_audit.json").read_text(encoding="utf-8"))
        self.assertEqual(self.audit, frozen)
        counts = self.audit["counts"]
        self.assertEqual((counts["csv_members"], counts["unique_climate_bytes"], counts["crop_rows"],
                          counts["post_seedling_rows"], counts["post_seedling_cohorts"], counts["production_rows"]),
                         (42, 7, 465, 300, 50, 200))

    def test_seedling_copies_cannot_enter_source_holdout(self):
        seeds = [row for folder in self.tables.values() for row in folder["crop"] if row["stage"] == "I"]
        self.assertEqual({row["endpoint_role"] for row in seeds}, {"initialization_only"})
        self.assertEqual((len(seeds), len({row["seedling_exact_match_group"] for row in seeds})), (165, 82))
        self.assertEqual(sum(len(group["source_roles"]) == 2 for group in self.audit["seedling_groups"]), 36)

    def test_total_discrepancies_and_extra_header_are_visible(self):
        audit = self.audit["dry_component_audit"]
        self.assertEqual(audit["complete_five_component_and_total_rows"], 282)
        rows = audit["differences_over_0_6_g"]
        counts = Counter(row["row"].split("/")[0] for row in rows)
        self.assertEqual(counts, {"Dataset1a_Red": 6, "Dataset1_Orange": 6, "Dataset1_Red": 12, "Dataset2_Red": 1})
        maximum = max(rows, key=lambda row: abs(dwarf.number(row["published_minus_components_g"])))
        self.assertEqual((maximum["published_minus_components_g"], maximum["date"]), ("-14.95", "2022-07-05"))
        first = self.tables["Dataset3a_Orange"]["crop"][0]["raw"]
        self.assertEqual((first["Cum PAR (mol/plant)"], first[dwarf.LEAF_AREA]), ("1.4", "3.48"))

    def test_coverage_distinguishes_temperature_only_and_entire_climate(self):
        trials = self.audit["trial_audits"]
        self.assertEqual(sum(cohort["stage"] == "V" and not cohort["coverage"]["date_inside_timestamp_span"]
                             for trial in trials.values() for cohort in trial["crop_cohorts"]), 14)
        self.assertFalse(any(trial["climate"]["missing_hours_in_span"] for trial in trials.values()))
        self.assertEqual(trials["Dataset3a_Red"]["climate"]["missing_fields"], {"CO2air (ppm)": 21})
        self.assertEqual(self.daily["Dataset1_Red"][-1]["temperature_hours"], 1)


if __name__ == "__main__":
    unittest.main()
