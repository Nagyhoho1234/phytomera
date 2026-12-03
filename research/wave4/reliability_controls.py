"""Independent black-box reliability controls for the native W4 structural model.

No fitted parameters, author code, third-party packages, or model implementation
imports. See docs/science/W4_RELIABILITY_CONTROLS.md for scope and interpretation.
All inputs and complete CLI bundles/logs are retained under --out.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import random
import subprocess
import time
from collections import Counter
from decimal import Decimal, localcontext
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COST = {"leaf": 1.39, "stem": 1.45, "root": 1.39, "fruit": 1.37, "truss_support": 1.45}
MAINTENANCE = {"leaf": .03, "stem": .015, "root": .01, "fruit": .01, "truss_support": .015}
EXPORTS = ("management", "harvest", "shedding")
PATCH_FIELDS = ("leaf_id", "patch_id", "facet_id", "child_path", "active_area_m2",
                "absorbed_par_umol_photons_m2_s")


def tissue(organ):
    return {"cotyledon": "leaf", "internode": "stem"}.get(organ["kind"], organ["kind"])


def stock(snapshot, category=None):
    return math.fsum(o["structural_dm_mg"] for o in snapshot["organs"]
                     if o["attached"] and (category is None or tissue(o) == category))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


@cache
def potential(age, maximum, peak, end):
    """Printed cumulative beta curve evaluated with 60 decimal digits."""
    with localcontext() as ctx:
        ctx.prec = 60
        t, w, m, e = map(lambda x: Decimal(str(x)), (age, maximum, peak, end))
        if t <= 0:
            return 0.0
        if t >= e:
            return float(w)
        return float(w * (1 + (e - t) / (e - m)) * (t / e) ** (e / (e - m)))


@cache
def leaf_rate(irradiance):
    """Direct smaller quadratic root; independent of native stable-root code."""
    with localcontext() as ctx:
        ctx.prec = 60
        x = Decimal("0.06") * Decimal(str(irradiance))
        s, theta = Decimal(27), Decimal("0.7")
        return float((x + s - ((x + s) ** 2 - 4 * theta * x * s).sqrt()) / (2 * theta))


class Checks:
    def __init__(self):
        self.counts = Counter()
        self.max_scaled_error = {}
        self.context = ""

    def require(self, group, condition, detail):
        self.counts[group] += 1
        if not condition:
            raise AssertionError(f"{self.context}: {group}: {detail}")

    def close(self, group, actual, expected, *, atol=1e-10, rtol=1e-10):
        tolerance = atol + rtol * max(abs(actual), abs(expected))
        error = abs(actual - expected) / tolerance
        self.max_scaled_error[group] = max(error, self.max_scaled_error.get(group, 0))
        self.require(group, math.isfinite(actual) and math.isfinite(expected) and error <= 1,
                     f"{actual!r} != {expected!r}; tolerance={tolerance:.3g}")


def curve_for(o):
    if o["birth_day"] == 0:
        return {2: (100, 300, 513), 3: (6.6575, 150, 300), 4: (6.6575, 150, 300),
                5: (177, 228, 513), 6: (111, 15, 298), 7: (111, 15, 298),
                8: (177, 228, 513), 9: (547, 271, 464)}.get(o["id"])
    if o["kind"] == "internode":
        return (203 if o["axis_id"] == 0 else 81.2, 228, 513)
    return {"leaf": (547 if o["axis_id"] == 0 else 111, 271, 464),
            "truss_support": (488, 0, 400), "fruit": (1060, 149, 481)}.get(o["kind"])


def audit(bundle, checks, label):
    """Recalculate source, maintenance, demand and balances from external inputs/stocks."""
    scenarios = bundle["scenario"]["days"]
    snaps = bundle["snapshots"]
    initial = snaps[0]
    accumulated_gain = Counter()
    accumulated_export = Counter()
    cumulative_gross = cumulative_paid = cumulative_alloc = cumulative_reserve_export = 0.0
    checks.require("horizon", len(snaps) == len(bundle["days"]) + 1, label)
    for forcing, day, before, after in zip(scenarios[:len(bundle["days"])], bundle["days"],
                                         snaps[:-1], snaps[1:], strict=True):
        checks.context = f"{label}/day-{day['day']}"
        by_id = {o["id"]: o for o in before["organs"]}
        closing = {o["id"]: o for o in after["organs"]}
        removed = {event["organ_id"] for event in forcing["events"]}
        opening = [o for o in before["organs"] if o["attached"] and o["id"] not in removed]
        mass = math.fsum(o["structural_dm_mg"] for o in opening)
        opening_export = math.fsum(by_id[i]["structural_dm_mg"] for i in removed)
        b0 = before["reserve_ch2o_mg"]
        exported_b = b0 * opening_export / stock(before)
        accessible = b0 - exported_b
        capacity = .2 * mass
        q = min(1.0, max(0.0, (1.3 * capacity - accessible) / (.6 * capacity)))
        checks.close("opening-reserve", day["post_management_reserve_ch2o_mg"], accessible)
        checks.close("feedback", day["capacity_ch2o_mg"], capacity)
        checks.close("feedback", day["remaining_photosynthesis_fraction"], q)
        dt = max(0.0, forcing["mean_temperature_c"] - 5.7)
        checks.close("thermal-clock", day["thermal_increment_degree_days"], dt)
        checks.close("thermal-clock", after["plant_age_degree_days"], before["plant_age_degree_days"] + dt)
        area = math.fsum(o["structural_dm_mg"] * 21.72114e-6 for o in opening if tissue(o) == "leaf")
        checks.close("area", day["opening_lamina_area_m2"], area, atol=1e-15)
        checks.close("area", math.fsum(p["active_area_m2"] for p in day["opening_patches"]), area, atol=1e-15)
        gross = 0.0
        for interval in day["intervals"]:
            duration = interval["end_hour"] - interval["start_hour"]
            checks.close("time", interval["duration_hours"], duration)
            for p in interval["patches"]:
                rate = leaf_rate(p["absorbed_par_umol_photons_m2_s"])
                amount = rate * q * p["active_area_m2"] * duration * 3600
                checks.close("source-quadratic", p["potential_umol_co2_m2_s"], rate)
                checks.close("source-feedback", p["adjusted_umol_co2_m2_s"], rate * q)
                checks.close("source-units", p["assimilated_co2_umol"], amount)
                checks.close("source-units", p["assimilated_co2_mg"], amount * .044010)
                checks.close("source-units", p["gross_ch2o_mg"], amount * .044010 * .682)
                gross += amount * .044010 * .682
        checks.close("source-total", day["gross_ch2o_mg"], gross)
        activity = 1 - math.exp(-33 * math.fsum(before["relative_growth_rates_per_day"]) / 5)
        requested = math.fsum(o["structural_dm_mg"] * MAINTENANCE[tissue(o)] for o in opening)
        requested *= 2 ** ((forcing["mean_temperature_c"] - 25) / 10) * activity
        paid = min(gross, requested)
        checks.close("maintenance", day["maintenance_requested_ch2o_mg"], requested)
        checks.close("maintenance", day["maintenance_paid_ch2o_mg"], paid)
        checks.close("maintenance", day["maintenance_unpaid_ch2o_mg"], requested - paid)
        checks.close("maintenance", day["net_input_ch2o_mg"], gross - paid)
        expected_gain = {}
        for o in opening:
            c = curve_for(o)
            if c is None:
                checks.require("curve-identity", o["kind"] == "root" and o["curve"] is None, o["id"])
                continue
            checks.require("curve-identity", tuple(o["curve"][key] for key in (
                "maximum_structural_dm_mg", "peak_age_degree_days", "end_age_degree_days")) == c, o["id"])
            old = potential(o["age_degree_days"], *c)
            new = potential(o["age_degree_days"] + dt, *c)
            expected_gain[o["id"]] = min(max(0.0, new - old), max(0.0, c[0] - o["structural_dm_mg"]))
        root = next(o for o in opening if o["kind"] == "root")
        expected_gain[root["id"]] = math.fsum(expected_gain[o["id"]] for o in opening
            if tissue(o) in ("leaf", "stem")) / 9
        demands = {i: gain * COST[tissue(by_id[i])] for i, gain in expected_gain.items()}
        demand = math.fsum(demands.values())
        available = accessible + gross - paid
        ratio = min(1.0, available / demand) if demand else 0.0
        checks.close("demand", day["total_demand_ch2o_mg"], demand)
        expected_alloc = min(available, demand)
        checks.close("allocation", day["total_allocation_ch2o_mg"], expected_alloc)
        gains = Counter()
        rows = {r["organ_id"]: r for r in day["growth"]}
        checks.require("growth-coverage", set(rows) == set(by_id), list(rows))
        for i in set(rows) - {o["id"] for o in opening}:
            for key in ("eligible_gain_dm_mg", "demand_ch2o_mg", "allocation_ch2o_mg", "structural_gain_dm_mg"):
                checks.require("removed-no-growth", rows[i][key] == 0, (i, key))
        for o in opening:
            i = o["id"]
            row = rows[i]
            gain = expected_gain[i] * ratio
            checks.close("potential-increment", row["eligible_gain_dm_mg"], expected_gain[i])
            checks.close("demand", row["demand_ch2o_mg"], demands[i])
            checks.close("allocation", row["allocation_ch2o_mg"], demands[i] * ratio)
            checks.close("formation-cost", row["structural_gain_dm_mg"], gain)
            checks.close("organ-mass", closing[i]["structural_dm_mg"] + closing[i]["exported_structural_dm_mg"],
                         o["structural_dm_mg"] + o["exported_structural_dm_mg"] + gain)
            gains[tissue(o)] += gain
        ledger = day["ledger"]
        for key, value in (("gross_ch2o_mg", gross), ("maintenance_paid_ch2o_mg", paid),
                           ("maintenance_unpaid_ch2o_mg", requested - paid),
                           ("allocation_ch2o_mg", expected_alloc)):
            checks.close("serialized-ledger", ledger[key], value)
        for category in COST:
            checks.close("class-gain", ledger["structural_gain"][category + "_dm_mg"], gains[category])
            export = math.fsum(ledger[k]["structure"][category + "_dm_mg"] for k in EXPORTS)
            checks.close("daily-structure", stock(before, category) + gains[category], stock(after, category) + export)
            accumulated_gain[category] += gains[category]
            accumulated_export[category] += export
            checks.close("prefix-structure", stock(initial, category) + accumulated_gain[category],
                         stock(after, category) + accumulated_export[category])
            checks.close("serialized-cumulative", after["cumulative"]["structural_gain"][category + "_dm_mg"],
                         accumulated_gain[category])
        reserve_export = math.fsum(ledger[k]["reserve_ch2o_mg"] for k in EXPORTS)
        checks.close("daily-carbohydrate", b0 + gross,
                     after["reserve_ch2o_mg"] + paid + expected_alloc + reserve_export)
        cumulative_gross += gross
        cumulative_paid += paid
        cumulative_alloc += expected_alloc
        cumulative_reserve_export += reserve_export
        checks.close("prefix-carbohydrate", initial["reserve_ch2o_mg"] + cumulative_gross,
                     after["reserve_ch2o_mg"] + cumulative_paid + cumulative_alloc + cumulative_reserve_export)
        for key, value in (("gross_ch2o_mg", cumulative_gross),
                           ("maintenance_paid_ch2o_mg", cumulative_paid),
                           ("allocation_ch2o_mg", cumulative_alloc)):
            checks.close("serialized-cumulative", after["cumulative"][key], value)
        checks.close("rgr", day["relative_growth_rate_per_day"], math.fsum(gains.values()) / mass)
        expected_history = before["relative_growth_rates_per_day"][1:] + [day["relative_growth_rate_per_day"]]
        checks.require("history", after["relative_growth_rates_per_day"] == expected_history, expected_history)
        checks.require("stable-ids", list(closing) == list(range(1, len(closing) + 1)), list(closing))
        for o in after["organs"]:
            checks.require("physical-stock", math.isfinite(o["structural_dm_mg"]) and o["structural_dm_mg"] >= 0, o["id"])
            checks.require("topology", 0 <= o["parent_id"] < o["id"], o["id"])
            if o["id"] not in by_id:
                checks.require("birth-boundary", o["birth_day"] == day["day"] and o["structural_dm_mg"] == 0, o["id"])
            if not o["attached"]:
                checks.require("tombstone", o["structural_dm_mg"] == 0, o["id"])
        checks.require("reserve-positive", math.isfinite(after["reserve_ch2o_mg"]) and after["reserve_ch2o_mg"] >= 0,
                       after["reserve_ch2o_mg"])
    last = snaps[-1]
    return {"days": len(bundle["days"]), "standing_structure_mg": stock(last),
            "fruit_structure_mg": stock(last, "fruit"), "reserve_ch2o_mg": last["reserve_ch2o_mg"],
            "gross_ch2o_mg": cumulative_gross, "issued_organs": len(last["organs"]),
            "ripe_fruit": sum(o["kind"] == "fruit" and o["attached"] and o["ripe"] for o in last["organs"])}


class Runner:
    def __init__(self, exe, out, checks):
        self.exe, self.out, self.checks = exe, out, checks
        self.runs = {}

    def invoke(self, name, source, *extra):
        target = self.out / (name + ".csrun")
        command = [str(self.exe), "run", str(source), *map(str, extra), "--hash-every-day", "--out", str(target)]
        start = time.monotonic()
        p = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=180,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        (self.out / (name + ".stdout.txt")).write_text(p.stdout, encoding="utf-8")
        (self.out / (name + ".stderr.txt")).write_text(p.stderr, encoding="utf-8")
        record = {"command": command, "exit_code": p.returncode, "elapsed_s": time.monotonic() - start}
        save(self.out / (name + ".process.json"), record)
        self.checks.context = name
        self.checks.require("cli-success", p.returncode == 0 and not p.stderr, record)
        bundle = json.loads(target.read_text(encoding="utf-8"))
        self.checks.require("cli-stdout", json.loads(p.stdout) == bundle["closing_state"], name)
        self.runs[name] = {**record, "bundle": str(target), "sha256": digest(target)}
        return bundle

    def run(self, name, scenario):
        source = self.out / (name + ".json")
        save(source, scenario)
        b = self.invoke(name, source)
        self.runs[name]["metrics"] = audit(b, self.checks, name)
        print(f"PASS {name}: {len(b['days'])} days", flush=True)
        return b


def control(reference, *, light=230, temperature=21, hours=16, reserve=0, depth=1, absorptance=1, days=80):
    d = copy.deepcopy(reference)
    d["initial"].update(reserve_ch2o_mg=reserve, subdivision_depth=depth, par_absorptance=absorptance)
    d["days"] = d["days"][:days]
    for row in d["days"]:
        row["mean_temperature_c"] = temperature
        row["events"] = []
        row["intervals"] = [] if hours == 0 else [{"start_hour": 0, "end_hour": hours,
            "beams": [{"toward_light": [0, 0, 1], "normal_par_umol_photons_m2_s": light}]}]
    for pointer in ("/initial", "/days"):
        d["provenance"][pointer] = {
            "confidence": "D", "origin": "research/wave4/reliability_controls.py",
            "units": "Unit-coded scenario fields",
            "description": "Synthetic verification inputs; no empirical calibration or published-run claim"}
    return d


def compare_numeric(left, right, checks, group, path=""):
    if isinstance(left, dict):
        checks.require(group, left.keys() == right.keys(), path)
        for k in left:
            compare_numeric(left[k], right[k], checks, group, path + "/" + k)
    elif isinstance(left, list):
        checks.require(group, len(left) == len(right), path)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            compare_numeric(a, b, checks, group, path + f"/{i}")
    elif isinstance(left, (float, int)) and not isinstance(left, bool):
        checks.close(group, left, right)
    else:
        checks.require(group, left == right, path)


def fault_controls(bundle, checks):
    """Prove that the auditor rejects representative corrupted outputs."""
    prefix = {"scenario": bundle["scenario"], "days": bundle["days"][:2],
              "snapshots": bundle["snapshots"][:3]}
    mutations = {
        "source-unit-error": ("days", 0, "intervals", 0, "patches", 2, "assimilated_co2_umol"),
        "duplicate-maintenance": ("days", 1, "maintenance_paid_ch2o_mg"),
        "wrong-formation-cost": ("days", 0, "growth", 1, "structural_gain_dm_mg"),
        "lost-reserve": ("snapshots", 1, "reserve_ch2o_mg"),
        "wrong-ledger": ("days", 0, "ledger", "allocation_ch2o_mg"),
        "wrong-cumulative-ledger": ("snapshots", 1, "cumulative", "gross_ch2o_mg"),
    }
    outcomes = {}
    for label, path in mutations.items():
        altered = copy.deepcopy(prefix)
        target = altered
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] += 1
        try:
            audit(altered, Checks(), "injected/" + label)
        except AssertionError as exc:
            outcomes[label] = str(exc)
        checks.require("fault-detection", label in outcomes, label)
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cross-exe", type=Path)
    parser.add_argument("--refinement-depths", nargs="+", type=int,
                        help="Run only the specified 80-day spatial refinement controls")
    parser.add_argument("--audit-bundles", nargs="+", type=Path,
                        help="Audit saved bundles only; do not invoke the native program")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    # Suppress unattended crash dialogs only for this process and its children.
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    checks = Checks()
    r = Runner(args.exe.resolve(), args.out.resolve(), checks)
    report = {"scope": "software and equation verification; not empirical validation", "oracle_decimal_precision": 60,
              "tolerances": {"absolute": 1e-10, "relative": 1e-10, "area_absolute_m2": 1e-15},
              "binary": {"path": str(r.exe), "sha256": digest(r.exe)}, "runs": r.runs,
              "auditor_sha256": digest(Path(__file__))}
    try:
        if args.audit_bundles:
            for path in args.audit_bundles:
                path = path.resolve()
                b = json.loads(path.read_text(encoding="utf-8"))
                key = str(path)
                r.runs[key] = {"bundle": key, "sha256": digest(path), "metrics": audit(b, checks, path.stem)}
                print(f"PASS audit {path.name}", flush=True)
                del b
            report["status"] = "passed"
            return
        ref = json.loads((ROOT / "examples/research/w4_plant_v1.json").read_text(encoding="utf-8"))
        if args.refinement_depths:
            refinement = []
            for depth in args.refinement_depths:
                name = f"spatial-depth-{depth}"
                b = r.run(name, control(ref, depth=depth))
                refinement.append({"depth": depth, "first_day_gross_ch2o_mg": b["days"][0]["gross_ch2o_mg"],
                                   **r.runs[name]["metrics"]})
                del b
            report["spatial_refinement"] = refinement
            report["status"] = "passed"
            return
        baseline = r.run("reference", control(ref))
        report["fault_detection"] = fault_controls(baseline, checks)
        report["build"] = baseline["implementation"]["build"]
        for temp in (5.7, 12, 21, 30):
            for light in (0, 25, 230, 1000):
                name = f"grid-t{temp}-i{light}"
                r.run(name, control(ref, temperature=temp, light=light))
        for reserve in (23.133444444444443, 33.047777777777775, 42.96211111111111, 1000):
            r.run(f"reserve-{reserve:.6g}", control(ref, reserve=reserve))
        for name, options in {"no-intervals": {"hours": 0}, "dark-with-reserve": {"hours": 0, "reserve": 1000},
                              "zero-absorptance": {"absorptance": 0}, "half-absorptance": {"absorptance": .5},
                              "short-photoperiod": {"hours": 4}, "continuous-light": {"hours": 24}}.items():
            r.run(name, control(ref, **options))
        managed = control(ref)
        managed["days"][27]["events"] = [{"kind": "thin_fruit", "organ_id": 34}]
        managed["days"][9]["events"] = [{"kind": "prune_leaf", "organ_id": 6}]
        managed_bundle = r.run("prune-and-thin", managed)
        harvest = control(ref)
        harvest["days"][65]["events"] = [{"kind": "harvest_ripe_fruit", "organ_id": 34}]
        r.run("ripe-harvest", harvest)
        prune_reserve = control(ref, reserve=1000)
        prune_reserve["days"][0]["events"] = [{"kind": "prune_leaf", "organ_id": 6}]
        r.run("prune-positive-reserve", prune_reserve)
        rng = random.Random(20261203)
        variable = control(ref, reserve=40)
        for d in variable["days"]:
            d["mean_temperature_c"] = rng.choice((5.7, 12, 18, 21, 27, 30))
            d["intervals"] = [{"start_hour": j * 6, "end_hour": (j + 1) * 6,
                "beams": [{"toward_light": rng.choice(([0, 0, 1], [1, 0, 1], [-1, 1, 1])),
                           "normal_par_umol_photons_m2_s": rng.choice((0, 10, 100, 230, 700))}]} for j in range(4)]
        variable_bundle = r.run("seeded-variable-forcing", variable)
        # Metamorphic controls: equivalent representations must preserve biology.
        split = control(ref)
        for d in split["days"]:
            d["intervals"] = [{"start_hour": 2 * j, "end_hour": 2 * (j + 1),
                "beams": [{"toward_light": [0, 0, 1], "normal_par_umol_photons_m2_s": 230}]} for j in range(8)]
        split_bundle = r.run("equivalent-eight-intervals", split)
        beam_split = control(ref)
        for d in beam_split["days"]:
            d["intervals"][0]["beams"] = [{"toward_light": [0, 0, 1],
                "normal_par_umol_photons_m2_s": 115} for _ in range(2)]
        beam_bundle = r.run("equivalent-two-beams", beam_split)
        shifted = control(ref)
        for d in shifted["days"]:
            d["intervals"][0].update(start_hour=4, end_hour=20)
        shifted_bundle = r.run("equivalent-clock-shift", shifted)
        for name, b in (("interval-splitting", split_bundle), ("beam-splitting", beam_bundle),
                        ("clock-shift", shifted_bundle)):
            checks.context = name
            compare_numeric(baseline["snapshots"], b["snapshots"], checks, name)
        repeat = r.invoke("variable-repeat", args.out / "seeded-variable-forcing.json")
        checks.require("determinism", variable_bundle == repeat, "repeat run differs")
        for case, b in (("seeded-variable-forcing", variable_bundle), ("prune-and-thin", managed_bundle)):
            prefix = r.invoke(case + "-prefix", args.out / (case + ".json"), "--days", 37)
            restored = r.invoke(case + "-resumed", args.out / (case + "-prefix.csrun"), "--days", 80)
            checks.require("restart", restored == b, case)
            checks.require("restart-prefix", prefix["snapshots"] == b["snapshots"][:38], case)
        prescribed = copy.deepcopy(variable)
        prescribed["initial"]["light_mode"] = "prescribed-absorbed"
        for forcing, day in zip(prescribed["days"], variable_bundle["days"], strict=True):
            forcing["intervals"] = [{"start_hour": v["start_hour"], "end_hour": v["end_hour"],
                "patches": [{k: p[k] for k in PATCH_FIELDS} for p in v["patches"]]} for v in day["intervals"]]
        replay = r.run("variable-prescribed-replay", prescribed)
        checks.require("provider-equivalence", replay["snapshots"] == variable_bundle["snapshots"], "provider state mismatch")
        # Spatial refinement is measured, not declared converged from passing accounting.
        refinement = []
        for depth in (0, 1, 2, 3):
            b = baseline if depth == 1 else r.run(f"spatial-depth-{depth}", control(ref, depth=depth))
            refinement.append({"depth": depth, "first_day_gross_ch2o_mg": b["days"][0]["gross_ch2o_mg"],
                               **r.runs["reference" if depth == 1 else f"spatial-depth-{depth}"]["metrics"]})
        fixed_refinement = []
        for depth in range(6):
            b = r.run(f"fixed-opening-depth-{depth}", control(ref, depth=depth, days=1))
            fixed_refinement.append({"depth": depth, "gross_ch2o_mg": b["days"][0]["gross_ch2o_mg"]})
        report["spatial_refinement"] = refinement
        report["fixed_opening_refinement"] = fixed_refinement
        # Frozen-state source response avoids confounding light with architecture/feedback changes.
        response = []
        for light in (0, 1, 10, 25, 100, 230, 500, 1000, 2000):
            b = r.run(f"fixed-opening-light-{light}", control(ref, light=light, days=1))
            response.append({"irradiance": light, "gross_ch2o_mg": b["days"][0]["gross_ch2o_mg"]})
        checks.require("source-monotonicity", all(a["gross_ch2o_mg"] < b["gross_ch2o_mg"]
            for a, b in zip(response[:-1], response[1:], strict=True)), response)
        checks.require("source-concavity", all(
            (b["gross_ch2o_mg"] - a["gross_ch2o_mg"]) / (b["irradiance"] - a["irradiance"]) >=
            (c["gross_ch2o_mg"] - b["gross_ch2o_mg"]) / (c["irradiance"] - b["irradiance"])
            for a, b, c in zip(response[:-2], response[1:-1], response[2:], strict=True)), response)
        report["fixed_opening_light_response"] = response
        if args.cross_exe:
            cross_dir = args.out / "cross-compiler"
            cross_dir.mkdir()
            cross = Runner(args.cross_exe.resolve(), cross_dir, checks)
            report["cross_binary"] = {"path": str(cross.exe), "sha256": digest(cross.exe), "runs": cross.runs}
            for name, b in (("reference", baseline), ("seeded-variable-forcing", variable_bundle), ("prune-and-thin", managed_bundle)):
                other = cross.invoke(name, (args.out / (name + ".json")).resolve())
                audit(other, checks, "cross/" + name)
                compare_numeric(b["snapshots"], other["snapshots"], checks, "cross-compiler")
        report["status"] = "passed"
    except Exception as exc:
        report["status"] = "failed"
        report["failure"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        report["checks"] = dict(checks.counts)
        report["maximum_error_as_fraction_of_tolerance"] = checks.max_scaled_error
        save(args.out / "report.json", report)
    print(f"PASS {len(r.runs)} CLI runs; {sum(checks.counts.values()):,} independent assertions", flush=True)


if __name__ == "__main__":
    main()
