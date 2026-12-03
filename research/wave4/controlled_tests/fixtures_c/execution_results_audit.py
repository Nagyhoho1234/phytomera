"""Independent read-only audit of actual W4 controlled results."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from decimal import Decimal
from functools import lru_cache
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from controlled_runner import iter_bundle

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


def load_receipts(root, manifest, depth):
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
                and run["depth"] == depth, f"invalid run design {key}")
        actual = identity(run["build"])
        expected = manifest["cross_build"] if run["mode"] == "cross-compiler" else manifest["build"]
        require(actual == identity(expected), f"run uses unpinned compiler {key}")
        relative_root = manifest.get("receipt_artifact_roots", {}).get(reference)
        require("aggregate" not in manifest or relative_root is not None, "aggregate receipt root is missing")
        if relative_root is not None:
            prefix = PurePosixPath(relative_root)
            require(prefix.as_posix() == relative_root and not prefix.is_absolute()
                    and ".." not in prefix.parts and ":" not in relative_root and chr(92) not in relative_root,
                    "unsafe aggregate artifact root")
            original = root.joinpath(*prefix.parts)
            require(original.resolve() == original and original.is_dir() and path.is_relative_to(original),
                    "aggregate receipt is outside its original artifact directory")
            run["_original_artifact_root"] = original
        receipts[key] = run
    return receipts, planned


class Archives:
    def __init__(self, root):
        self.root = root
        self.verified = {}

    def verified_path(self, artifact, root=None):
        path = safe_path(root or self.root, artifact["path"])
        require(path.stat().st_size == artifact["size_bytes"], f"stored size mismatch for {path.name}")
        require(artifact.get("compression") == "gzip" and
                path.name == f"{artifact['raw_sha256']}.csrun.gz", f"archive layout mismatch for {path.name}")
        if path not in self.verified:
            require(file_hash(path) == artifact["sha256"], f"stored digest mismatch for {path.name}")
            digest, size = hashlib.sha256(), 0
            with gzip.open(path, "rb") as stream:
                while block := stream.read(1024 * 1024):
                    size += len(block)
                    require(size <= artifact["raw_size_bytes"], f"archive exceeds recorded raw size for {path.name}")
                    digest.update(block)
            require(size == artifact["raw_size_bytes"] and digest.hexdigest() == artifact["raw_sha256"],
                    f"decompressed identity differs for {path.name}")
            self.verified[path] = artifact.copy()
        else:
            require(self.verified[path] == artifact, f"conflicting archive metadata for {path.name}")
        return path

    def records(self, run):
        """Keep small snapshots and byte fingerprints. Release each large day record."""
        path = self.verified_path(run["artifacts"]["bundle"], run.get("_original_artifact_root"))
        envelope = {"snapshots": [], "daily_hashes": [], "day_digests": []}
        for field, index, value in iter_bundle(path, raw_fields={"days"}):
            if index is None:
                envelope[field] = value
            elif field == "days":
                envelope["day_digests"].append(hashlib.sha256(value).digest())
            else:
                envelope[field].append(value)
            del value
        return envelope

    def days(self, run):
        path = self.verified_path(run["artifacts"]["bundle"], run.get("_original_artifact_root"))
        for field, index, value in iter_bundle(path, raw_fields={"days"}):
            if field == "days":
                yield index, value
            del value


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


def trajectory(bundle, receipt, raw_days):
    identifier = receipt["case_id"]
    scenario, snapshots = bundle["scenario"], bundle["snapshots"]
    require(scenario["case_id"] == identifier and bundle["case_id"] == identifier
            and bundle["case_sha256"] == receipt["case_sha256"] and bundle["committed_day"] == HORIZON
            and bundle["subdivision_depth"] == receipt["depth"] and bundle["forcing_horizon"] == HORIZON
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
    require(len(bundle["day_digests"]) == HORIZON and len(scenario["days"]) == HORIZON,
            "incomplete daily diagnostics")
    rows = [build_row(initial, total_flux, zero_flux, {"opening_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
          "post_management_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
          "opening_structure_dm_mg": opening_total, "opening_lamina_area_m2": opening["leaf"] * 21.72114e-6})]
    exports = set(REASONS.values())
    event_days = []
    for dat, (before, (index, raw_day), after, forced) in enumerate(
        zip(snapshots[:-1], raw_days, snapshots[1:], scenario["days"], strict=True), 1
    ):
        day = json.loads(raw_day)
        require((before["day"], index, day["day"], after["day"], forced["day"]) == (dat - 1, dat - 1, dat, dat, dat),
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
        event_days.append(day["events"])
        del day, raw_day
    return rows, event_days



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
                    and prefix["day_digests"] == bundle["day_digests"][:target]
                    and prefix["closing_state"] == bundle["snapshots"][target], "same-build prefix differs")
        elif mode == "plant-v1":
            prior = archives.records(run)
            require(prior["snapshots"] == bundle["snapshots"] and prior["daily_hashes"] == bundle["daily_hashes"],
                    "plant-v1 snapshots or hashes differ")
            for (p_index, p_day), (c_index, c_day) in zip(archives.days(run), archives.days(direct), strict=True):
                require(p_index == c_index and json.loads(p_day) == {
                    k: v for k, v in json.loads(c_day).items() if k not in TOOLING_ONLY
                }, "plant-v1 diagnostics differ from the controlled projection")
                del p_day, c_day
            require(prior["implementation"]["resolved_parameters"] == bundle["implementation"]["resolved_parameters"],
                    "plant-v1 resolved plant vector differs")
        elif mode == "cross-compiler":
            cross = archives.records(run)
            for field in ("snapshots", "closing_state", "daily_hashes"):
                match_numerics(cross[field], bundle[field], field)
            if cross["day_digests"] != bundle["day_digests"]:
                for (a_index, a_day), (b_index, b_day) in zip(archives.days(run), archives.days(direct), strict=True):
                    require(a_index == b_index, "cross-compiler day position differs")
                    if a_day != b_day:
                        match_numerics(json.loads(a_day), json.loads(b_day), f"DAT {a_index + 1}")
                    del a_day, b_day
            require(cross["scenario"] == bundle["scenario"] and cross["case_sha256"] == bundle["case_sha256"],
                    "cross-compiler input identity differs")
        else:
            raise ValueError(f"{CONTEXT}: unknown control mode {mode}")
        if mode == "noop" or mode == "repeat" or (mode == "continuation" and target == HORIZON):
            archives.verified_path(run["artifacts"]["bundle"], run.get("_original_artifact_root"))
        day_count[mode] += 1
    return day_count


def prefix_fingerprints(bundle, horizon):
    fingerprint = {field: hashlib.sha256(json.dumps(bundle[field][:horizon + 1], sort_keys=True).encode()).hexdigest()
                   for field in ("snapshots", "daily_hashes")}
    fingerprint["days"] = hashlib.sha256(b"".join(bundle["day_digests"][:horizon])).hexdigest()
    return fingerprint


def preflight(bundle, receipt, archives, event_days):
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
    require([(dat, e["organ_id"]) for dat, events in enumerate(event_days[:27], 1) for e in events
             if e["kind"] == "fruit_set" and e["organ_id"] == 34] == [(25, 34)], "fruit 34 set timing differs")
    return {"prefix": prefix_fingerprints(archive, 27), "fruit_dm_mg": target["structural_dm_mg"],
            "reserve_ch2o_mg": opening["reserve_ch2o_mg"]}


def load_export(bundle, reference, event_days):
    require(prefix_fingerprints(bundle, 27) == reference["prefix"], "LOD and matched REF DAT 0-27 prefixes differ")
    removals = [(dat, event) for dat, events in enumerate(event_days, 1) for event in events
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


def check_events(report_rows, bundle, case_id, depth, event_days):
    projected = []
    for dat, (events, after) in enumerate(zip(event_days, bundle["snapshots"][1:], strict=True), 1):
        organs = {o["id"]: o for o in after["organs"]}
        for event in events:
            organ = organs[event["organ_id"]]
            projected.append({"dat": dat, "organ_kind": organ["kind"], **event,
                              **{key: organ[key] for key in ("parent_id", "axis_id", "rank", "slot")}})
    actual = [{k: v for k, v in row.items() if k not in ("case_id", "depth", "status", "synthetic")}
              for row in report_rows if row["case_id"] == case_id and row["depth"] == depth]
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


def check_tables(report, rows_by_case, wanted, depth):
    day_rows = {(row["case_id"], row["dat"]): row for row in report["days"] if row["depth"] == depth}
    ends = {(row["case_id"], row["metric"]): row for row in report["dat80_endpoints"] if row["depth"] == depth}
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
    require(len(day_rows) == len(report["days"]) == len(wanted) * 81,
            "daily row coverage differs from verified cases")
    require(len(ends) == 12 * 47, "endpoint matrix is incomplete or duplicated")
    for case_id in CASES:
        if case_id not in wanted:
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
    effects = {(row["metric"], row["contrast"]): row for row in report["contrasts"] if row["depth"] == depth}
    require(len(effects) == 47 * 23, "effect matrix is incomplete or duplicated")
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
    finer = [row for table in ("contrasts", "dat80_endpoints") for row in report[table] if row["depth"] != depth]
    require(len(finer) == 2 * (12 + 23) * 47 and
            all(r["status"] == "inconclusive" and r["value"] is None for r in finer), "missing finer estimates report values")
    require(len(report["refinement"]) == 35 * 47, "depth-4/5 refinement coverage differs")
    for row in report["refinement"]:
        expected = None
        if depth in (4, 5):
            lookup_key = (row["quantity"], row["metric"]) if row["kind"] == "cell" else (row["metric"], row["quantity"])
            expected = (ends if row["kind"] == "cell" else effects)[lookup_key]["value"]
        require(row["depth4"] == (expected if depth == 4 else None)
                and row["depth5"] == (expected if depth == 5 else None)
                and row["status"] == "inconclusive" and row["magnitude_pass"] is None
                and row["direction_pass"] is None and row["signed_change_4_minus_5"] is None,
                "missing finer pair classified as tested")
    return valid_effects


def check_csv(path, expected):
    with path.open(encoding="utf-8", newline="") as stream:
        records = list(csv.DictReader(stream))
    require(len(records) == len(expected), f"CSV output row count differs in {path.name}")
    for got, known in zip(records, expected, strict=True):
        for field in got:
            value = known.get(field)
            rendered = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else (
                "" if value is None else str(value)
            )
            require(got[field] == rendered, f"CSV output differs from verified JSON in {path.name}:{field}")


def check_exports(report_root, report, depth):
    for filename, key in (("days.csv", "days"), ("endpoints.csv", "dat80_endpoints"),
                          ("contrasts.csv", "contrasts"), ("refinement.csv", "refinement"), ("events.csv", "events")):
        check_csv(report_root / filename, report[key])
    html = (report_root / "index.html").read_text(encoding="utf-8")
    title = "Depth 1 exploration and regression" if depth == 1 else f"Depth {depth} endpoints and signed effects"
    require("Archived experiment evidence" in html and title in html
            and "whole-trajectory agreement require separate evidence" in html, "HTML coverage or scope missing")
    for row in report["dat80_endpoints"] + report["contrasts"]:
        if row["depth"] == depth and row["value"] is not None:
            value = format(row["value"], ".12g") if isinstance(row["value"], float) else str(row["value"])
            require(f"<td>{value}</td>" in html, "HTML lacks a measured endpoint or contrast")


def check_descriptive_comparison(coarse_path, report_root, report):
    prior = read_json(coarse_path)
    require(prior["synthetic"] is False and identity(prior["build"]) == identity(report["build"]),
            "depth-1 comparison baseline uses unverified evidence")
    summary = report["depth1_vs_depth4"]
    require(file_hash(coarse_path) == summary["coarse_report_sha256"], "depth-1 baseline hash differs")
    baseline_states = Counter(cell["status"] for cell in prior["cells"] if cell["depth"] == 1)
    expected_coverage = {state: baseline_states[state] for state in ("valid", "inconclusive", "invalid")}
    require(summary.get("baseline_depth1_coverage", expected_coverage) == expected_coverage,
            "archived depth-1 coverage differs from the baseline")
    rows = {(row["kind"], row["quantity"], row["metric"]): row for row in summary["comparison"]}
    require(len(rows) == len(summary["comparison"]) == 1645, "descriptive comparison coverage differs")
    matched = 0
    for kind, table, column in (("cell", "dat80_endpoints", "case_id"),
                                ("contrast", "contrasts", "contrast")):
        baseline = {(row[column], row["metric"]): row for row in prior[table] if row["depth"] == 1}
        for fine in report[table]:
            if fine["depth"] != 4:
                continue
            original = baseline[fine[column], fine["metric"]]
            measured = rows[kind, fine[column], fine["metric"]]
            require(measured["depth1"] == original["value"] and measured["depth4"] == fine["value"]
                    and measured["unit"] == original["unit"] == fine["unit"], "descriptive operand or unit differs")
            if original["status"] == fine["status"] == "valid":
                change = fine["value"] - original["value"]
                close(measured["signed_change_4_minus_1"], change, "descriptive signed depth difference")
                close(measured["abs_change"], abs(change), "descriptive absolute depth difference")
                require(measured["status"] == "valid", "available descriptive comparison status differs")
                matched += 1
            else:
                require(measured["signed_change_4_minus_1"] is None and measured["status"] == "inconclusive",
                        "missing comparison has a numerical difference")
            require("magnitude_pass" not in measured and "direction_pass" not in measured,
                    "depth-1/depth-4 comparison claims prospective acceptance")

    dimensions = ("kind", "organ_id", "organ_kind", "parent_id", "axis_id", "rank", "slot")
    changes = Counter()
    for history in summary["event_histories"]:
        case = history["case_id"]
        old = [(tuple(row[field] for field in dimensions), row["dat"]) for row in prior["events"]
               if row["case_id"] == case and row["depth"] == 1]
        new = [(tuple(row[field] for field in dimensions), row["dat"]) for row in report["events"]
               if row["case_id"] == case and row["depth"] == 4]
        if not new:
            require(history["status"] == "inconclusive" and history["changed_events"] is None,
                    "missing case received a descriptive event verdict")
            continue
        require(history["status"] == "valid" and history["ordered_history_equal"] == (old == new),
                "event sequence agreement flag differs")
        old, new = dict(old), dict(new)
        expected = {(key, old.get(key), new.get(key)) for key in old.keys() | new.keys()
                    if old.get(key) != new.get(key)}
        actual = {(tuple(row[field] for field in dimensions), row["dat1"], row["dat4"])
                  for row in history["changed_events"]}
        require(actual == expected and len(actual) == len(history["changed_events"]), "event timing changes differ")
        changes[case] = len(actual)
    require({item["case_id"] for item in summary["event_histories"]} == CASES, "event comparison case coverage differs")
    check_csv(report_root / "depth1-vs-depth4.csv", summary["comparison"])
    check_csv(report_root / "depth1-vs-depth4-events.csv", [
        {"case_id": entry["case_id"], "status": entry["status"], **event}
        for entry in summary["event_histories"] for event in entry["changed_events"] or []
    ])
    return {"matched_endpoint_and_contrast_changes": matched, "event_changes_by_case": dict(changes)}


def audit_case(root, case_id, run_group, report_events, depth, reference=None):
    global CONTEXT
    CONTEXT = case_id
    archives = Archives(root)
    require(all(run["status"] == "completed" and run["validation"]["status"] == "valid"
                and run["committed_day"] == run["target_day"] and run["process"]["exit_code"] == 0 for run in run_group),
            "case receipt failed or remained unavailable")
    direct, = [run for run in run_group if run["mode"] == "direct"]
    scenario = direct["artifacts"]["scenario"]
    ar = safe_path(direct.get("_original_artifact_root", root), scenario["path"])
    require(file_hash(ar) == scenario["sha256"] == direct["input_raw_sha256"],
            "direct original input differs from archived input")
    bundle = archives.records(direct)
    require(read_json(ar) == bundle["scenario"], "embedded native input differs from archived input")
    daily, event_days = trajectory(bundle, direct, archives.days(direct))
    count = check_events(report_events, bundle, case_id, depth, event_days)
    controls = check_controls(bundle, direct, run_group, archives, {run["run_id"]: run for run in run_group})
    ref_result, removal = None, None
    if "-REF-" in case_id:
        ref, = [run for run in run_group if run["mode"] == "preflight"]
        ref_result = preflight(bundle, ref, archives, event_days)
    elif "-LOD-" in case_id:
        removal = load_export(bundle, reference, event_days)
    return daily, count, controls, ref_result, removal, set(archives.verified)


def execute(manifest_path, report_root, pilot, artifact_root=None, depth=1, coarse_report=None, workers=1):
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
    if "aggregate" in manifest:
        aggregate = manifest["aggregate"]
        require(report["aggregate_provenance"] == aggregate, "report aggregate source custody differs")
        require(aggregate["active_source_receipts"] ==
                aggregate["unique_active_receipts"] + len(aggregate["extra_preflights"]),
                "aggregate source receipt and duplicate counts do not reconcile")
    for build in (manifest["build"], manifest["cross_build"]):
        if build is not None:
            compiler, sha = identity(build)
            require(file_hash(Path(build["executable_path"])) == sha, f"verified {compiler} executable bytes differ")
    receipts, planned = load_receipts(root, manifest, depth)
    wanted = {PILOT} if pilot else CASES
    measured = {rec["case_id"] for rec in receipts.values()
                if rec["status"] == "completed" and rec["validation"]["status"] == "valid" and rec["mode"] == "direct"}
    require(measured == wanted, f"direct case coverage differs: {sorted(measured)}")
    if not pilot:
        require(planned == 0, "matrix still includes planned receipts")
    verified_archives = set()
    event_count, days_by_case, refs, removals, controls = 0, {}, {}, {}, Counter()
    groups = [{case_id: [run for run in receipts.values() if run["case_id"] == case_id]
               for case_id in sorted(wanted) if ("-LOD-" in case_id) == loads} for loads in (False, True)]
    with ProcessPoolExecutor(max_workers=workers) if workers > 1 else nullcontext() as pool:
        for group in groups:
            pending = {}
            for case_id, runs in group.items():
                reference = refs.get(case_id.replace("-LOD-", "-REF-"))
                require("-LOD-" not in case_id or reference is not None, "corresponding REF preflight is absent")
                events = [row for row in report["events"] if row["case_id"] == case_id and row["depth"] == depth]
                args = (root, case_id, runs, events, depth, reference)
                pending[case_id] = pool.submit(audit_case, *args) if pool else audit_case(*args)
            for case_id, result in pending.items():
                daily, count, checks, preflight_record, removal, archives = result.result() if pool else result
                days_by_case[case_id] = daily
                event_count += count
                controls.update(checks)
                verified_archives.update(archives)
                if preflight_record is not None:
                    refs[case_id] = preflight_record
                if removal is not None:
                    removals[case_id] = removal
    CONTEXT = "actual report artifacts"
    require(controls["plant-v1"] == (1 if pilot else 3), "matched D1S1 plant-v1 parity is incomplete")
    if manifest["cross_build"] is not None:
        require(controls["cross-compiler"] == len(wanted), "requested cross-compiler evidence is incomplete")
    effect_count = check_tables(report, days_by_case, wanted, depth)
    check_exports(report_root, report, depth)
    descriptive = check_descriptive_comparison(coarse_report, report_root, report) if coarse_report else None
    return {"synthetic": False, "depth": depth, "cases": sorted(wanted), "daily_rows": sum(map(len, days_by_case.values())),
            "event_rows": event_count, "endpoint_checks": 47 * len(wanted), "signed_contrast_checks": effect_count,
            "receipt_counts": dict(Counter(run["mode"] for run in receipts.values())), "planned_receipts": planned,
            "same_build_plant_and_cross_checks": dict(controls), "unique_verified_archives": len(verified_archives),
            "preflights": {key: {k: v for k, v in record.items() if k != "prefix"} for key, record in refs.items()},
            "thinning": removals, "unresolved_depth45_pairs": len(report["refinement"]),
            "descriptive_depth1_to_depth4": descriptive,
            "scope": f"Actual depth-{depth} controlled results, with depth-4/5 refinement unverified"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path, help="override artifact root for an archived manifest copy")
    parser.add_argument("--out", type=Path, required=True, help="new audit JSON destination")
    parser.add_argument("--pilot", action="store_true", help="audit only the initial complete REF-D1S1 recipe")
    parser.add_argument("--depth", type=int, choices=(1, 4, 5), default=1)
    parser.add_argument("--coarse-report", type=Path, help="archived depth-1 report.json")
    parser.add_argument("--workers", type=int, default=1, help="parallel read-only case audits")
    args = parser.parse_args()
    require(1 <= args.workers <= 61, "audit worker count must be between 1 and 61")
    require(not args.out.exists(), "audit output already exists")
    findings = execute(args.manifest, args.report, args.pilot, args.artifact_root, args.depth,
                       args.coarse_report, args.workers)
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(findings, file, indent=2, allow_nan=False)
        file.write("\n")
    print(f"Verified independently and wrote {args.out}")


if __name__ == "__main__":
    main()
