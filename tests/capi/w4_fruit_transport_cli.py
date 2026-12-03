"""Exercise the isolated A2-012 research CLI and independently audit its ledgers."""

import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


EXE = Path(sys.argv.pop(1)).resolve()
FIXTURE = Path(sys.argv.pop(1)).resolve() / "partial-two-days.json"
CONTROL_BYTES = FIXTURE.read_bytes()
CONTROL = json.loads(CONTROL_BYTES)
CARBON = "retained_carbohydrate_origin_carbon_umol_c"
EXPERIMENT = "a2-012/conditional-fruit-transport/1"


def encoded(payload):
    return (json.dumps(payload, allow_nan=False, indent=2) + "\n").encode("utf-8")


def change_series(owner, key, time_values):
    owner[key]["knots"] = [{"minute": minute, "value": value} for minute, value in time_values]


class FruitCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="cropsim-fruit-")
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name) / "gy\u00fcm\u00f6lcs \u6d4b\u8bd5"
        self.directory.mkdir()
        self.source = self.directory / "k\u00e9r\u00e9s with spaces.json"
        self.output = self.directory / "eredm\u00e9ny with spaces.json"

    def invoke(self, contents, output=None):
        self.source.write_bytes(contents)
        return subprocess.run(
            [str(EXE), "research", "fruit-transport", "--input", str(self.source),
             "--output", str(output if output is not None else self.output)],
            cwd=self.directory, capture_output=True, encoding="utf-8", errors="replace", timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def accepted(self, contents):
        result = self.invoke(contents)
        self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        payload = json.loads(self.output.read_bytes())
        self.assertEqual(payload["experiment_id"], EXPERIMENT)
        self.assertEqual(payload["input_sha256"], hashlib.sha256(contents).hexdigest())
        return payload

    def close(self, actual, expected, *, absolute=2e-13, relative=2e-11):
        self.assertTrue(math.isfinite(actual) and abs(actual - expected) <= absolute + relative * abs(expected),
                        (actual, expected))

    def check_balance(self, opening, closing, transfers, residual):
        for field in ("water_g", CARBON):
            self.assertGreaterEqual(closing[field], 0)
        water_terms = [opening["water_g"], transfers["phloem_water_g"], transfers["xylem_water_g"],
                       -transfers["evaporated_water_g"], transfers["respiratory_water_g"]]
        carbon_terms = [opening[CARBON], transfers["imported_carbon_umol_c"],
                        -transfers["maintenance_carbon_umol_c"], -transfers["growth_carbon_umol_c"]]
        for key, terms in (("water_g", water_terms), (CARBON, carbon_terms)):
            expected = math.fsum(terms)
            limit = 1e-10 * (1 + math.fsum(map(abs, terms)))
            self.close(closing[key], expected, absolute=limit, relative=0)
            self.close(residual[key], closing[key] - expected, absolute=limit, relative=0)
        self.close(transfers["raw_advection_sucrose_g"],
                   transfers["accepted_advection_sucrose_g"] + transfers["rejected_advection_sucrose_g"])
        imported = (12e6 / 342.3) * math.fsum([transfers["accepted_advection_sucrose_g"],
                                             transfers["diffused_sucrose_g"]])
        imported += 6 * math.fsum([transfers["active_glucose_umol"], transfers["active_fructose_umol"]])
        self.close(transfers["imported_carbon_umol_c"], imported)

    def test_partial_days_distinguish_all_transfers_and_right_limit(self):
        diagnosis = self.accepted(CONTROL_BYTES)
        records = diagnosis["records"]
        self.assertEqual([row["minute"] for row in records], [1439, 1440, 1441])
        self.assertEqual([row["exchange"]["advection_capped"] for row in records], [True, True, False])
        self.assertEqual([row["exchange"]["diffusion_open"] for row in records], [False, False, True])
        self.assertFalse(records[-1]["exchange"]["phloem_open"])
        self.assertFalse(records[-1]["exchange"]["xylem_open"])
        self.assertEqual(records[-1]["exchange"]["per_minute"]["respiratory_water_g"], .1)
        self.close(records[-1]["activity_hours"], 1441 / 60)
        self.close(records[-1]["degree_days"], 1441 / 80)
        days = diagnosis["daily_and_partial_balances"]
        self.assertEqual([(day["start_minute"], day["end_minute"]) for day in days], [(1439, 1440), (1440, 1441)])
        whole = diagnosis["whole_window"]
        self.assertEqual((whole["start_minute"], whole["end_minute"]), (1439, 1441))
        expected = {
            "xylem_water_g": .00007568253,
            "phloem_water_g": .0003440115,
            "evaporated_water_g": .00000384,
            "respiratory_water_g": .000004,
            "accepted_advection_sucrose_g": .000010696875,
            "diffused_sucrose_g": 2.934e-10,
            "active_sucrose_equivalent_umol": 0,
            "active_glucose_umol": 0,
            "active_fructose_umol": 0,
            "imported_carbon_umol_c": .3750102857142857,
            "maintenance_carbon_umol_c": 2.5,
            "growth_carbon_umol_c": .5,
        }
        for field, value in expected.items():
            with self.subTest(field=field):
                self.close(whole["transfers"][field], value)
        self.assertGreater(whole["transfers"]["raw_advection_sucrose_g"],
                           whole["transfers"]["uncorrected_advection_sucrose_g"])
        self.assertGreater(whole["transfers"]["rejected_advection_sucrose_g"], 0)
        self.close(records[1]["inventory"]["water_g"], .420335835224)
        self.close(records[1]["inventory"][CARBON], 26.05)
        self.close(whole["closing"]["water_g"], .42041985403)
        self.close(whole["closing"][CARBON], 24.375010285714286)
        self.assertEqual(whole["closing"], records[-1]["inventory"])
        for day in [*days, whole]:
            self.check_balance(day["opening"], day["closing"], day["transfers"], day["residual"])
        for record in records:
            self.check_balance(whole["opening"], record["inventory"], record["cumulative"], record["residual"])
        for field, value in whole["transfers"].items():
            self.close(math.fsum(day["transfers"][field] for day in days), value)

    def test_hash_uses_exact_input_bytes_and_repeat_is_byte_stable(self):
        self.output.write_bytes(b"old result")
        data = self.accepted(CONTROL_BYTES)
        first = self.output.read_bytes()
        self.accepted(CONTROL_BYTES)
        self.assertEqual(first, self.output.read_bytes())
        variant = self.accepted(CONTROL_BYTES + b"\n \n")
        self.assertNotEqual(data["input_sha256"], variant["input_sha256"])
        for key in ("records", "daily_and_partial_balances", "whole_window"):
            self.assertEqual(data[key], variant[key])
        self.assertEqual({path.name for path in self.directory.iterdir()}, {self.source.name, self.output.name})

    def rejected(self, contents, status):
        sentinel = b"previous successful output\n"
        self.output.write_bytes(sentinel)
        result = self.invoke(contents)
        self.assertEqual(result.returncode, status, (result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        self.assertEqual(self.output.read_bytes(), sentinel)
        self.assertEqual({path.name for path in self.directory.iterdir()}, {self.source.name, self.output.name})
        return result.stderr.lower()

    def test_strict_json_rejects_duplicate_unknown_and_corrupt_fields(self):
        attempts = [
            CONTROL_BYTES.replace(b'"start_minute": 1439,', b'"start_minute": 1439, "start_minute": 1439,'),
            CONTROL_BYTES.replace(b'"value": 21', b'"value": 21, "value": 21', 1),
            CONTROL_BYTES.replace(b'"water_g": 0.42', b'"water_g": 1e309'),
            CONTROL_BYTES.replace(b'"water_g": 0.42', b'"water_g": "0.42"'),
            CONTROL_BYTES.replace(b'"end_minute": 1441', b'"end_minute": 1441.25'),
            CONTROL_BYTES.replace(b'"end_minute": 1441', b'"end_minute": 1441, "undocumented_field": 0'),
            CONTROL_BYTES.replace(b'"unit": "degC"', b'"unit": "K"'),
            CONTROL_BYTES.replace(b'"minute": 0,', b'"minute": 1,', 1),
            CONTROL_BYTES.replace(b'"minute": 1440.25,', b'"minute": 1439,', 1),
            CONTROL_BYTES.replace(b'"forcing_id": "synthetic-piecewise-constant"', b'"forcing_id": "s2-sine21"'),
            CONTROL_BYTES.replace(b'"provenance": "[D] Controlled opening inventories"', b'"provenance": ""'),
            CONTROL_BYTES[:-5],
            CONTROL_BYTES.replace(b'Controlled opening inventories', b'\xff'),
            CONTROL_BYTES + b"\x00",
        ]
        for i, contents in enumerate(attempts):
            with self.subTest(case=i):
                self.assertNotEqual(contents, CONTROL_BYTES)
                self.rejected(contents, 2)

    def test_late_physical_rejection_is_atomic(self):
        bad = copy.deepcopy(CONTROL)
        change_series(bad["tissue"], "maintenance_umol_c_per_min", [(1439, 1), (1440.125, 80), (1441, 80)])
        error = self.rejected(encoded(bad), 4)
        self.assertIn("carbon", error)
        self.assertIn("1440", error)

        bad = copy.deepcopy(CONTROL)
        change_series(bad["tissue"], "prescribed_fresh_mass_g", [(1439, 1), (1440.25, .4), (1441, 1)])
        error = self.rejected(encoded(bad), 4)
        self.assertIn("1440", error)

    def test_sub_ulp_respiratory_water_at_full_capacity_is_rejected_atomically(self):
        full = copy.deepcopy(CONTROL)
        full["start_minute"] = 0
        full["end_minute"] = 1
        full["opening"].update({"water_g": 1, CARBON: 0})
        climate = {"temperature_c": 21, "sap_sucrose_mass_fraction": .08, "xylem_potential_mpa": 0,
                   "ambient_relative_humidity": .99, "saturation_vapour_pressure_pa": 1000}
        tissue = {"prescribed_fresh_mass_g": 1, "skin_area_cm2": 1, "fruit_turgor_mpa": 0,
                  "fruit_osmotic_mpa": 0, "phloem_osmotic_mpa": 0, "receiving_sucrose_mass_fraction": .08,
                  "maintenance_umol_c_per_min": 0, "growth_umol_c_per_min": 0, "respiratory_water_g_per_min": 0}
        for owner, values in ((full["climate"], climate), (full["tissue"], tissue)):
            for name, value in values.items():
                change_series(owner, name, [(0, value), (1, value)])
        exact_touch = self.accepted(encoded(full))["whole_window"]
        self.assertEqual(exact_touch["closing"]["water_g"], 1)
        self.assertEqual(exact_touch["transfers"]["respiratory_water_g"], 0)
        increment = math.ldexp(1.0, -54)
        change_series(full["tissue"], "respiratory_water_g_per_min", [(0, increment), (1, increment)])
        self.rejected(encoded(full), 4)

        fresh_mass = math.nextafter(1.0, 2.0)
        change_series(full["tissue"], "prescribed_fresh_mass_g", [(0, fresh_mass), (1, fresh_mass)])
        feasible = self.accepted(encoded(full))["whole_window"]
        self.assertEqual(feasible["transfers"]["respiratory_water_g"], increment)

        full["end_minute"] = 3
        full["opening"]["water_g"] = .5
        for owner in (full["climate"], full["tissue"]):
            for series in owner.values():
                series["knots"][-1]["minute"] = 3
        change_series(full["tissue"], "prescribed_fresh_mass_g", [(0, 1), (3, 1)])
        last_rate = .5 - increment
        change_series(full["tissue"], "respiratory_water_g_per_min", [(0, increment), (1, 0), (2, last_rate), (3, 0)])
        exact_touch = self.accepted(encoded(full))["whole_window"]
        self.assertEqual(exact_touch["closing"]["water_g"], 1)
        full["tissue"]["respiratory_water_g_per_min"]["knots"][1]["value"] = math.ldexp(1.0, -110)
        self.rejected(encoded(full), 4)

    def test_output_path_failure_leaves_existing_directory_and_no_stage(self):
        self.output.mkdir()
        sentinel = self.output / "existing.txt"
        sentinel.write_bytes(b"keep")
        result = self.invoke(CONTROL_BYTES)
        self.assertEqual(result.returncode, 3, (result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        self.assertEqual(sentinel.read_bytes(), b"keep")
        self.assertEqual(list(self.output.iterdir()), [sentinel])
        self.assertEqual({path.name for path in self.directory.iterdir()}, {self.source.name, self.output.name})


if __name__ == "__main__":
    unittest.main()
