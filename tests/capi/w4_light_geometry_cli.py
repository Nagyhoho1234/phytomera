"""Exercise optical scene input, replay through prescribed rows, and atomic CLI failures."""

import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXE = Path(sys.argv.pop(1)).resolve()
FIXTURES = Path(sys.argv.pop(1)).resolve()
BASE = json.loads((FIXTURES / "stacked-three-day.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((FIXTURES / "analytic-expected.json").read_text(encoding="utf-8"))["stacked"]


def prescribed_from(bundle):
    doc = copy.deepcopy(bundle["scenario"])
    doc["config"]["light_mode"] = "prescribed-absorbed"
    del doc["light_scene"]
    del doc["provenance"]["/light_scene"]
    leaves = copy.deepcopy(bundle["snapshots"][0]["source_leaves"])
    for leaf in leaves:
        del leaf["active"]
    doc["initial"]["source_leaves"] = leaves
    row_keys = ("leaf_id", "patch_id", "absorbed_par_umol_photons_m2_s")
    for forcing, resolved in zip(doc["days"], bundle["days"], strict=True):
        forcing["intervals"] = [
            {
                "start_hour": interval["start_hour"], "end_hour": interval["end_hour"],
                "patches": [{key: patch[key] for key in row_keys} for patch in interval["patches"]],
            }
            for interval in resolved["intervals"]
        ]
    return doc


class OpticalCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="cropsim_light_")
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "lev\u00e9l_\u6d4b\u8bd5"
        self.path.mkdir()
        self.scenario = self.save("scenario_\u00e1.json", BASE)

    def save(self, name, data):
        path = self.path / name
        path.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
        return path

    def invoke(self, source, *args):
        return subprocess.run(
            [str(EXE), "run", str(source), *map(str, args)], cwd=self.path,
            capture_output=True, encoding="utf-8", timeout=60, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def run_bundle(self, source, file_name, *args):
        output = self.path / file_name
        result = self.invoke(source, *args, "--hash-every-day", "--out", output)
        self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
        self.assertEqual(result.stderr, "")
        bundle = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(result.stdout), bundle["closing_state"])
        return output, bundle

    def assert_rejected(self, source, *args, status=2):
        result = self.invoke(source, *args)
        self.assertEqual(result.returncode, status, (result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        return result.stderr.lower()

    def test_geometry_checkpoint_all_splits_and_prescribed_crossover(self):
        whole, original = self.run_bundle(self.scenario, "geometry_\u7ed3\u679c.csrun")
        self.assertEqual(original["committed_day"], 3)
        self.assertEqual(original["scenario"]["config"]["light_mode"], "geometry-resolved-direct")
        self.assertEqual(original["scenario"]["light_scene"], BASE["light_scene"])
        info = original["light_geometry"]
        self.assertTrue(info["provider_version"])
        self.assertGreater(info["hit_resolution_m"], 0)
        self.assertEqual([(p["leaf_id"], p["facet_id"], p["patch_id"], p["child_path"]) for p in info["patches"]],
                         [(41, 7, 1, 0), (82, 5, 1, 0)])
        self.assertEqual([p["active_area_m2"] for p in info["patches"]], [1, 1])
        self.assertEqual(original["days"][0]["gross_ch2o_mg"], 0)
        self.assertEqual(original["days"][0]["total_allocation_ch2o_mg"], 3)
        self.assertTrue(math.isclose(original["days"][1]["gross_ch2o_mg"],
                                     float(EXPECTED["day_2_gross_ch2o_mg"]), rel_tol=2e-12))
        self.assertEqual(original["days"][2]["intervals"][0]["patches"], [])
        self.assertEqual(original["days"][2]["gross_ch2o_mg"], 0)
        for cut in range(4):
            with self.subTest(cut=cut):
                prefix, data = self.run_bundle(self.scenario, f"prefix-{cut}.csrun", "--days", cut)
                self.assertEqual(data["daily_hashes"], original["daily_hashes"][: cut + 1])
                full, extended = self.run_bundle(prefix, f"resume-{cut}.csrun", "--days", 3)
                self.assertEqual(extended, original)
                self.assertEqual(full.read_bytes(), whole.read_bytes())
        replay_source = self.save("prescribed-replay.json", prescribed_from(original))
        _, prescribed = self.run_bundle(replay_source, "prescribed.csrun")
        self.assertNotIn("light_geometry", prescribed)
        self.assertEqual(prescribed["scenario"]["config"]["light_mode"], "prescribed-absorbed")
        for field in ("snapshots", "days", "closing_state", "daily_hashes"):
            self.assertEqual(prescribed[field], original[field])

        # An independently specified prescribed twin keeps the oracle usable without the provider.
        _, analytic = self.run_bundle(FIXTURES / "stacked-three-day-prescribed.json", "analytic-prescribed.csrun")
        for left, right in zip(original["days"], analytic["days"], strict=True):
            for field in ("gross_ch2o_mg", "total_allocation_ch2o_mg", "closing_reserve_ch2o_mg"):
                self.assertTrue(math.isclose(left[field], right[field], rel_tol=2e-12, abs_tol=0), field)

    def test_tampered_mapping_resolved_rows_or_scene_preserve_output(self):
        _, clean = self.run_bundle(self.scenario, "whole.csrun")
        destination = self.path / "accepted.csrun"
        old = b"previous output\x00\xff"
        destination.write_bytes(old)
        changes = (
            ("light_geometry", "patches", 0, "facet_id"),
            ("light_geometry", "patches", 0, "active_area_m2"),
            ("days", 1, "intervals", 0, "patches", 0, "absorbed_par_umol_photons_m2_s"),
            ("scenario", "days", 1, "intervals", 0, "beams", 0, "normal_par_umol_photons_m2_s"),
            ("scenario", "light_scene", "laminae", 1, "par_absorptance"),
        )
        for fields in changes:
            with self.subTest(fields=fields):
                tampered = copy.deepcopy(clean)
                obj = tampered
                for field in fields[:-1]:
                    obj = obj[field]
                key = fields[-1]
                obj[key] = obj[key] * .75 if key == "par_absorptance" else obj[key] + 1
                source = self.save("tampered.csrun", tampered)
                listing = set(self.path.iterdir())
                self.assert_rejected(source, "--out", destination)
                self.assertEqual(destination.read_bytes(), old)
                self.assertEqual(set(self.path.iterdir()), listing)

    def test_geometry_intake_is_discriminated_and_rejects_invalid_optics(self):
        for fields, value in (
            (("initial", "source_leaves"), []),
            (("light_scene", "subdivision_depth"), 9),
            (("light_scene", "laminae", 0, "extra"), 1),
            (("light_scene", "laminae", 0, "par_absorptance"), -1),
            (("light_scene", "laminae", 0, "a_m"), [1, 2]),
            (("days", 0, "intervals", 0, "patches"), []),
            (("days", 0, "intervals", 0, "beams", 0, "toward_light"), [0, 0, 0]),
            (("days", 0, "intervals", 0, "beams", 0, "normal_par_umol_photons_m2_s"), -1),
        ):
            with self.subTest(fields=fields):
                invalid = copy.deepcopy(BASE)
                obj = invalid
                for field in fields[:-1]:
                    obj = obj[field]
                obj[fields[-1]] = value
                self.assert_rejected(self.save("invalid.json", invalid))
        degenerate = {"a_m": [0, 0, 0], "b_m": [1, 2, 3], "c_m": [3, 6, 9]}
        for kind in ("laminae", "blockers"):
            with self.subTest(collinear=kind):
                invalid = copy.deepcopy(BASE)
                if kind == "laminae":
                    invalid["light_scene"][kind][0].update(degenerate)
                else:
                    invalid["light_scene"][kind] = [degenerate | {"blocker_id": 1}]
                self.assert_rejected(self.save("collinear.json", invalid), "--days", 0)
        invalid = copy.deepcopy(BASE)
        invalid["config"]["light_mode"] = "prescribed-absorbed"
        self.assert_rejected(self.save("wrong-mode.json", invalid))
        duplicate = self.path / "duplicates.json"
        text = json.dumps(BASE).replace('"subdivision_depth": 0', '"subdivision_depth": 0, "subdivision_depth": 0', 1)
        self.assertNotEqual(text, json.dumps(BASE))
        duplicate.write_text(text, encoding="utf-8")
        self.assertIn("duplicate", self.assert_rejected(duplicate))

    def test_late_computational_overflow_keeps_the_accepted_prefix(self):
        payload = copy.deepcopy(BASE)
        beam = {"toward_light": [0, 0, 1], "normal_par_umol_photons_m2_s": sys.float_info.max}
        payload["days"][1]["intervals"][0]["beams"] = [beam, beam]
        bad = self.save("late-overflow.json", payload)
        prefix, accepted = self.run_bundle(bad, "prefix.csrun", "--days", 1)
        self.assertEqual(accepted["committed_day"], 1)
        original = prefix.read_bytes()
        listing = set(self.path.iterdir())
        self.assertRegex(self.assert_rejected(prefix, "--days", 3, "--out", prefix), r"day\s+2\b")
        self.assertEqual(prefix.read_bytes(), original)
        self.assertEqual(set(self.path.iterdir()), listing)


if __name__ == "__main__":
    unittest.main(verbosity=2)
