"""Independent read-only audit of the actual W4 depth-1 execution and report."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from decimal import Decimal
from functools import lru_cache
from pathlib import Path, PurePosixPath

HORIZON = 80
REVISION = "93eee1d7aa49cd5258d836703181a02275f51895"
BINARIES = {
    "msvc 19.51.36263.0": "7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508",
    "clang-cl 23.1.7": "de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88",
}
GROUPS = {"root": (1.39, .01), "stem": (1.45, .015), "leaf": (1.39, .03),
          "truss_support": (1.45, .015), "fruit": (1.37, .01)}
REASONS = {"thin_fruit": "management", "prune_leaf": "management",
           "harvest_ripe_fruit": "harvest", "natural_shedding": "shedding"}
TREATMENTS = ("REF", "SHA", "LOD")
OPERATORS = ("D0S0", "D0S1", "D1S0", "D1S1")
PILOT = "CTRLPLANT-REF-D1S1"
CASES = {f"CTRLPLANT-{treatment}-{ops}" for treatment in TREATMENTS for ops in OPERATORS}
TOOLING_ONLY = ("source_rule", "incident_par_mj_m2", "beer_intercepted_par_mj_per_plant",
                "beer_model_gross_ch2o_mg", "leaf_model_gross_ch2o_mg", "beer_opening_lamina_area_m2")
ENERGY_PER_MOL = sum(Decimal(fraction) / Decimal(wavelength) for fraction, wavelength in
                     ((".12", "450e-9"), (".09", "550e-9"), (".79", "660e-9")))
ENERGY_PER_MOL *= Decimal("6.02214076e23") * Decimal("6.62607015e-34") * Decimal("299792458e-6")
QUANTUM_SLOPE = float(Decimal("1e6") * Decimal(".06") * Decimal(".044010") * Decimal(".682") / ENERGY_PER_MOL)
CONTEXT = ""


def require(condition, label):
    if not condition:
        raise ValueError(f"{CONTEXT}: {label}")


def close(actual, expected, label):
    require(type(actual) in (int, float) and math.isfinite(actual) and math.isfinite(expected)
            and abs(actual - expected) <= 1e-10 + 1e-10 * max(abs(actual), abs(expected)),
            f"{label}: {actual!r} vs {expected!r}")


def safe_path(root, relative):
    fragments = PurePosixPath(relative)
    require(fragments.as_posix() == relative and not fragments.is_absolute()
            and ".." not in fragments.parts and "\\" not in relative and ":" not in relative,
            f"unsafe evidence path {relative!r}")
    path = root.joinpath(*fragments.parts)
    require(path.resolve() == path and path.is_file() and path.stat().st_nlink == 1,
            f"missing or aliased file {relative!r}")
    return path


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def identity(build):
    require(build["source_revision"] == REVISION and BINARIES[build["compiler"]] == build["executable_sha256"],
            "unverified native executable identity")
    return build["compiler"], build["executable_sha256"]


def load_receipts(root, manifest):
    receipts, planned = {}, 0
    for designed, reference in zip(manifest["plan"], manifest["runs"], strict=True):
        if isinstance(reference, dict):
            planned += 1
            require(reference == designed, "active planned entry differs from frozen plan")
            continue
        path = safe_path(root, reference)
        require(file_hash(path) == manifest["receipt_sha256"][reference], f"receipt hash mismatch for {reference}")
        run = read_json(path)
        key = run["run_id"]
        require(key == designed["run_id"] and key not in receipts and run["synthetic"] is False
                and run["schema_version"] == "controlled-run-receipt-1", f"wrong receipt identity for {reference}")
        require(all(run[field] == designed[field] for field in ("case_id", "depth", "mode", "depends_on"))
                and run["depth"] == 1, f"invalid run design {key}")
        actual = identity(run["build"])
        expected = manifest["cross_build"] if run["mode"] == "cross-compiler" else manifest["build"]
        require(actual == identity(expected), f"run uses unpinned compiler {key}")
        receipts[key] = run
    return receipts, planned


class Archives:
    def __init__(self, root):
        self.root = root
        self.verified = {}

    def bytes(self, artifact):
        path = safe_path(self.root, artifact["path"])
        require(path.stat().st_size == artifact["size_bytes"], f"stored size mismatch for {path.name}")
        require(artifact.get("compression") == "gzip" and
                path.name == f"{artifact['raw_sha256']}.csrun.gz", f"archive layout mismatch for {path.name}")
        require(artifact["raw_size_bytes"] <= 128 * 1024**2, "bundle exceeds the explicit depth-1 audit size ceiling")
        if path not in self.verified:
            require(file_hash(path) == artifact["sha256"], f"stored digest mismatch for {path.name}")
            with gzip.open(path, "rb") as stream:
                raw = stream.read(artifact["raw_size_bytes"] + 1)
            require(len(raw) == artifact["raw_size_bytes"] and hashlib.sha256(raw).hexdigest() == artifact["raw_sha256"],
                    f"decompressed identity differs for {path.name}")
            self.verified[path] = artifact.copy()
            return raw
        require(self.verified[path] == artifact, f"conflicting archive metadata for {path.name}")
        with gzip.open(path, "rb") as stream:
            return stream.read(artifact["raw_size_bytes"])

    def records(self, run):
        return json.loads(self.bytes(run["artifacts"]["bundle"]))


def group(organ):
    return {"cotyledon": "leaf", "internode": "stem"}.get(organ["kind"], organ["kind"])


def stocks(snapshot):
    inventory = {name: 0. for name in GROUPS}
    fruit = []
    for organ in snapshot["organs"]:
        if organ["attached"]:
            inventory[group(organ)] += organ["structural_dm_mg"]
            if organ["kind"] == "fruit":
                fruit.append(organ)
    return inventory, fruit


@lru_cache(maxsize=16384)
def rate(par):
    alpha = Decimal(".06") * Decimal(str(par))
    q1 = Decimal(27) + alpha
    return float((q1 - (q1 * q1 - Decimal("2.8") * Decimal(27) * alpha).sqrt()) / Decimal("1.4"))


def source_check(day, forcing, area, capacity, budget, source):
    stress = max(0., min(1., (1.3 - budget / capacity) / .6))
    close(day["remaining_photosynthesis_fraction"], stress, "opening feedback")
    close(day["opening_lamina_area_m2"], area, "opening lamina stock")
    joules = float(ENERGY_PER_MOL) * 3600e-6 * math.fsum(
        (interval["end_hour"] - interval["start_hour"]) *
        math.fsum(beam["normal_par_umol_photons_m2_s"] for beam in interval["beams"])
        for interval in forcing["intervals"])
    intercepted = joules / 35 * -math.expm1(-.65 * 35 * area)
    alternate = QUANTUM_SLOPE * intercepted
    leaf = []
    for time in day["intervals"]:
        duration_s = (time["end_hour"] - time["start_hour"]) * 3600
        for patch in time["patches"]:
            assimilation = rate(patch["absorbed_par_umol_photons_m2_s"]) * stress * duration_s * patch["active_area_m2"]
            close(patch["assimilated_co2_umol"], assimilation, "patch CO₂ in µmol")
            close(patch["assimilated_co2_mg"], assimilation * .044010, "patch CO₂ in mg")
            amount = assimilation * .03001482
            close(patch["gross_ch2o_mg"], amount, "patch CH₂O in mg")
            leaf.append(amount)
    modeled = math.fsum(leaf)
    selected = alternate if source == "linear-beer-quantum-slope" else modeled
    expected = {"incident_par_mj_m2": joules, "beer_intercepted_par_mj_per_plant": intercepted,
                "beer_model_gross_ch2o_mg": alternate, "leaf_model_gross_ch2o_mg": modeled,
                "gross_ch2o_mg": selected}
    for key, quantity in expected.items():
        close(day[key], quantity, key)
    return expected


def ledger_flux(ledger):
    fields = {"selected_gross_ch2o_mg": ledger["gross_ch2o_mg"],
              "maintenance_paid_ch2o_mg": ledger["maintenance_paid_ch2o_mg"],
              "maintenance_unpaid_ch2o_mg": ledger["maintenance_unpaid_ch2o_mg"],
              "allocation_ch2o_mg": ledger["allocation_ch2o_mg"]}
    gain = ledger["structural_gain"]
    fields |= {f"structural_gain_{key}": amount for key, amount in gain.items()}
    fields["structural_gain_total_dm_mg"] = math.fsum(gain.values())
    for reason in REASONS.values():
        entry = ledger[reason]
        fields[f"export_{reason}_reserve_ch2o_mg"] = entry["reserve_ch2o_mg"]
        fields[f"export_{reason}_total_dm_mg"] = math.fsum(entry["structure"].values())
        fields |= {f"export_{reason}_{key}": value for key, value in entry["structure"].items()}
    return fields


def audit_day(day, before, after, forcing, source):
    start = {o["id"]: o for o in before["organs"]}
    end = {o["id"]: o for o in after["organs"]}
    open_events = {event["organ_id"] for event in forcing["events"]}
    opening = [o for o in start.values() if o["attached"] and o["id"] not in open_events]
    biomass = math.fsum(o["structural_dm_mg"] for o in opening)
    opening_total = math.fsum(o["structural_dm_mg"] for o in start.values() if o["attached"])
    area = math.fsum(o["structural_dm_mg"] for o in opening if group(o) == "leaf") * 21.72114e-6
    stock = before["reserve_ch2o_mg"]
    budget = stock * biomass / opening_total
    close(day["opening_reserve_ch2o_mg"], stock, "prior closing reserve")
    close(day["post_management_reserve_ch2o_mg"], budget, "post-management reserve")
    light = source_check(day, forcing, area, .2 * biomass, budget, source)
    requested = math.fsum(o["structural_dm_mg"] * GROUPS[group(o)][1] for o in opening)
    requested *= 2 ** ((forcing["mean_temperature_c"] - 25) / 10)
    requested *= 1 - math.exp(-6.6 * math.fsum(before["relative_growth_rates_per_day"]))
    paid = min(requested, light["gross_ch2o_mg"])
    close(day["maintenance_requested_ch2o_mg"], requested, "maintenance requested")
    close(day["maintenance_paid_ch2o_mg"], paid, "maintenance paid")
    close(day["maintenance_unpaid_ch2o_mg"], requested - paid, "maintenance unpaid")
    gains = Counter()
    allocs = []
    growth = {row["organ_id"]: row for row in day["growth"]}
    require(len(growth) == len(day["growth"]) and growth.keys() == start.keys(), "missing or repeated growth row")
    for identifier, row in growth.items():
        organ = start[identifier]
        gain = row["allocation_ch2o_mg"] / GROUPS[group(organ)][0]
        close(row["structural_gain_dm_mg"], gain, "organ structural formation")
        if identifier in open_events or not organ["attached"]:
            require(gain == 0 and row["eligible_gain_dm_mg"] == 0 and row["demand_ch2o_mg"] == 0,
                    "detached organ charged demand or allocation")
        gains[group(organ)] += gain
        allocs.append(row["allocation_ch2o_mg"])
    allocation = math.fsum(allocs)
    close(allocation, day["total_allocation_ch2o_mg"], "whole-plant allocation")
    close(day["pre_shedding_reserve_ch2o_mg"] + day["reserve_exhaustion_roundoff_ch2o_mg"],
          budget + light["gross_ch2o_mg"] - paid - allocation, "common carbohydrate pool")

    exported, reserve_exported, removed = Counter(), Counter(), set()
    for event in day["events"]:
        kind, identifier = event["kind"], event["organ_id"]
        if kind not in REASONS:
            continue
        o = start[identifier]
        require(identifier not in removed and o["attached"] and not end[identifier]["attached"]
                and end[identifier]["removal_day"] == day["day"], "duplicate or uncommitted export")
        removed.add(identifier)
        reason = REASONS[kind]
        taken = o["structural_dm_mg"] + (growth[identifier]["structural_gain_dm_mg"] if reason == "shedding" else 0)
        pool_mass = biomass + math.fsum(gains.values()) if reason == "shedding" else opening_total
        pool_reserve = day["pre_shedding_reserve_ch2o_mg"] if reason == "shedding" else stock
        close(event["exported_structural_dm_mg"], taken, "event export from organ stock")
        close(event["exported_reserve_ch2o_mg"], pool_reserve * taken / pool_mass, "event proportional reserve export")
        close(end[identifier]["exported_structural_dm_mg"], taken, "export tombstone")
        exported[reason, group(o)] += taken
        reserve_exported[reason] += event["exported_reserve_ch2o_mg"]
    delivered = [{"kind": e["kind"], "organ_id": e["organ_id"]} for e in day["events"]
                 if e["kind"] in REASONS and e["kind"] != "natural_shedding"]
    require(delivered == forcing["events"], "scheduled event absent or delivered more than once")
    old, _ = stocks(before)
    new, _ = stocks(after)
    flux = ledger_flux(day["ledger"])
    for category in GROUPS:
        close(flux[f"structural_gain_{category}_dm_mg"], gains[category], "daily structural gain")
        for reason in set(REASONS.values()):
            close(flux[f"export_{reason}_{category}_dm_mg"], exported[reason, category], "daily structural export")
        close(old[category] + gains[category],
              new[category] + math.fsum(exported[reason, category] for reason in set(REASONS.values())),
              "daily structural balance")
    close(after["reserve_ch2o_mg"] + paid + allocation + math.fsum(reserve_exported.values()),
          stock + light["gross_ch2o_mg"], "daily carbohydrate balance")
    for reason in set(REASONS.values()):
        close(flux[f"export_{reason}_reserve_ch2o_mg"], reserve_exported[reason], "daily reserve export")
    for field, value in (("selected_gross_ch2o_mg", light["gross_ch2o_mg"]), ("allocation_ch2o_mg", allocation),
                         ("maintenance_paid_ch2o_mg", paid), ("maintenance_unpaid_ch2o_mg", requested - paid)):
        close(flux[field], value, f"daily ledger {field}")
    flux |= {field: light[field] for field in TOOLING_ONLY[1:5]}
    flux |= {"maintenance_requested_ch2o_mg": requested, "scheduled_delivery_count": len(delivered)}
    diagnostics = {field: day[field] for field in ("opening_reserve_ch2o_mg", "post_management_reserve_ch2o_mg",
                   "pre_shedding_reserve_ch2o_mg", "reserve_exhaustion_roundoff_ch2o_mg", "opening_lamina_area_m2",
                   "remaining_photosynthesis_fraction")}
    diagnostics |= {"opening_structure_dm_mg": opening_total, "post_management_structure_dm_mg": biomass}
    return flux, diagnostics


def build_row(snapshot, totals, flux, diagnostics):
    material, fruit = stocks(snapshot)
    return ({f"attached_{category}_dm_mg": value for category, value in material.items()} |
            {"attached_structure_dm_mg": math.fsum(material.values()),
             "attached_plus_removed_fruit_dm_mg": material["fruit"] + math.fsum(
                 totals[f"export_{reason}_fruit_dm_mg"] for reason in set(REASONS.values())),
             "attached_fruit_count": len(fruit), "ripe_attached_fruit_count": sum(o["ripe"] for o in fruit),
             "closing_reserve_ch2o_mg": snapshot["reserve_ch2o_mg"]} |
            {f"cumulative_{field}": value for field, value in totals.items()} | flux | diagnostics)


def trajectory(bundle, receipt):
    identifier = receipt["case_id"]
    scenario, snapshots, days = bundle["scenario"], bundle["snapshots"], bundle["days"]
    require(scenario["case_id"] == identifier and bundle["case_id"] == identifier
            and bundle["case_sha256"] == receipt["case_sha256"] and bundle["committed_day"] == HORIZON
            and bundle["subdivision_depth"] == 1 and bundle["forcing_horizon"] == HORIZON
            and bundle["closing_state"] == snapshots[-1] and len(snapshots) == len(bundle["daily_hashes"]) == HORIZON + 1,
            "direct bundle identity or complete horizon mismatch")
    source = "linear-beer-quantum-slope" if identifier.endswith("S0") else "patch-leaf-response"
    demand = "absolute-headroom" if identifier[-3] == "0" else "daily-increment"
    require(bundle["source_rule"] == scenario["source_rule"] == source
            and bundle["demand_rule"] == scenario["demand_rule"] == demand, "case operator or selected source differs")
    for dat, forcing in enumerate(scenario["days"], 1):
        dose = 115. if "-SHA-" in identifier else 230.
        intervention = [{"kind": "thin_fruit", "organ_id": 34}] if "-LOD-" in identifier and dat == 28 else []
        require(forcing == {"day": dat, "mean_temperature_c": 21., "events": intervention,
                "intervals": [{"start_hour": 0., "end_hour": 16., "beams": [
                    {"toward_light": [0., 0., 1.], "normal_par_umol_photons_m2_s": dose}]}]},
                f"DAT {dat} differs from preregistered treatment forcing")
    build = bundle["implementation"]["build"]
    require(REVISION.startswith(build["git_hash"]) and build["compiler"] == receipt["build"]["compiler"]
            and not build["git_dirty"], "direct archive build differs from accepted receipt")
    initial = snapshots[0]
    opening, fruit = stocks(initial)
    for category, expected in (("root", 148.715 / 9), ("stem", 82.5), ("leaf", 66.215),
                               ("truss_support", 0), ("fruit", 0)):
        close(opening[category], expected, "canonical transplant class inventory")
    require(not fruit and initial["reserve_ch2o_mg"] == 0
            and initial["relative_growth_rates_per_day"] == [0] * 5, "canonical transplant material state differs")
    zero_flux = dict.fromkeys(ledger_flux(initial["cumulative"]) | {
        "incident_par_mj_m2": 0, "beer_intercepted_par_mj_per_plant": 0, "beer_model_gross_ch2o_mg": 0,
        "leaf_model_gross_ch2o_mg": 0, "maintenance_requested_ch2o_mg": 0, "scheduled_delivery_count": 0}, 0)
    total_flux = dict(zero_flux)
    opening_total = math.fsum(opening.values())
    require(len(days) == HORIZON and len(scenario["days"]) == HORIZON, "incomplete daily diagnostics")
    rows = [build_row(initial, total_flux, zero_flux, {"opening_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
          "post_management_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
          "opening_structure_dm_mg": opening_total, "opening_lamina_area_m2": opening["leaf"] * 21.72114e-6})]
    exports = set(REASONS.values())
    for dat, (before, day, after, forced) in enumerate(zip(snapshots[:-1], days, snapshots[1:], scenario["days"],
                                                           strict=True), 1):
        require((before["day"], day["day"], after["day"], forced["day"]) == (dat - 1, dat, dat, dat),
                "uncommitted, unordered or duplicate daily record")
        flux, diagnostics = audit_day(day, before, after, forced, bundle["source_rule"])
        for field in total_flux:
            total_flux[field] += flux[field]
        for field, value in ledger_flux(after["cumulative"]).items():
            close(value, total_flux[field], f"DAT {dat} serialized cumulative {field}")
        attached, _ = stocks(after)
        for group_name in GROUPS:
            removed = math.fsum(total_flux[f"export_{reason}_{group_name}_dm_mg"] for reason in exports)
            close(attached[group_name] + removed, opening[group_name] + total_flux[f"structural_gain_{group_name}_dm_mg"],
                  f"DAT {dat} structural prefix {group_name}")
        charge = total_flux["maintenance_paid_ch2o_mg"] + total_flux["allocation_ch2o_mg"] + math.fsum(
            total_flux[f"export_{reason}_reserve_ch2o_mg"] for reason in exports)
        close(after["reserve_ch2o_mg"] + charge, initial["reserve_ch2o_mg"] + total_flux["selected_gross_ch2o_mg"],
              f"DAT {dat} carbohydrate prefix")
        rows.append(build_row(after, total_flux, flux, diagnostics))
    return rows



def match_numerics(actual, expected, label):
    require(type(actual) is type(expected), f"numeric type or discrete type differs at {label}")
    if isinstance(expected, float):
        close(actual, expected, label)
    elif isinstance(expected, dict):
        require(actual.keys() == expected.keys(), f"keys differ at {label}")
        for key in expected:
            match_numerics(actual[key], expected[key], f"{label}.{key}")
    elif isinstance(expected, list):
        require(len(actual) == len(expected), f"length differs at {label}")
        for index, (left, right) in enumerate(zip(actual, expected, strict=True)):
            match_numerics(left, right, f"{label}[{index}]")
    else:
        require(actual == expected, f"discrete value differs at {label}")


def check_controls(bundle, direct, related, archives, receipts):
    day_count = Counter()
    direct_hash = direct["artifacts"]["bundle"]["raw_sha256"]
    for run in related:
        mode = run["mode"]
        if mode in ("direct", "preflight"):
            continue
        target = run["target_day"]
        identity_run = run["artifacts"]["bundle"]["raw_sha256"]
        if mode == "noop":
            checkpoint = receipts[run["checkpoint_run_id"]]
            require(identity_run == checkpoint["artifacts"]["bundle"]["raw_sha256"], "no-op raw bytes differ")
        elif mode == "repeat" or (mode == "continuation" and target == HORIZON):
            require(identity_run == direct_hash, "same-build complete raw bundle differs")
        elif mode in ("checkpoint", "continuation"):
            prefix = archives.records(run)
            require(prefix["snapshots"] == bundle["snapshots"][:target + 1]
                    and prefix["daily_hashes"] == bundle["daily_hashes"][:target + 1]
                    and prefix["days"] == bundle["days"][:target]
                    and prefix["closing_state"] == bundle["snapshots"][target], "same-build prefix differs")
        elif mode == "plant-v1":
            prior = archives.records(run)
            require(prior["snapshots"] == bundle["snapshots"] and prior["daily_hashes"] == bundle["daily_hashes"],
                    "plant-v1 snapshots or hashes differ")
            require(prior["days"] == [{k: v for k, v in day.items() if k not in TOOLING_ONLY}
                    for day in bundle["days"]], "plant-v1 diagnostics differ from the controlled projection")
            require(prior["implementation"]["resolved_parameters"] == bundle["implementation"]["resolved_parameters"],
                    "plant-v1 resolved plant vector differs")
        elif mode == "cross-compiler":
            cross = archives.records(run)
            for field in ("snapshots", "days", "closing_state", "daily_hashes"):
                match_numerics(cross[field], bundle[field], field)
            require(cross["scenario"] == bundle["scenario"] and cross["case_sha256"] == bundle["case_sha256"],
                    "cross-compiler input identity differs")
        else:
            raise ValueError(f"{CONTEXT}: unknown control mode {mode}")
        if mode == "noop" or mode == "repeat" or (mode == "continuation" and target == HORIZON):
            archives.bytes(run["artifacts"]["bundle"])
        day_count[mode] += 1
    return day_count


def prefix_fingerprints(bundle, horizon):
    return {field: hashlib.sha256(json.dumps(bundle[field][:length], sort_keys=True).encode()).hexdigest()
            for field, length in (("snapshots", horizon + 1), ("daily_hashes", horizon + 1), ("days", horizon))}


def preflight(bundle, receipt, archives):
    archive = archives.records(receipt)
    require(archive["committed_day"] == 27 and archive["case_sha256"] == bundle["case_sha256"]
            and archive["scenario"] == bundle["scenario"]
            and prefix_fingerprints(archive, 27) == prefix_fingerprints(bundle, 27),
            "REF preflight differs from its direct DAT 0-27 prefix")
    opening = archive["closing_state"]
    organs = {item["id"]: item for item in opening["organs"]}
    target, truss, stem = organs[34], organs[18], organs[16]
    require((target["kind"], target["axis_id"], target["rank"], target["slot"], target["parent_id"],
             target["birth_day"], target["attached"], target["ripe"]) == ("fruit", 0, 6, 1, 18, 25, True, False)
            and target["structural_dm_mg"] > 0
            and (truss["kind"], truss["parent_id"], truss["attached"]) == ("truss_support", 16, True)
            and (stem["kind"], stem["axis_id"], stem["rank"], stem["attached"]) == ("internode", 0, 6, True),
            "fruit 34 fails the DAT-27 lineage or positive-stock gate")
    require([(day["day"], e["organ_id"]) for day in archive["days"] for e in day["events"]
             if e["kind"] == "fruit_set" and e["organ_id"] == 34] == [(25, 34)], "fruit 34 set timing differs")
    return {"prefix": prefix_fingerprints(archive, 27), "fruit_dm_mg": target["structural_dm_mg"],
            "reserve_ch2o_mg": opening["reserve_ch2o_mg"]}


def load_export(bundle, reference):
    require(prefix_fingerprints(bundle, 27) == reference["prefix"], "LOD and matched REF DAT 0-27 prefixes differ")
    removals = [(day["day"], event) for day in bundle["days"] for event in day["events"]
                if event["kind"] == "thin_fruit"]
    require(len(removals) == 1 and removals[0][0] == 28 and removals[0][1]["organ_id"] == 34,
            "fruit 34 was not thinned once at DAT 28")
    event = removals[0][1]
    close(event["exported_structural_dm_mg"], reference["fruit_dm_mg"], "LOD fruit stock")
    before = bundle["snapshots"][27]
    close(event["exported_reserve_ch2o_mg"],
          reference["reserve_ch2o_mg"] * reference["fruit_dm_mg"] / math.fsum(stocks(before)[0].values()),
          "LOD export share of opening reserve")
    for snapshot in bundle["snapshots"][28:]:
        fruit = [o for o in snapshot["organs"] if (o["parent_id"], o["slot"]) == (18, 1)]
        require(len(fruit) == 1 and fruit[0]["id"] == 34 and fruit[0]["removal_day"] == 28
                and fruit[0]["structural_dm_mg"] == 0 and not fruit[0]["attached"],
                "fruit 34 tombstone or slot did not persist")
    return {"fruit_dm_mg": event["exported_structural_dm_mg"], "reserve_ch2o_mg": event["exported_reserve_ch2o_mg"]}


def check_events(report_rows, bundle, case_id):
    projected = []
    for day, after in zip(bundle["days"], bundle["snapshots"][1:], strict=True):
        organs = {o["id"]: o for o in after["organs"]}
        for event in day["events"]:
            organ = organs[event["organ_id"]]
            projected.append({"dat": day["day"], "organ_kind": organ["kind"], **event,
                              **{key: organ[key] for key in ("parent_id", "axis_id", "rank", "slot")}})
    actual = [{k: v for k, v in row.items() if k not in ("case_id", "depth", "status", "synthetic")}
              for row in report_rows if row["case_id"] == case_id and row["depth"] == 1]
    match_numerics(actual, projected, "ordered report event history")
    return len(projected)


def contrast_expectations(endpoint, field):
    design = {}
    for treatment in TREATMENTS:
        key = {op: f"CTRLPLANT-{treatment}-{op}" for op in OPERATORS}
        y00, y01, y10, y11 = (key[op] for op in OPERATORS)
        design[f"{treatment} S at D0"] = ((y01, 1), (y00, -1))
        design[f"{treatment} S at D1"] = ((y11, 1), (y10, -1))
        design[f"{treatment} D at S0"] = ((y10, 1), (y00, -1))
        design[f"{treatment} D at S1"] = ((y11, 1), (y01, -1))
        design[f"{treatment} D by S"] = ((y11, 1), (y10, -1), (y01, -1), (y00, 1))
    for op in OPERATORS:
        for treatment in ("SHA", "LOD"):
            design[f"{treatment} − REF at {op}"] = ((f"CTRLPLANT-{treatment}-{op}", 1), (f"CTRLPLANT-REF-{op}", -1))
    values = {}
    for key, terms in design.items():
        values[key] = (sum(sign * endpoint[case_id][field] for case_id, sign in terms)
                       if all(case_id in endpoint for case_id, _ in terms) else None)
    return values, design


def check_tables(report, rows_by_case, depth1_cases):
    day_rows = {(row["case_id"], row["dat"]): row for row in report["days"] if row["depth"] == 1}
    ends = {(row["case_id"], row["metric"]): row for row in report["dat80_endpoints"] if row["depth"] == 1}
    endpoints = {key: values[-1] for key, values in rows_by_case.items()}
    keys = set(next(iter(endpoints.values())))
    metrics = {key for key in keys if key.startswith(("attached_", "ripe_attached_", "cumulative_", "closing_reserve"))}
    require(len(metrics) == 47 and metrics == report["estimand_units"].keys(), "estimand catalog differs")
    for field in metrics:
        symbol = {"count": "count per plant", "dm_mg": "mg structural DM per plant",
                  "ch2o_mg": "mg CH\u2082O per plant", "mj_m2": "MJ PAR m\u207b\u00b2",
                  "mj_per_plant": "MJ PAR per plant"}
        unit, = [name for ending, name in symbol.items() if field.endswith(ending)]
        require(report["estimand_units"][field] == unit, f"incorrect units for {field}")
    require(len(day_rows) == len(report["days"]) == len(depth1_cases) * 81,
            "daily row coverage differs from verified cases")
    require(len(ends) == 12 * 47, "depth-1 endpoint matrix is incomplete or duplicated")
    for case_id in CASES:
        if case_id not in depth1_cases:
            require(all(ends[case_id, metric]["value"] is None and ends[case_id, metric]["status"] == "inconclusive"
                        for metric in metrics), "missing coarse endpoint appears measured")
            continue
        for dat, expected in enumerate(rows_by_case[case_id]):
            observed = day_rows[case_id, dat]
            require(observed["status"] == "valid" and not observed["synthetic"], "native row reported with wrong status")
            require(expected.keys() == observed.keys() - {"case_id", "depth", "dat", "status", "synthetic"},
                    "daily metric coverage differs")
            for key, quantity in expected.items():
                close(observed[key], quantity, f"{case_id} DAT {dat} {key}")
        for field in metrics:
            observed = ends[case_id, field]
            require(observed["status"] == "valid" and observed["unit"] == report["estimand_units"][field],
                    "endpoint validation or units differ")
            close(observed["value"], endpoints[case_id][field], f"{case_id} DAT 80 {field}")
    effects = {(row["metric"], row["contrast"]): row for row in report["contrasts"] if row["depth"] == 1}
    require(len(effects) == 47 * 23, "depth-1 effect matrix is incomplete or duplicated")
    valid_effects = 0
    for field in sorted(metrics):
        expected, design = contrast_expectations(endpoints, field)
        for label, amount in expected.items():
            row = effects[field, label]
            require(row["unit"] == report["estimand_units"][field]
                    and [(term["case_id"], term["weight"]) for term in row["operands"]] == list(design[label]),
                    "contrast units or signed operand weights differ")
            if amount is None:
                require(row["value"] is None and row["status"] == "inconclusive", "missing contrast appears measured")
                continue
            require(row["status"] == "valid", "complete independent contrast was marked unavailable")
            close(row["value"], amount, f"{field} {label}")
            if label.endswith(" D by S"):
                treatment = label[:3]
                source = expected[f"{treatment} S at D1"] - expected[f"{treatment} S at D0"]
                demand = expected[f"{treatment} D at S1"] - expected[f"{treatment} D at S0"]
                close(row["interaction_via_source_effects"], source, "interaction via source effects")
                close(row["interaction_via_demand_effects"], demand, "interaction via demand effects")
            valid_effects += 1
    finer = [row for table in ("contrasts", "dat80_endpoints") for row in report[table] if row["depth"] in (4, 5)]
    require(len(finer) == 2 * (12 + 23) * 47 and
            all(r["status"] == "inconclusive" and r["value"] is None for r in finer), "missing finer estimates report values")
    require(len(report["refinement"]) == 35 * 47 and all(row["status"] == "inconclusive"
            and row["depth4"] is None and row["depth5"] is None and row["magnitude_pass"] is None
            and row["direction_pass"] is None for row in report["refinement"]), "missing finer pair classified as tested")
    return valid_effects


def check_exports(report_root, report):
    for filename, key in (("days.csv", "days"), ("endpoints.csv", "dat80_endpoints"),
                          ("contrasts.csv", "contrasts"), ("refinement.csv", "refinement"), ("events.csv", "events")):
        with (report_root / filename).open(encoding="utf-8", newline="") as stream:
            records = list(csv.DictReader(stream))
        require(len(records) == len(report[key]), f"CSV output row count differs in {filename}")
        for got, known in zip(records, report[key], strict=True):
            for field in got:
                value = known.get(field)
                rendered = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else (
                    "" if value is None else str(value)
                )
                require(got[field] == rendered, f"CSV output differs from verified JSON in {filename}:{field}")
    html = (report_root / "index.html").read_text(encoding="utf-8")
    require("Archived experiment evidence" in html and "Depth 1 exploration and regression" in html
            and "whole-trajectory agreement require separate evidence" in html, "HTML coverage or scope missing")
    for row in report["dat80_endpoints"] + report["contrasts"]:
        if row["depth"] == 1 and row["value"] is not None:
            value = format(row["value"], ".12g") if isinstance(row["value"], float) else str(row["value"])
            require(f"<td>{value}</td>" in html, "HTML lacks a measured coarse endpoint or contrast")


def execute(manifest_path, report_root, pilot, artifact_root=None):
    global CONTEXT
    root = artifact_root.resolve() if artifact_root else manifest_path.resolve().parent
    CONTEXT = str(root)
    manifest = read_json(manifest_path)
    require(manifest["schema_version"] == "controlled-experiment-1" and manifest["synthetic"] is False,
            "expected actual controlled experiment manifest")
    report = read_json(report_root / "report.json")
    require(report["schema_version"] == "controlled-report-1" and report["synthetic"] is False,
            "expected actual controlled report")
    require(identity(report["build"]) == identity(manifest["build"]), "report primary build identity differs")
    for build in (manifest["build"], manifest["cross_build"]):
        if build is not None:
            compiler, sha = identity(build)
            require(file_hash(Path(build["executable_path"])) == sha, f"verified {compiler} executable bytes differ")
    receipts, planned = load_receipts(root, manifest)
    wanted = {PILOT} if pilot else CASES
    measured = {rec["case_id"] for rec in receipts.values()
                if rec["status"] == "completed" and rec["validation"]["status"] == "valid" and rec["mode"] == "direct"}
    require(measured == wanted, f"direct case coverage differs: {sorted(measured)}")
    if not pilot:
        require(planned == 0, "depth-1 matrix still includes planned receipts")
    archives = Archives(root)
    event_count, days_by_case, refs, removals, controls = 0, {}, {}, {}, Counter()
    for case_id in sorted(wanted, key=lambda identifier: ("-LOD-" in identifier, identifier)):
        CONTEXT = case_id
        run_group = [run for run in receipts.values() if run["case_id"] == case_id]
        require(all(run["status"] == "completed" and run["validation"]["status"] == "valid"
                    and run["committed_day"] == run["target_day"] and run["process"]["exit_code"] == 0 for run in run_group),
                "case receipt failed or remained unavailable")
        direct, = [run for run in run_group if run["mode"] == "direct"]
        scenario = direct["artifacts"]["scenario"]
        ar = safe_path(root, scenario["path"])
        require(file_hash(ar) == scenario["sha256"] == direct["input_raw_sha256"],
                "direct original input differs from archived input")
        bundle = archives.records(direct)
        require(read_json(ar) == bundle["scenario"], "embedded native input differs from archived input")
        days_by_case[case_id] = trajectory(bundle, direct)
        event_count += check_events(report["events"], bundle, case_id)
        crossed = check_controls(bundle, direct, run_group, archives, receipts)
        controls.update(crossed)
        if "-REF-" in case_id:
            ref, = [run for run in run_group if run["mode"] == "preflight"]
            refs[case_id] = preflight(bundle, ref, archives)
        elif "-LOD-" in case_id:
            removals[case_id] = load_export(bundle, refs[case_id.replace("-LOD-", "-REF-")])
        del bundle
    CONTEXT = "actual report artifacts"
    require(controls["plant-v1"] == (1 if pilot else 3), "matched D1S1 plant-v1 parity is incomplete")
    if manifest["cross_build"] is not None:
        require(controls["cross-compiler"] == len(wanted), "requested cross-compiler evidence is incomplete")
    effect_count = check_tables(report, days_by_case, wanted)
    check_exports(report_root, report)
    return {"synthetic": False, "cases": sorted(wanted), "daily_rows": sum(map(len, days_by_case.values())),
            "event_rows": event_count, "endpoint_checks": 47 * len(wanted), "signed_contrast_checks": effect_count,
            "receipt_counts": dict(Counter(run["mode"] for run in receipts.values())), "planned_receipts": planned,
            "same_build_plant_and_cross_checks": dict(controls), "unique_verified_archives": len(archives.verified),
            "preflights": {key: {k: v for k, v in record.items() if k != "prefix"} for key, record in refs.items()},
            "thinning": removals, "unresolved_depth45_pairs": len(report["refinement"]),
            "scope": "Actual depth-1 controlled exploration and regression evidence"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path, help="override artifact root for an archived manifest copy")
    parser.add_argument("--out", type=Path, required=True, help="new audit JSON destination")
    parser.add_argument("--pilot", action="store_true", help="audit only the initial complete REF-D1S1 recipe")
    args = parser.parse_args()
    require(not args.out.exists(), "audit output already exists")
    findings = execute(args.manifest, args.report, args.pilot, args.artifact_root)
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(findings, file, indent=2, allow_nan=False)
        file.write("\n")
    print(f"Verified independently and wrote {args.out}")


if __name__ == "__main__":
    main()
