"""Verify canonical controlled cases and replay through the public cropsim run command."""

import copy
import hashlib
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXE = Path(sys.argv.pop(1)).resolve()
FIXTURES = Path(sys.argv.pop(1)).resolve()
EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "research"
BASE_FILE = EXAMPLES / "w4_plant_v1.json"
EXAMPLE_FILE = EXAMPLES / "w4_controlled_v1.json"
BASE = json.loads(BASE_FILE.read_bytes())
ORACLE = json.loads((FIXTURES / "analytic-expected.json").read_bytes())
DEMAND = ("absolute-headroom", "daily-increment")
SOURCE = ("linear-beer-quantum-slope", "patch-leaf-response")
TREATMENTS = ("REF", "SHA", "LOD")
DEPTHS = (1, 4, 5)
HORIZON = 80
SENTINEL = b"existing checkpoint\x00\xff\r\n"
CONTROLLED_DIAGNOSTICS = {
    "source_rule", "incident_par_mj_m2", "beer_intercepted_par_mj_per_plant",
    "beer_model_gross_ch2o_mg", "leaf_model_gross_ch2o_mg", "beer_opening_lamina_area_m2",
}
TISSUES = {
    # Kind: (ledger class, mg carbohydrate per mg dry matter, maintenance at 25 C).
    "cotyledon": ("leaf_dm_mg", 1.39, .03),
    "leaf": ("leaf_dm_mg", 1.39, .03),
    "internode": ("stem_dm_mg", 1.45, .015),
    "truss_support": ("truss_support_dm_mg", 1.45, .015),
    "root": ("root_dm_mg", 1.39, .01),
    "fruit": ("fruit_dm_mg", 1.37, .01),
}
CLASSES = sorted({tissue[0] for tissue in TISSUES.values()})
EXPORTS = ("management", "harvest", "shedding")


