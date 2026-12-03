"""Verify native full-plant inventory, changing light, complete restart and atomic failure."""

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
REFERENCE = json.loads((FIXTURES / "reference-80.json").read_text(encoding="utf-8"))
ORACLE = json.loads((FIXTURES / "calendar-80-expected.json").read_text(encoding="utf-8"))
FRUIT = [organ for organ in ORACLE["organs"] if organ["kind"] == "fruit"]
PATCH_FIELDS = ("leaf_id", "patch_id", "facet_id", "child_path", "active_area_m2", "absorbed_par_umol_photons_m2_s")


def prescribed_from(bundle):
    doc = copy.deepcopy(bundle["scenario"])
    doc["initial"]["light_mode"] = "prescribed-absorbed"
    for forcing, resolved in zip(doc["days"], bundle["days"], strict=True):
        forcing["intervals"] = [
            {
                "start_hour": interval["start_hour"], "end_hour": interval["end_hour"],
                "patches": [{key: patch[key] for key in PATCH_FIELDS} for patch in interval["patches"]],
            }
            for interval in resolved["intervals"]
        ]
    return doc


class PlantCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory(prefix="cropsim_plant_")
        cls.addClassCleanup(workspace.cleanup)
        cls.path = Path(workspace.name) / "\u00e1llom\u00e1ny_\u6d4b\u8bd5"
        cls.path.mkdir()
        cls.source = cls.save("reference_\u0171.json", REFERENCE)
        cls.whole, cls.reference = cls.bundle(cls.source, "geometry-80.csrun")

    @classmethod
    def save(cls, name, data):
        path = cls.path / name
        path.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
        return path

    @classmethod
    def invoke(cls, source, *args):
        return subprocess.run(
            [str(EXE), "run", str(source), *map(str, args)], cwd=cls.path,
            capture_output=True, encoding="utf-8", timeout=150, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    @classmethod
    def bundle(cls, source, file_name, *args):
        output = cls.path / file_name
        result = cls.invoke(source, *args, "--hash-every-day", "--out", output)
        if result.returncode or result.stderr:
            raise AssertionError((result.returncode, result.stdout, result.stderr))
        bundle = json.loads(output.read_text(encoding="utf-8"))
        assert json.loads(result.stdout) == bundle["closing_state"]
        return output, bundle

    def rejected(self, source, *args):
        result = self.invoke(source, *args)
        self.assertEqual(result.returncode, 2, (result.stderr, result.stdout))
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.strip())
        return result.stderr.lower()

    def test_calendar_growth_and_opening_surface_changes(self):
        actual = self.reference
        self.assertEqual(actual["format"], "cropsim-w4-plant-run-1")
        self.assertEqual(actual["committed_day"], 80)
        self.assertEqual(actual["scenario"]["model_profile"], REFERENCE["model_profile"])
        self.assertEqual(actual["scenario"]["parameter_set"], REFERENCE["parameter_set"])
        self.assertEqual(actual["implementation"]["resolved_parameters"]["source"], "leaf-only")
        self.assertEqual(len(actual["daily_hashes"]), 81)
        self.assertEqual(len({json.dumps(item) for item in actual["daily_hashes"]}), 81)
        for frame, day in zip(actual["snapshots"], ORACLE["days"], strict=True):
            self.assertEqual(frame["day"], day["day"])
            self.assertTrue(math.isclose(frame["plant_age_degree_days"], day["plant_age_tenths_degree_days"] / 10,
                                         rel_tol=1e-10))
            born = [o["id"] for o in frame["organs"] if o["birth_day"] == frame["day"]]
            self.assertEqual(born, day["birth_ids"])
            fruit = [o for o in frame["organs"] if o["kind"] == "fruit"]
            self.assertEqual(len(fruit), day["issued_fruit"])
            self.assertEqual(sum(o["ripe"] for o in fruit), day["ripe_fruit"])
            for organ in frame["organs"]:
                expected = ORACLE["organs"][organ["id"] - 1]
                for key in ("parent_id", "axis_id", "kind", "birth_day"):
                    self.assertEqual(organ[key], expected[key], (day["day"], organ["id"], key))
                if organ["kind"] == "fruit":
                    self.assertEqual(organ["slot"], expected["slot"])
                else:
                    self.assertEqual(organ["rank"], expected["rank"])
                if organ["kind"] in ("cotyledon", "leaf"):
                    mass = organ["structural_dm_mg"]
                    if organ["kind"] == "cotyledon":
                        fractions = (.05, 0, 0, .95)
                    elif organ["axis_id"] == 0 and organ["rank"] == 1:
                        fractions = (.13, 0, .06, .81)
                    else:
                        fractions = (.10, .145, .005, .75)
                    for tissue, fraction in zip(("petiole_dm_mg", "rachis_dm_mg", "petiolules_dm_mg", "blade_dm_mg"),
                                                fractions, strict=True):
                        self.assertTrue(math.isclose(organ["leaf_tissues"][tissue], mass * fraction, rel_tol=2e-12))
                    self.assertTrue(math.isclose(organ["intrinsic_lamina_area_m2"], mass * 21.72114e-6,
                                                 rel_tol=2e-12))
        self.assertEqual(len(actual["closing_state"]["organs"]), 121)
        self.assertEqual(actual["closing_state"]["relative_growth_rates_per_day"],
                         [day["relative_growth_rate_per_day"] for day in actual["days"][-5:]])
        opening_area = [d["opening_lamina_area_m2"] for d in actual["days"]]
        self.assertTrue(math.isclose(opening_area[0], .0014382652851, rel_tol=2e-12))
        self.assertGreater(opening_area[1], opening_area[0])
        for d in actual["days"]:
            registry = d["opening_patches"]
            ids = [(p["leaf_id"], p["facet_id"], p["child_path"]) for p in registry]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(math.isclose(sum(p["active_area_m2"] for p in registry), d["opening_lamina_area_m2"],
                                         rel_tol=2e-12))
            self.assertTrue(all(p["active_area_m2"] > 0 for p in registry))

    def test_split_replay_and_prescribed_crossover_keep_stock_and_hashes(self):
        for split in (0, 25, 64, 80):
            with self.subTest(split=split):
                prefix, data = self.bundle(self.source, f"prefix-{split}.csrun", "--days", split)
                self.assertEqual(data["daily_hashes"], self.reference["daily_hashes"][:split + 1])
                resumed, replay = self.bundle(prefix, f"resume-{split}.csrun", "--days", 80)
                self.assertEqual(replay, self.reference)
                self.assertEqual(resumed.read_bytes(), self.whole.read_bytes())
        prescribed = self.save("prescribed-80.json", prescribed_from(self.reference))
        _, crossover = self.bundle(prescribed, "prescribed-80.csrun")
        for key in ("snapshots", "closing_state", "daily_hashes"):
            self.assertEqual(crossover[key], self.reference[key], key)
        for left, right in zip(crossover["days"], self.reference["days"], strict=True):
            self.assertEqual({k: v for k, v in left.items() if k != "hit_resolution_m"},
                             {k: v for k, v in right.items() if k != "hit_resolution_m"}, left["day"])

    def test_thinning_then_ripe_harvest_change_exports_without_replacing_slots(self):
        payload = copy.deepcopy(REFERENCE)
        first = FRUIT[0]
        other = FRUIT[1]
        thin_day = first["birth_day"] + 5
        harvest_day = other["ripe_day"] + 1
        payload["days"][thin_day-1]["events"] = [{"kind": "thin_fruit", "organ_id": first["id"]}]
        payload["days"][harvest_day-1]["events"] = [{"kind": "harvest_ripe_fruit", "organ_id": other["id"]}]
        _, result = self.bundle(self.save("managed.json", payload), "managed.csrun")
        for organ, day, category in ((first, thin_day, "management"), (other, harvest_day, "harvest")):
            with self.subTest(category=category):
                opening = result["snapshots"][day-1]
                original = opening["organs"][organ["id"]-1]
                tombstone = result["closing_state"]["organs"][organ["id"]-1]
                self.assertFalse(tombstone["attached"])
                self.assertEqual(tombstone["slot"], original["slot"])
                self.assertEqual(tombstone["removal_day"], day)
                self.assertEqual(tombstone["structural_dm_mg"], 0)
                self.assertGreater(original["structural_dm_mg"], 0)
                exported = result["days"][day-1]["ledger"][category]
                self.assertEqual(exported["structure"]["fruit_dm_mg"], original["structural_dm_mg"])
                live = sum(row["structural_dm_mg"] for row in opening["organs"] if row["attached"])
                share = opening["reserve_ch2o_mg"] * original["structural_dm_mg"] / live
                self.assertTrue(math.isclose(exported["reserve_ch2o_mg"], share, rel_tol=1e-10, abs_tol=1e-10))
        fruit = [row for row in result["closing_state"]["organs"] if row["kind"] == "fruit"]
        self.assertEqual(len(fruit), 64)
        self.assertEqual(len({(o["parent_id"], o["slot"]) for o in fruit}), 64)
        self.assertEqual(sum(o["attached"] for o in fruit), 62)

    def test_intake_and_tampered_checkpoint_fail_without_overwrite(self):
        _, baseline = self.bundle(self.source, "early.csrun", "--days", 2)
        path = self.path / "exact-existing.csrun"
        contents = b"previous bundle\x00\xff"
        path.write_bytes(contents)
        for keys, value in (
            (("snapshots", 0, "relative_growth_rates_per_day", 0), .1),
            (("snapshots", 1, "organs", 5, "parent_id"), 2),
            (("days", 0, "intervals", 0, "patches", 0, "absorbed_par_umol_photons_m2_s"), 123456),
            (("closing_state", "reserve_ch2o_mg"), 999),
            (("daily_hashes", 1, 0), 999),
            (("implementation", "build"), {}),
            (("implementation", "resolved_parameters", "source"), "all-organs"),
        ):
            with self.subTest(keys=keys):
                edited = copy.deepcopy(baseline)
                current = edited
                for key in keys[:-1]:
                    current = current[key]
                current[keys[-1]] = value
                self.rejected(self.save("edit.csrun", edited), "--days", 2, "--out", path)
                self.assertEqual(path.read_bytes(), contents)
        for variant in (REFERENCE | {"format": "cropsim-w4-plant-scenario-2"},
                        REFERENCE | {"model_profile": {"id": "twiggy-red-determinate-inventory", "version": 2}},
                        REFERENCE | {"parameter_set": "undeclared-inoculum"}, REFERENCE | {"provenance": {}}):
            self.rejected(self.save("invalid.json", variant), "--days", 0)
        duplicate = self.path / "duplicates.json"
        original = json.dumps(REFERENCE)
        modified = original.replace('"subdivision_depth": 1', '"subdivision_depth": 1, "subdivision_depth": 1', 1)
        self.assertNotEqual(modified, original)
        duplicate.write_text(modified, encoding="utf-8")
        self.assertIn("duplicate", self.rejected(duplicate, "--days", 0))

    def test_late_maintenance_overflow_preserves_committed_checkpoint(self):
        controlled = copy.deepcopy(REFERENCE)
        controlled["days"] = controlled["days"][:2]
        controlled["days"][1]["mean_temperature_c"] = 1e308
        prefix, accepted = self.bundle(self.save("late-overflow.json", controlled), "prefix-before-error.csrun", "--days", 1)
        self.assertGreater(accepted["closing_state"]["relative_growth_rates_per_day"][-1], 0)
        original = prefix.read_bytes()
        listing = set(self.path.iterdir())
        self.assertRegex(self.rejected(prefix, "--days", 2, "--out", prefix), r"day\s+2\b")
        self.assertEqual(prefix.read_bytes(), original)
        self.assertEqual(set(self.path.iterdir()), listing)


if __name__ == "__main__":
    unittest.main(verbosity=2)