def plant_case(treatment, depth):
    scenario = copy.deepcopy(BASE)
    scenario["initial"]["subdivision_depth"] = depth
    if treatment == "SHA":
        for day in scenario["days"]:
            day["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 115.0
    if treatment == "LOD":
        scenario["days"][27]["events"] = [{"kind": "thin_fruit", "organ_id": 34}]
    return scenario


def controlled_case(treatment="REF", demand=1, source=1, depth=1):
    scenario = plant_case(treatment, depth)
    scenario.update(
        format="cropsim-w4-controlled-scenario-1",
        model_profile={"id": "twiggy-red-controlled-comparison", "version": 1},
        case_id=f"CTRLPLANT-{treatment}-D{demand}S{source}",
        demand_rule=DEMAND[demand],
        source_rule=SOURCE[source],
    )
    for pointer in ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days"):
        scenario["provenance"][pointer] = {
            "confidence": "D", "origin": "W4_CONTROLLED_COMPARISON_CONTRACT.md v1",
            "units": "see resolved parameters", "description": pointer,
        }
    return scenario


def compact(document):
    return json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def case_digest(document):
    # The canonical cases and the numeric variants below use simple decimal values.
    # Their serialized spellings agree with the separate fixed digest fixture.
    return hashlib.sha256(compact(document).encode("utf-8")).hexdigest()


def with_edit(document, path, value):
    edited = copy.deepcopy(document)
    parent = edited
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = value
    return edited


def organ(snapshot, organ_id):
    return next(row for row in snapshot["organs"] if row["id"] == organ_id)


def live_mass(snapshot, tissue):
    return math.fsum(o["structural_dm_mg"] for o in snapshot["organs"]
                     if o["attached"] and TISSUES[o["kind"]][0] == tissue)


class ControlledCLI(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory(prefix="cropsim_controlled_")
        self.addCleanup(workspace.cleanup)
        self.path = Path(workspace.name) / "állomány 测试"
        self.path.mkdir()

    def save(self, name, document):
        path = self.path / name
        path.write_text(json.dumps(document, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        return path

    def invoke(self, source, *args):
        return subprocess.run(
            [str(EXE), "run", str(source), *map(str, args)], cwd=self.path,
            capture_output=True, timeout=150, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def bundle(self, source, name, day=None, *, hashes=True):
        output = self.path / name
        args = [] if day is None else ["--days", day]
        if hashes:
            args.append("--hash-every-day")
        result = self.invoke(source, *args, "--out", output)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        self.assertEqual(result.stderr, b"")
        bundle = json.loads(output.read_bytes())
        self.assertEqual(json.loads(result.stdout), bundle["closing_state"])
        return output, bundle

    def rejected(self, source, *args, code=2, message=None):
        output = self.path / "sentinel.csrun"
        output.write_bytes(SENTINEL)
        listing = set(self.path.iterdir())
        result = self.invoke(source, *args, "--out", output)
        stderr = result.stderr.decode("utf-8", errors="replace")
        self.assertEqual(output.read_bytes(), SENTINEL)
        self.assertEqual(set(self.path.iterdir()), listing)
        self.assertEqual(result.returncode, code, stderr)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(stderr.strip())
        if message:
            self.assertIn(message, stderr)

    def assert_prefix(self, bundle, scenario, day, digest=None):
        self.assertEqual(bundle["format"], "cropsim-w4-controlled-run-1")
        self.assertEqual(bundle["forcing_horizon"], HORIZON)
        self.assertEqual(bundle["committed_day"], day)
        self.assertEqual(bundle["subdivision_depth"], scenario["initial"]["subdivision_depth"])
        for key in ("case_id", "demand_rule", "source_rule"):
            self.assertEqual(bundle[key], scenario[key])
        self.assertEqual(compact(bundle["scenario"]), compact(scenario))
        if digest is None:
            digest = ORACLE["case_sha256"][scenario["case_id"]][str(bundle["subdivision_depth"])]
        self.assertEqual(bundle["case_sha256"], digest)
        self.assertEqual(bundle["closing_state"], bundle["snapshots"][-1])
        self.assertEqual([frame["day"] for frame in bundle["snapshots"]], list(range(day + 1)))
        self.assertEqual([row["day"] for row in bundle["days"]], list(range(1, day + 1)))
        hashes = bundle["daily_hashes"]
        self.assertEqual(len(hashes), day + 1)
        self.assertTrue(all(len(item) == 16 and all(type(byte) is int and 0 <= byte <= 255 for byte in item)
                            for item in hashes))
        self.assertEqual(len({bytes(item) for item in hashes}), day + 1)
        implementation = bundle["implementation"]
        self.assertEqual(implementation["base_file_sha256"], ORACLE["base_file_sha256"])
        self.assertEqual(implementation["base_revision"], "b8fa660")
        self.assertEqual(implementation["profile_revision"], 1)
        self.assertEqual(implementation["hash_policy"], {
            "case": "sha256-nlohmann-json-compact-utf8-v1",
            "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1",
        })
        self.assertRegex(implementation["build"]["nlohmann_json_version"], r"^\d+\.\d+\.\d+$")

    def assert_close(self, actual, expected):
        self.assertTrue(math.isfinite(actual) and math.isfinite(expected), (actual, expected))
        tolerance = 1e-10 + 1e-10 * max(abs(actual), abs(expected))
        self.assertLessEqual(abs(actual - expected), tolerance, (actual, expected))

    def assert_daily_ledgers(self, bundle, treatment, demand, source):
        spectrum = ORACLE["spectrum"]
        day1 = bundle["days"][0]
        shade_factor = .5 if treatment == "SHA" else 1
        self.assert_close(day1["beer_opening_lamina_area_m2"], spectrum["seedling_area"])
        self.assert_close(day1["beer_intercepted_par_mj_per_plant"], shade_factor * spectrum["ref_interception"])
        self.assert_close(day1["beer_model_gross_ch2o_mg"], shade_factor * spectrum["ref_gross"])
        self.assert_close(day1["total_demand_ch2o_mg"], ORACLE["day1"]["demand"][f"D{demand}"])
        self.assertNotEqual(day1["beer_model_gross_ch2o_mg"], day1["leaf_model_gross_ch2o_mg"])
        selected = ("beer_model_gross_ch2o_mg", "leaf_model_gross_ch2o_mg")[source]
        snapshots = bundle["snapshots"]
        initial = snapshots[0]
        scalar_fluxes = ("gross_ch2o_mg", "maintenance_paid_ch2o_mg",
                         "maintenance_unpaid_ch2o_mg", "allocation_ch2o_mg")
        scalar_history = {k: [] for k in scalar_fluxes}
        gain_history = {tissue: [] for tissue in CLASSES}
        reserve_export_history = {reason: [] for reason in EXPORTS}
        structure_export_history = {(reason, tissue): [] for reason in EXPORTS for tissue in CLASSES}
        for row, opening, closing in zip(bundle["days"], snapshots[:-1], snapshots[1:], strict=True):
            with self.subTest(day=row["day"]):
                ledger = row["ledger"]
                cumulative = closing["cumulative"]
                self.assertEqual(row["source_rule"], SOURCE[source])
                self.assert_close(row["incident_par_mj_m2"], shade_factor * spectrum["ref_incident"])
                self.assertEqual(row["gross_ch2o_mg"], row[selected])
                self.assertEqual(ledger["gross_ch2o_mg"], row[selected])
                removed_at_open = {e["organ_id"] for e in row["events"] if e["kind"] == "thin_fruit"}
                weighted_opening_mass = math.fsum(
                    o["structural_dm_mg"] * TISSUES[o["kind"]][2] for o in opening["organs"]
                    if o["attached"] and o["id"] not in removed_at_open
                )
                activity = -math.expm1(-33 * math.fsum(opening["relative_growth_rates_per_day"]) / 5)
                temperature_factor = 2 ** ((21 - 25) / 10)
                maintenance = weighted_opening_mass * activity * temperature_factor
                self.assert_close(row["maintenance_requested_ch2o_mg"], maintenance)
                self.assert_close(ledger["maintenance_paid_ch2o_mg"], min(row[selected], maintenance))
                self.assert_close(ledger["maintenance_unpaid_ch2o_mg"], max(maintenance - row[selected], 0))
                self.assert_close(row["net_input_ch2o_mg"], max(row[selected] - maintenance, 0))
                for flux in scalar_fluxes:
                    scalar_history[flux].append(ledger[flux])
                    self.assert_close(cumulative[flux], math.fsum(scalar_history[flux]))

                closing_organs = {o["id"]: o for o in closing["organs"]}
                daily_gains = {tissue: [] for tissue in CLASSES}
                for growth in row["growth"]:
                    tissue, cost, _ = TISSUES[closing_organs[growth["organ_id"]]["kind"]]
                    gain = growth["allocation_ch2o_mg"] / cost
                    self.assert_close(growth["structural_gain_dm_mg"], gain)
                    daily_gains[tissue].append(gain)
                self.assert_close(ledger["allocation_ch2o_mg"],
                                  math.fsum(g["allocation_ch2o_mg"] for g in row["growth"]))
                self.assert_close(row["total_allocation_ch2o_mg"], ledger["allocation_ch2o_mg"])

                for reason in EXPORTS:
                    reserve_export_history[reason].append(ledger[reason]["reserve_ch2o_mg"])
                    self.assert_close(cumulative[reason]["reserve_ch2o_mg"],
                                      math.fsum(reserve_export_history[reason]))
                    for tissue in CLASSES:
                        history = structure_export_history[reason, tissue]
                        history.append(ledger[reason]["structure"][tissue])
                        self.assert_close(cumulative[reason]["structure"][tissue], math.fsum(history))
                for tissue in CLASSES:
                    gains = math.fsum(daily_gains[tissue])
                    gain_history[tissue].append(gains)
                    self.assert_close(ledger["structural_gain"][tissue], gains)
                    self.assert_close(cumulative["structural_gain"][tissue], math.fsum(gain_history[tissue]))
                    self.assert_close(live_mass(opening, tissue) + gains,
                                      live_mass(closing, tissue) + math.fsum(
                                          ledger[k]["structure"][tissue] for k in EXPORTS))
                    actual_exports = math.fsum(
                        o["exported_structural_dm_mg"] for o in closing["organs"] if TISSUES[o["kind"]][0] == tissue
                    )
                    self.assert_close(actual_exports, math.fsum(
                        math.fsum(structure_export_history[k, tissue]) for k in EXPORTS))
                    self.assert_close(live_mass(initial, tissue) + math.fsum(gain_history[tissue]),
                                      live_mass(closing, tissue) + actual_exports)

                reserve_exports = math.fsum(ledger[k]["reserve_ch2o_mg"] for k in EXPORTS)
                self.assert_close(row["opening_reserve_ch2o_mg"], opening["reserve_ch2o_mg"])
                self.assert_close(
                    closing["reserve_ch2o_mg"] + reserve_exports,
                    math.fsum((opening["reserve_ch2o_mg"], row[selected],
                               -ledger["maintenance_paid_ch2o_mg"], -ledger["allocation_ch2o_mg"])),
                )
                self.assert_close(
                    initial["reserve_ch2o_mg"] + math.fsum(scalar_history["gross_ch2o_mg"]),
                    math.fsum((closing["reserve_ch2o_mg"],
                               math.fsum(scalar_history["maintenance_paid_ch2o_mg"]),
                               math.fsum(scalar_history["allocation_ch2o_mg"]),
                               *(math.fsum(reserve_export_history[k]) for k in EXPORTS))),
                )

    def assert_fruit_calendar(self, bundle, treatment):
        fruit_set = [e for e in bundle["days"][24]["events"] if e["organ_id"] == 34]
        self.assertEqual([e["kind"] for e in fruit_set], ["birth", "fruit_set"])
        self.assertEqual(organ(bundle["snapshots"][25], 34)["structural_dm_mg"], 0)
        before = bundle["snapshots"][27]
        target = organ(before, 34)
        support = organ(before, 18)
        self.assertEqual((support["kind"], support["parent_id"], support["rank"], support["axis_id"]),
                         ("truss_support", 16, 6, 0))
        self.assertTrue(support["attached"])
        self.assertEqual((target["kind"], target["parent_id"], target["rank"], target["axis_id"],
                          target["slot"], target["birth_day"]), ("fruit", 18, 6, 0, 1, 25))
        self.assertTrue(target["attached"])
        self.assertFalse(target["ripe"])
        mass = target["structural_dm_mg"]
        self.assertGreater(mass, 0)
        after = organ(bundle["snapshots"][28], 34)
        records = [row for row in bundle["days"][27:] for event in row["events"]
                   if event["organ_id"] == 34]
        if treatment == "LOD":
            day = bundle["days"][27]
            event = day["events"][0]
            self.assertEqual((event["kind"], event["organ_id"]), ("thin_fruit", 34))
            self.assertEqual([row["day"] for row in records], [28])
            self.assertEqual((after["attached"], after["ripe"], after["removal_day"]), (False, False, 28))
            self.assertEqual(after["slot"], 1)
            self.assertEqual(after["structural_dm_mg"], 0)
            self.assertEqual(after["exported_structural_dm_mg"], mass)
            self.assertEqual(event["exported_structural_dm_mg"], mass)
            self.assertEqual(day["ledger"]["management"]["structure"]["fruit_dm_mg"], mass)
            opening_live = math.fsum(item["structural_dm_mg"] for item in before["organs"] if item["attached"])
            share = before["reserve_ch2o_mg"] * mass / opening_live
            self.assert_close(event["exported_reserve_ch2o_mg"], share)
            self.assert_close(day["ledger"]["management"]["reserve_ch2o_mg"], share)
            self.assert_close(day["post_management_reserve_ch2o_mg"], before["reserve_ch2o_mg"] - share)
            for later in bundle["days"][27:]:
                for g in later["growth"]:
                    if g["organ_id"] == 34:
                        for key in ("eligible_gain_dm_mg", "demand_ch2o_mg",
                                    "allocation_ch2o_mg", "structural_gain_dm_mg"):
                            self.assertEqual(g[key], 0)
            self.assertEqual(organ(bundle["closing_state"], 34), after)
        else:
            self.assertTrue(after["attached"])
            self.assertEqual([row["day"] for row in records], [65])
            self.assertFalse(organ(bundle["snapshots"][64], 34)["ripe"])
            self.assertTrue(organ(bundle["snapshots"][65], 34)["ripe"])
            self.assertTrue(organ(bundle["closing_state"], 34)["ripe"])

    def test_all_case_depth_identities_and_day_zero(self):
        self.assertEqual(hashlib.sha256(BASE_FILE.read_bytes()).hexdigest(), ORACLE["base_file_sha256"])
        opening = None
        for treatment, demand, source, depth in itertools.product(TREATMENTS, range(2), range(2), DEPTHS):
            scenario = controlled_case(treatment, demand, source, depth)
            with self.subTest(case=scenario["case_id"], depth=depth):
                path = self.save("scenario ő.json", scenario)
                _, bundle = self.bundle(path, "day 0.csrun", 0)
                self.assert_prefix(bundle, scenario, 0)
                self.assertEqual(bundle["closing_state"]["reserve_ch2o_mg"], 0)
                self.assertEqual(bundle["closing_state"]["relative_growth_rates_per_day"], [0] * 5)
                if opening is None:
                    opening = (bundle["closing_state"], bundle["daily_hashes"])
                self.assertEqual((bundle["closing_state"], bundle["daily_hashes"]), opening)
        _, example = self.bundle(EXAMPLE_FILE, "example.csrun", 2)
        self.assert_prefix(example, controlled_case(depth=4), 2)
        # Exercise the fine registry briefly to keep routine test artifacts small.
        _, fine = self.bundle(self.save("fine.json", controlled_case(depth=5)), "fine.csrun", 1)
        self.assert_prefix(fine, controlled_case(depth=5), 1)
        self.assertGreater(len(fine["days"][0]["opening_patches"]), len(example["days"][0]["opening_patches"]))

    def assert_plant_projection(self, controlled, plant):
        self.assertEqual(plant["format"], "cropsim-w4-plant-run-1")
        for key in ("committed_day", "closing_state", "snapshots", "daily_hashes"):
            self.assertEqual(controlled[key], plant[key], key)
        self.assertEqual(controlled["implementation"]["resolved_parameters"],
                         plant["implementation"]["resolved_parameters"])
        for new, original in zip(controlled["days"], plant["days"], strict=True):
            self.assertEqual({k: v for k, v in new.items() if k not in CONTROLLED_DIAGNOSTICS},
                             original, new["day"])

    def test_fine_depth_short_plant_v1_projection(self):
        for treatment, depth in itertools.product(TREATMENTS, (4, 5)):
            with self.subTest(treatment=treatment, depth=depth):
                source = self.save("controlled.json", controlled_case(treatment, depth=depth))
                legacy = self.save("plant.json", plant_case(treatment, depth))
                _, controlled = self.bundle(source, "controlled.csrun", 2)
                _, plant = self.bundle(legacy, "plant.csrun", 2)
                self.assert_plant_projection(controlled, plant)

    def test_all_depth_one_cases_repeat_noop_and_split(self):
        artifacts = os.environ.get("CROPSIM_W4_CONTROLLED_ARTIFACTS")
        for demand, source in itertools.product(range(2), repeat=2):
            reference = None
            for treatment in TREATMENTS:
                scenario = controlled_case(treatment, demand, source)
                with self.subTest(case=scenario["case_id"]):
                    path = self.save("scenario ő.json", scenario)
                    direct, whole = self.bundle(path, "whole 测试.csrun")
                    self.assert_prefix(whole, scenario, 80)
                    self.assert_daily_ledgers(whole, treatment, demand, source)
                    self.assert_fruit_calendar(whole, treatment)
                    checkpoint, prefix = self.bundle(path, "checkpoint.csrun", 27)
                    self.assert_prefix(prefix, scenario, 27)
                    for key in ("snapshots", "daily_hashes", "days"):
                        self.assertEqual(prefix[key], whole[key][:len(prefix[key])], key)
                    if treatment == "REF":
                        reference = prefix
                    if treatment == "LOD":
                        for key in ("snapshots", "daily_hashes", "days"):
                            self.assertEqual(prefix[key], reference[key], key)
                        self.assertNotEqual(prefix["case_sha256"], reference["case_sha256"])
                    repeat, _ = self.bundle(path, "repeat.csrun", 80, hashes=False)
                    self.assertEqual(repeat.read_bytes(), direct.read_bytes())
                    noop, _ = self.bundle(checkpoint, "noop.csrun", 27)
                    self.assertEqual(noop.read_bytes(), checkpoint.read_bytes())
                    resumed, result = self.bundle(checkpoint, "resumed.csrun")
                    self.assertEqual(result["committed_day"], 80)
                    self.assertEqual(resumed.read_bytes(), direct.read_bytes())
                    if (demand, source) == (1, 1):
                        legacy = self.save("plant.json", plant_case(treatment, 1))
                        _, plant = self.bundle(legacy, "plant.csrun", 80)
                        self.assert_plant_projection(whole, plant)
                        boundary_cuts = {"REF": (25, 65), "LOD": (28, 80)}
                        for cut in boundary_cuts.get(treatment, ()):
                            with self.subTest(boundary_cut=cut):
                                if cut == 80:
                                    cut_file = direct
                                else:
                                    cut_file, boundary = self.bundle(path, f"boundary-{cut}.csrun", cut)
                                    self.assert_prefix(boundary, scenario, cut)
                                    for key in ("snapshots", "daily_hashes", "days"):
                                        self.assertEqual(boundary[key], whole[key][:len(boundary[key])], key)
                                restarted, after = self.bundle(cut_file, f"boundary-restart-{cut}.csrun", 80)
                                self.assertEqual(after["committed_day"], 80)
                                self.assertEqual(restarted.read_bytes(), direct.read_bytes())
                    if artifacts:
                        destination = Path(artifacts) / (scenario["case_id"] + ".csrun")
                        with direct.open("rb") as source_file, destination.open("xb") as target_file:
                            shutil.copyfileobj(source_file, target_file)

    def test_scenario_digest_preserves_numeric_types_and_ignores_formatting(self):
        scenario = controlled_case()
        source = self.save("original.json", scenario)
        original, bundle = self.bundle(source, "original.csrun", 0)
        expected = ORACLE["case_sha256"][scenario["case_id"]]["1"]
        self.assertEqual(case_digest(scenario), expected)
        self.assert_prefix(bundle, scenario, 0, expected)
        reformatted = self.path / "reformatted.json"
        reformatted.write_bytes(b" \r\n" + compact(scenario).encode("utf-8") + b"\n")
        same, _ = self.bundle(reformatted, "reformatted.csrun", 0)
        self.assertEqual(same.read_bytes(), original.read_bytes())

        variants = (
            (("initial", "reserve_ch2o_mg"), 0),
            (("days", 79, "mean_temperature_c"), 21),
            (("days", 0, "intervals", 0, "beams", 0, "normal_par_umol_photons_m2_s"), 230),
            (("days", 0, "intervals", 0, "beams", 0, "toward_light", 0), -0.0),
        )
        for path, value in variants:
            with self.subTest(path=path, numeric_type=type(value), value=value):
                scenario_variant = with_edit(scenario, path, value)
                _, observed = self.bundle(self.save("numeric.json", scenario_variant), "numeric.csrun", 0)
                self.assertNotEqual(case_digest(scenario_variant), expected)
                self.assert_prefix(observed, scenario_variant, 0, case_digest(scenario_variant))
                self.assertEqual(observed["daily_hashes"], bundle["daily_hashes"])

        noop, _ = self.bundle(original, "noop-day-0.csrun", 0)
        self.assertEqual(noop.read_bytes(), original.read_bytes())
        resumed, _ = self.bundle(original, "resume-day-0.csrun", 3)
        direct, _ = self.bundle(source, "direct-day-3.csrun", 3)
        self.assertEqual(resumed.read_bytes(), direct.read_bytes())
        stdout_only = self.invoke(source, "--days", 0)
        self.assertEqual(stdout_only.returncode, 0, stdout_only.stderr)
        self.assertEqual(stdout_only.stderr, b"")
        self.assertEqual(json.loads(stdout_only.stdout), bundle["closing_state"])

    def test_rejects_noncanonical_scenarios_at_day_zero(self):
        scenario = controlled_case()
        interval = ("days", 79, "intervals", 0)
        beam = (*interval, "beams", 0)
        for path, value, message in (
            (("format",), "cropsim-w4-controlled-scenario-2", "format"),
            (("model_profile", "id"), "twiggy-red-determinate-inventory", "/model_profile"),
            (("model_profile", "version"), 2, "/model_profile"),
            (("model_profile", "version"), 1.0, "/model_profile"),
            (("parameter_set",), "unknown-vector", "/parameter_set"),
            (("case_id",), "CTRLPLANT-REF-D1S2", "/case_id"),
            (("case_id",), "CTRLPLANT-LOD-D1S1 ", "/case_id"),
            (("case_id",), "CTRLPLANT-ALT-D1S1", "/case_id"),
            (("case_id",), "CTRLPLANT-SHA-D1S1", "/days/0"),
            (("case_id",), 1, "/case_id"),
            (("demand_rule",), "daily-increments", "/demand_rule"),
            (("demand_rule",), DEMAND[0], "/demand_rule"),
            (("source_rule",), "beer-only", "/source_rule"),
            (("source_rule",), SOURCE[0], "/source_rule"),
            (("initial", "subdivision_depth"), 0, "/initial/subdivision_depth"),
            (("initial", "subdivision_depth"), 2, "/initial/subdivision_depth"),
            (("initial", "subdivision_depth"), 3, "/initial/subdivision_depth"),
            (("initial", "subdivision_depth"), 6, "/initial/subdivision_depth"),
            (("initial", "subdivision_depth"), 1.0, "/initial/subdivision_depth"),
            (("initial", "reserve_ch2o_mg"), 0.1, "/initial"),
            (("initial", "relative_growth_rates_per_day", 4), 0.1, "/initial"),
            (("initial", "light_mode"), "prescribed-absorbed", "/initial"),
            (("initial", "par_absorptance"), 0.9, "/initial"),
            (("days",), scenario["days"][:-1], "/days"),
            (("days",), scenario["days"] + scenario["days"][-1:], "/days"),
            (("days", 79, "day"), 79, "/days/79"),
            (("days", 79, "mean_temperature_c"), 22, "/days/79"),
            (("days", 79, "events"), [{"kind": "thin_fruit", "organ_id": 34}], "/days/79"),
            (("days", 79, "intervals"), [], "/days/79"),
            ((*interval, "start_hour"), 1.0, "/days/79"),
            ((*interval, "end_hour"), 15.0, "/days/79"),
            ((*beam, "toward_light"), [0.0, 0.1, 1.0], "/days/79"),
            ((*beam, "normal_par_umol_photons_m2_s"), 115, "/days/79"),
            (("provenance", "/initial", "confidence"), "M", "/provenance"),
            (("provenance", "/days"), BASE["provenance"]["/days"], "/provenance"),
        ):
            with self.subTest(path=path, expected=message):
                edited = with_edit(scenario, path, value)
                self.rejected(self.save("bad.json", edited), "--days", 0, message=message)
        for key in ("demand_rule", "source_rule"):
            with self.subTest(missing=key):
                edited = copy.deepcopy(scenario)
                del edited[key]
                self.rejected(self.save("missing.json", edited), "--days", 0, message="scenario fields")
        for keys, extra, message in (
            ((), "unexpected", "scenario fields"),
            (("initial",), "unexpected", "/initial"),
            (("days", 79), "unexpected", "/days/79"),
            (beam, "unexpected", "/days/79"),
            (("provenance",), "/extra", "/provenance"),
        ):
            with self.subTest(extra=(*keys, extra)):
                edited = with_edit(scenario, (*keys, extra), 0)
                self.rejected(self.save("unknown.json", edited), "--days", 0, message=message)

        lod = controlled_case("LOD")
        for events in (
            [], [{"kind": "thin_fruit", "organ_id": 35}],
            [{"kind": "harvest_ripe_fruit", "organ_id": 34}], lod["days"][27]["events"] * 2,
        ):
            with self.subTest(events=events):
                edited = with_edit(lod, ("days", 27, "events"), events)
                self.rejected(self.save("bad-load.json", edited), "--days", 0, message="/days/27")

        raw = json.dumps(scenario).encode("utf-8")
        duplicate_case = b'{"case_id":"CTRLPLANT-REF-D1S1",' + raw[1:]
        duplicate_nested = raw.replace(b'"end_hour": 16.0', b'"end_hour": 16.0, "end_hour": 16.0', 1)
        for contents, message in (
            (duplicate_case, "duplicate"), (duplicate_nested, "duplicate"),
            (raw[:-1], "invalid W4 JSON"), (raw + b"\x00junk", "invalid W4 JSON"),
            (raw.replace(b"Twiggy", b"\xffTwiggy", 1), "invalid W4 JSON"),
            *((raw.replace(b"230.0", value, 1), "invalid W4 JSON")
              for value in (b"NaN", b"Infinity", b"-Infinity", b"1e309")),
        ):
            with self.subTest(message=message, tail=contents[-20:]):
                self.assertNotEqual(contents, raw)
                bad = self.path / "bytes.json"
                bad.write_bytes(contents)
                self.rejected(bad, "--days", 0, message=message)

    def test_rejects_invalid_cli_requests_and_io_failures(self):
        source = self.save("input.json", controlled_case())
        self.rejected(source, "--days", -1, message="nonnegative")
        self.rejected(source, "--days", 81)
        self.rejected(source, "--days", "0.5", code=1)
        self.rejected(source, "--days", "999999999999999999999", code=1)
        self.rejected(self.path / "missing.json", "--days", 0, code=3, message="cannot read")
        checkpoint, _ = self.bundle(source, "checkpoint.csrun", 2)
        self.rejected(checkpoint, "--days", 1, message="/committed_day")
        self.rejected(checkpoint, "--days", 81, message="/committed_day")

        # Stage a valid bundle, then fail its rename onto an existing directory.
        blocked = self.path / "existing directory.csrun"
        blocked.mkdir()
        protected = blocked / "keep.bin"
        protected.write_bytes(SENTINEL)
        listing = set(self.path.iterdir())
        for target, message in ((blocked, "cannot replace"),
                                (self.path / "missing parent" / "new.csrun", "cannot create")):
            with self.subTest(target=target.name):
                result = self.invoke(checkpoint, "--days", 2, "--out", target)
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertIn(message.encode(), result.stderr)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(set(self.path.iterdir()), listing)
                self.assertEqual(list(blocked.iterdir()), [protected])
                self.assertEqual(protected.read_bytes(), SENTINEL)

    def test_rejects_tampered_day_zero_and_committed_prefixes(self):
        scenario = controlled_case()
        source = self.save("input.json", scenario)
        _, day0 = self.bundle(source, "zero.csrun", 0)
        _, day2 = self.bundle(source, "two.csrun", 2)
        for path, value, message in (
            (("format",), "cropsim-w4-controlled-run-2", "format"),
            (("case_id",), "CTRLPLANT-SHA-D1S1", "/case_id"),
            (("case_sha256",), "0" * 64, "/case_sha256"),
            (("demand_rule",), DEMAND[0], "/demand_rule"),
            (("source_rule",), SOURCE[0], "/source_rule"),
            (("subdivision_depth",), 4, "/subdivision_depth"),
            (("forcing_horizon",), 79, "/forcing_horizon"),
            (("forcing_horizon",), 80.0, "/forcing_horizon"),
            (("committed_day",), 0.0, "/committed_day"),
            (("implementation", "build", "git_hash"), "another", "/implementation"),
            (("implementation", "build", "compiler"), "another", "/implementation"),
            (("implementation", "build", "nlohmann_json_version"), "99.0.0", "/implementation"),
            (("implementation", "profile_revision"), 99, "/implementation"),
            (("implementation", "base_file_sha256"), "9" * 64, "/implementation"),
            (("implementation", "resolved_parameters"), {}, "/implementation"),
            (("implementation", "resolved_source_parameters"), {}, "/implementation"),
            (("implementation", "hash_policy", "biology"), "wrong", "/implementation"),
            (("snapshots",), [], "/committed_day"),
            (("snapshots", 0, "relative_growth_rates_per_day", 0), 0.25, "/snapshots/0"),
            (("daily_hashes",), [], "/committed_day"),
            (("daily_hashes", 0), [255] * 16, "/daily_hashes/0"),
            (("closing_state", "reserve_ch2o_mg"), 0, "/closing_state"),
            (("closing_state", "reserve_ch2o_mg"), 2, "/closing_state"),
        ):
            with self.subTest(day=0, path=path, value=value):
                edited = with_edit(day0, path, value)
                self.rejected(self.save("edited.csrun", edited), "--days", 0, message=message)

        # Scenario validation must cover uncommitted DAT 80 even with a recomputed hash.
        edited = with_edit(day0, ("scenario", "days", 79, "mean_temperature_c"), 21.5)
        edited["case_sha256"] = case_digest(edited["scenario"])
        self.rejected(self.save("forged-tail.csrun", edited), "--days", 0, message="/days/79")
        for path, field, message in (
            (("scenario", "initial"), "reserve_ch2o_mg", "/initial"),
            (("scenario", "days", 79), "events", "/days/79"),
            (("snapshots", 0, "organs", 0), "removal_day", "/snapshots/0"),
            (("closing_state",), "reserve_ch2o_mg", "/closing_state"),
        ):
            with self.subTest(omitted=(*path, field)):
                edited = copy.deepcopy(day0)
                parent = edited
                for key in path:
                    parent = parent[key]
                del parent[field]
                edited["case_sha256"] = case_digest(edited["scenario"])
                self.rejected(self.save("omitted.csrun", edited), "--days", 0, message=message)

        for path, value, message in (
            (("committed_day",), 1, "/committed_day"),
            (("snapshots", 1, "organs", 4, "parent_id"), 1234, "/snapshots/1"),
            (("daily_hashes", 2), [255] * 16, "/daily_hashes/2"),
            (("days", 0, "gross_ch2o_mg"), 0, "/days/0"),
            (("days", 0, "leaf_model_gross_ch2o_mg"), 0, "/days/0"),
            (("days", 0, "beer_model_gross_ch2o_mg"), 0, "/days/0"),
            (("days", 0, "ledger", "gross_ch2o_mg"), 0, "/days/0"),
            (("days", 1, "incident_par_mj_m2"), 0, "/days/1"),
            (("days", 1, "beer_intercepted_par_mj_per_plant"), 0, "/days/1"),
            (("days", 1, "intervals", 0, "patches", 0, "absorbed_par_umol_photons_m2_s"), 123456, "/days/1"),
            (("unexpected",), {}, "unexpected controlled run fields"),
        ):
            with self.subTest(day=2, path=path):
                edited = with_edit(day2, path, value)
                self.rejected(self.save("edited.csrun", edited), "--days", 2, message=message)

        alternative = self.save("alternative.json", controlled_case(source=0))
        _, borrowed = self.bundle(alternative, "alternative.csrun", 2)
        forged = borrowed | {key: day2[key] for key in ("snapshots", "days", "daily_hashes", "closing_state")}
        self.rejected(self.save("swapped-prefix.csrun", forged), "--days", 3, message="/snapshots/1")


if __name__ == "__main__":
    if sys.platform == "win32":
        import ctypes

        # Inherited by every child, with no machine-wide settings change.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    unittest.main(verbosity=2)
