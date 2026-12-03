"""Independent audit and reporting for the W4 controlled comparison."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import os
import re
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from urllib.parse import quote

from reliability_controls import curve_for, potential

TREATMENTS = ("REF", "SHA", "LOD")
OPERATORS = ("D0S0", "D0S1", "D1S0", "D1S1")
DEPTHS = (1, 4, 5)
CASE_IDS = tuple(f"CTRLPLANT-{treatment}-{operators}"
                 for treatment in TREATMENTS for operators in OPERATORS)
HORIZON = 80
CLASSES = ("root", "stem", "leaf", "truss_support", "fruit")
COST = dict(zip(CLASSES, (1.39, 1.45, 1.39, 1.45, 1.37), strict=True))
MAINTENANCE = dict(zip(CLASSES, (.01, .015, .03, .015, .01), strict=True))
REASONS = ("management", "harvest", "shedding")
REMOVAL = {"thin_fruit": "management", "prune_leaf": "management",
           "harvest_ripe_fruit": "harvest", "natural_shedding": "shedding"}
DM = "mg structural DM per plant"
CH2O = "mg CH₂O per plant"
INCIDENT = "MJ PAR m⁻²"
INTERCEPTED = "MJ PAR per plant"
COUNT = "count per plant"
AREA = "m² per plant"
PHOTON_MJ_PER_MOL = 6.02214076e23 * 6.62607015e-34 * 299792458 * 1e-6 * math.fsum(
    fraction / (wavelength * 1e-9)
    for fraction, wavelength in ((.12, 450), (.09, 550), (.79, 660))
)
ETA = 1e6 * .06 * .044010 * .682 / PHOTON_MJ_PER_MOL
DESIGN = "W4_CONTROLLED_COMPARISON_CONTRACT.md v1"
ANCESTRY = {
    "/parameter_set": {"origin": "W4_FULL_PLANT_CONTRACT.md and W4_FULL_PLANT_ADMISSION.md",
                       "confidence": "D", "units": "parameter set identity",
                       "description": "S3-inspired fixed transplant under a named Twiggy Red research vector."},
    "/initial": {"origin": "W4_FULL_PLANT_CONTRACT.md, named initialization and reference experiment",
                 "confidence": "D", "units": "Unit-coded fields. Modes and absorptance are dimensionless.",
                 "description": "Zero opening reserve and growth history. Unit absorptance and fixed one-sided sampling."},
}
OVERRIDES = ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days")
BASE_SHA = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"
HEX_SHA = re.compile(r"[0-9a-f]{64}")

STOCK_UNITS = {
    "attached_structure_dm_mg": DM,
    **{f"attached_{tissue}_dm_mg": DM for tissue in CLASSES},
    "attached_plus_removed_fruit_dm_mg": DM,
    "attached_fruit_count": COUNT,
    "ripe_attached_fruit_count": COUNT,
    "closing_reserve_ch2o_mg": CH2O,
}
FLUX_UNITS = {
    "selected_gross_ch2o_mg": CH2O,
    "maintenance_requested_ch2o_mg": CH2O,
    "maintenance_paid_ch2o_mg": CH2O,
    "maintenance_unpaid_ch2o_mg": CH2O,
    "allocation_ch2o_mg": CH2O,
    **{f"structural_gain_{tissue}_dm_mg": DM for tissue in (*CLASSES, "total")},
    **{f"export_{reason}_{tissue}_dm_mg": DM
       for reason in REASONS for tissue in (*CLASSES, "total")},
    **{f"export_{reason}_reserve_ch2o_mg": CH2O for reason in REASONS},
    "incident_par_mj_m2": INCIDENT,
    "beer_intercepted_par_mj_per_plant": INTERCEPTED,
    "leaf_model_gross_ch2o_mg": CH2O,
    "beer_model_gross_ch2o_mg": CH2O,
    "scheduled_delivery_count": COUNT,
}
ESTIMANDS = STOCK_UNITS | {f"cumulative_{field}": unit for field, unit in FLUX_UNITS.items()}
DAY_UNITS = ESTIMANDS | FLUX_UNITS | {
    "opening_reserve_ch2o_mg": CH2O,
    "post_management_reserve_ch2o_mg": CH2O,
    "pre_shedding_reserve_ch2o_mg": CH2O,
    "reserve_exhaustion_roundoff_ch2o_mg": CH2O,
    "opening_structure_dm_mg": DM,
    "post_management_structure_dm_mg": DM,
    "opening_lamina_area_m2": AREA,
    "remaining_photosynthesis_fraction": "dimensionless",
}


class EvidenceError(ValueError):
    """Receipt or bundle evidence failed validation."""


def need(condition, message):
    if not condition:
        raise EvidenceError(message)


def amount(value, field):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise EvidenceError(f"{field} must be a finite nonnegative number")
    return value


def close(actual, expected, field, atol=1e-10):
    amount(actual, field)
    if not math.isfinite(expected) or abs(actual - expected) > atol + 1e-10 * max(actual, abs(expected)):
        raise EvidenceError(f"{field}: recorded {actual!r}, expected {expected!r}")


def exact_zero_or_positive(actual, expected, field, atol=1e-10):
    close(actual, expected, field, atol)
    if (expected == 0) != (actual == 0):
        raise EvidenceError(f"{field}: physical zero or positive amount differs")


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def strict_equal(left, right):
    """Compare parsed case content, retaining the integer/float distinction."""
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def tissue(organ):
    return {"cotyledon": "leaf", "internode": "stem"}.get(organ["kind"], organ["kind"])


def receipt_path(root, relative):
    need(isinstance(relative, str) and relative and not any(
        item in relative for item in ("\\", ":", "\x00")
    ), "invalid experiment-relative path")
    path = PurePosixPath(relative)
    need(not path.is_absolute() and all(part not in ("", ".", "..") for part in relative.split("/"))
         and all(part == part.rstrip(". ") for part in path.parts), f"unsafe relative path {relative!r}")
    candidate = root.joinpath(*path.parts)
    need(candidate.resolve() == candidate and candidate.is_relative_to(root),
         f"path resolves through an alias or outside the experiment: {relative!r}")
    return candidate


def checked_artifacts(root, receipt, verified_archives=None, archive_executor=None, archive_checks=None):
    if verified_archives is None:
        verified_archives = {}
    paths = {}
    seen = {}
    for role, record in receipt["artifacts"].items():
        path = receipt_path(root, record["path"])
        need(path.is_file(), f"absent {role} artifact")
        stat = path.stat()
        need(stat.st_nlink == 1, f"aliased {role} artifact")
        need(path not in seen or strict_equal(seen[path], record), f"conflicting descriptions of {role} artifact")
        seen[path] = record
        size = record["size_bytes"]
        need(type(size) is int and size >= 0 and stat.st_size == size, f"{role} artifact size mismatch")
        if record.get("compression") is not None:
            need(role in ("bundle", "checkpoint") and record["compression"] == "gzip",
                 f"unsupported compression for {role} artifact")
            raw_sha = record["raw_sha256"]
            raw_size = record["raw_size_bytes"]
            need(isinstance(raw_sha, str) and HEX_SHA.fullmatch(raw_sha)
                 and type(raw_size) is int and raw_size >= 0, f"invalid raw identity for {role} archive")
            need(record["path"] == f"archives/{raw_sha}.csrun.gz", f"noncanonical path for {role} archive")
            fingerprint = stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino, stat.st_size
            identity = json.dumps(record, sort_keys=True, allow_nan=False)
            cached = verified_archives.get(path)
            if cached is None or cached[:2] != (fingerprint, identity):
                from controlled_runner import verify_bundle_archive
                future = None
                if archive_executor:
                    future = archive_executor.submit(verify_bundle_archive, path, record)
                else:
                    verify_bundle_archive(path, record)
                cached = verified_archives[path] = fingerprint, identity, future
            if cached[2] is not None:
                if archive_checks is None:
                    cached[2].result()
                else:
                    archive_checks.append(cached[2])
        else:
            need("raw_sha256" not in record and "raw_size_bytes" not in record,
                 f"unexpected archived raw identity for {role} artifact")
            need(digest_file(path) == record["sha256"], f"{role} artifact hash mismatch")
        paths[role] = path
    return paths

def operator_rules(case_id):
    return (
        "absolute-headroom" if case_id.endswith(("D0S0", "D0S1")) else "daily-increment",
        "linear-beer-quantum-slope" if case_id.endswith("S0") else "patch-leaf-response",
    )


def check_scenario(scenario, case_id, depth):
    demand, source = operator_rules(case_id)
    need(set(scenario) == {"format", "model_profile", "parameter_set", "case_id", "demand_rule",
                           "source_rule", "initial", "days", "provenance"}, "unexpected scenario envelope")
    expected_provenance = ANCESTRY | {
        pointer: {"confidence": "D", "origin": DESIGN, "units": "see resolved parameters",
                  "description": pointer} for pointer in OVERRIDES
    }
    need(scenario["provenance"] == expected_provenance, "scenario provenance mismatch")
    need(scenario["format"] == "cropsim-w4-controlled-scenario-1", "scenario format mismatch")
    need(strict_equal(scenario["model_profile"], {"id": "twiggy-red-controlled-comparison", "version": 1})
         and scenario["parameter_set"] == "twiggy35-inventory-v1", "scenario profile mismatch")
    need((scenario["case_id"], scenario["demand_rule"], scenario["source_rule"])
         == (case_id, demand, source), "scenario selector mismatch")
    need(strict_equal(scenario["initial"], {"reserve_ch2o_mg": 0.0, "relative_growth_rates_per_day": [0.0] * 5,
         "subdivision_depth": depth, "light_mode": "geometry-resolved-direct",
         "par_absorptance": 1.0}), "scenario initial state mismatch")
    need(len(scenario["days"]) == HORIZON, "scenario forcing horizon mismatch")
    ppfd = 115.0 if "-SHA-" in case_id else 230.0
    for dat, day in enumerate(scenario["days"], 1):
        events = [{"kind": "thin_fruit", "organ_id": 34}] if dat == 28 and "-LOD-" in case_id else []
        need(strict_equal(day, {"day": dat, "mean_temperature_c": 21.0, "events": events,
                     "intervals": [{"start_hour": 0.0, "end_hour": 16.0, "beams": [
                         {"toward_light": [0.0, 0.0, 1.0], "normal_par_umol_photons_m2_s": ppfd}
                     ]}]}), f"DAT {dat}: scenario forcing mismatch")


@lru_cache(maxsize=16384)
def leaf_rate(irradiance):
    # Rationalize the smaller quadratic root to retain low-light precision.
    alpha_i = .06 * irradiance
    total = alpha_i + 27
    discriminant = (alpha_i - 27) ** 2 + 4 * (1 - .7) * alpha_i * 27
    return 2 * alpha_i * 27 / (total + math.sqrt(discriminant))


def beer_source(forcing, opening_area):
    dose = math.fsum(
        (interval["end_hour"] - interval["start_hour"]) * 3600e-6 *
        math.fsum(beam["normal_par_umol_photons_m2_s"] for beam in interval["beams"])
        for interval in forcing["intervals"]
    )
    incident = dose * PHOTON_MJ_PER_MOL
    intercepted = incident / 35 * -math.expm1(-.65 * opening_area * 35)
    return incident, intercepted, ETA * intercepted


def patch_identity(patch):
    return patch["leaf_id"], patch["facet_id"], patch["child_path"], patch["patch_id"]


def audit_light(day, forcing, source):
    """Check all patch conversions while their unprojected record is in memory."""
    by_patch = {}
    leaf_areas = Counter()
    for patch in day["opening_patches"]:
        identity = patch_identity(patch)
        area = amount(patch["active_area_m2"], "opening patch area")
        need(identity not in by_patch and area > 0, "duplicate or zero-area opening patch")
        by_patch[identity] = area
        leaf_areas[identity[0]] += area
    q = amount(day["remaining_photosynthesis_fraction"], "opening feedback q")
    need(q <= 1, "opening feedback q exceeds one")
    close(day["opening_lamina_area_m2"], math.fsum(leaf_areas.values()), "opening patch area sum", atol=1e-15)
    totals = []
    observations = Counter()
    for observed, forced in zip(day["intervals"], forcing["intervals"], strict=True):
        duration_h = forced["end_hour"] - forced["start_hour"]
        close(observed["start_hour"], forced["start_hour"], "interval start")
        close(observed["end_hour"], forced["end_hour"], "interval end")
        close(observed["duration_hours"], duration_h, "interval duration")
        seen = set()
        for patch in observed["patches"]:
            identity = patch_identity(patch)
            if identity not in by_patch or identity in seen:
                raise EvidenceError("unknown or duplicate interval patch")
            seen.add(identity)
            area = by_patch[identity]
            close(patch["active_area_m2"], area, "matched interval patch area", atol=1e-15)
            absorbed = amount(patch["absorbed_par_umol_photons_m2_s"], "absorbed patch PAR")
            rate = leaf_rate(absorbed)
            share = rate * q * area * duration_h * 3600
            exact_zero_or_positive(patch["potential_umol_co2_m2_s"], rate, "patch potential CO₂")
            exact_zero_or_positive(patch["adjusted_umol_co2_m2_s"], rate * q, "patch adjusted CO₂")
            for key, expected in (("assimilated_co2_umol", share),
                                  ("assimilated_co2_mg", share * .044010),
                                  ("gross_ch2o_mg", share * .044010 * .682)):
                exact_zero_or_positive(patch[key], expected, key)
            totals.append(share * .044010 * .682)
            observations[identity[0]] += (absorbed - 2) * area * duration_h
        need(len(seen) == len(by_patch), "incomplete interval patch coverage")
    leaf_gross = math.fsum(totals)
    incident, intercepted, beer_gross = beer_source(forcing, day["opening_lamina_area_m2"])
    for key, expected in (("incident_par_mj_m2", incident),
                          ("beer_intercepted_par_mj_per_plant", intercepted),
                          ("beer_model_gross_ch2o_mg", beer_gross),
                          ("leaf_model_gross_ch2o_mg", leaf_gross),
                          ("gross_ch2o_mg", beer_gross if source.startswith("linear-") else leaf_gross)):
        exact_zero_or_positive(day[key], expected, key)
    need(day["source_rule"] == source, "day source-rule mismatch")
    close(day["beer_opening_lamina_area_m2"], day["opening_lamina_area_m2"],
          "Beer area from independent opening stock", atol=1e-15)
    return leaf_areas, observations


def validate_snapshot(snapshot, dat):
    need(snapshot["day"] == dat, f"snapshot day mismatch at DAT {dat}")
    amount(snapshot["reserve_ch2o_mg"], "snapshot reserve")
    organs = snapshot["organs"]
    by_id = {}
    slots = set()
    for i, organ in enumerate(organs, 1):
        need(organ["id"] == i and 0 <= organ["parent_id"] < i, "organ topology or ID mismatch")
        need(tissue(organ) in CLASSES, "unexpected tissue class")
        need(type(organ["attached"]) is bool and type(organ["ripe"]) is bool, "non-boolean organ flag")
        mass = amount(organ["structural_dm_mg"], "organ DM")
        exported = amount(organ["exported_structural_dm_mg"], "organ exported DM")
        if organ["attached"]:
            need(exported == 0 and organ["removal_day"] is None, "attached organ has an export history")
        else:
            need(mass == 0 and 1 <= organ["removal_day"] <= dat, "invalid removal tombstone")
        if tissue(organ) == "fruit":
            slot = organ["parent_id"], organ["slot"]
            need(slot not in slots, "reused fruit slot")
            slots.add(slot)
        by_id[i] = organ
    need(organs and organs[0]["kind"] == "root" and organs[0]["attached"], "missing attached root")
    return by_id


def validate_initial(snapshot):
    expected = ((0, "root", 148.715 / 9, 390), (0, "internode", 40, 390),
                (2, "cotyledon", 6.6575, 300), (2, "cotyledon", 6.6575, 300),
                (2, "internode", 40, 75), (5, "leaf", 25.2, 0), (5, "leaf", 25.2, 0),
                (5, "internode", 2.5, 0), (8, "leaf", 2.5, 0))
    need(snapshot["reserve_ch2o_mg"] == 0 and snapshot["relative_growth_rates_per_day"] == [0] * 5,
         "unexpected initial reserve or RGR")
    close(snapshot["plant_age_degree_days"], 390, "transplant age")
    ranks_slots = ((0, 0), (0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (2, 0), (2, 1))
    axes = [(0, 0, 2), (1, 5, 0), (2, 8, 0), (7, 0, 0)]
    need([(a["axis_id"], a["attachment_id"], a["largest_rank"]) for a in snapshot["axes"]] == axes
         and snapshot["trusses"] == [], "unexpected transplant axes or trusses")
    for organ, (parent, kind, mass, age), (rank, slot) in zip(snapshot["organs"], expected, ranks_slots, strict=True):
        need((organ["parent_id"], organ["kind"], organ["birth_day"], organ["attached"], organ["ripe"])
             == (parent, kind, 0, True, False) and
             (organ["axis_id"], organ["rank"], organ["slot"]) == (0, rank, slot), "unexpected transplant organ")
        close(organ["structural_dm_mg"], mass, "transplant organ DM")
        close(organ["age_degree_days"], age, "transplant organ age")


def check_curve(organ, row, dt, demand_rule):
    curve = curve_for(organ)
    if curve is None:
        need(organ["kind"] == "root" and organ["curve"] is None, "missing organ beta curve")
        old, new, eligible = 0.0, 0.0, 0.0
    else:
        need(tuple(organ["curve"][key] for key in
                   ("maximum_structural_dm_mg", "peak_age_degree_days", "end_age_degree_days")) == curve,
             "unexpected organ beta parameters")
        age = organ["age_degree_days"]
        stock = organ["structural_dm_mg"]
        old = potential(age, *curve)
        new = potential(age + dt, *curve)
        eligible = max(0.0, new - stock) if demand_rule == "absolute-headroom" else min(
            max(0.0, new - old), max(0.0, curve[0] - stock)
        )
    close(row["opening_potential_dm_mg"], old, "opening beta potential")
    close(row["closing_potential_dm_mg"], new, "closing beta potential")
    return eligible


def stock_by_class(organs):
    return {category: math.fsum(organ["structural_dm_mg"] for organ in organs
                               if organ["attached"] and tissue(organ) == category)
            for category in CLASSES}


def audit_exports(records, stocks, reserve, before, after, dat):
    removed = {}
    by_reason = {}
    whole_stock = math.fsum(stocks.values())
    for record in records:
        i = record["organ_id"]
        need(i in stocks and i not in removed, "export target absent or exported twice")
        reason = REMOVAL[record["kind"]]
        organ = before[i]
        removed[i] = stocks[i]
        category = tissue(organ)
        stock = stocks[i]
        need(organ["attached"], "export target was already detached")
        kind = record["kind"]
        need((kind in ("prune_leaf", "natural_shedding") and category == "leaf") or
             (kind == "thin_fruit" and category == "fruit" and not organ["ripe"]) or
             (kind == "harvest_ripe_fruit" and category == "fruit" and organ["ripe"]),
             "export target violates tissue or maturity requirements")
        share = reserve * stock / whole_stock if whole_stock else 0
        exact_zero_or_positive(record["exported_structural_dm_mg"], stock, "per-organ structural export")
        exact_zero_or_positive(record["exported_reserve_ch2o_mg"], share, "per-organ reserve export share")
        tombstone = after[i]
        need(not tombstone["attached"] and tombstone["removal_day"] == dat, "missing export tombstone")
        exact_zero_or_positive(tombstone["exported_structural_dm_mg"], stock, "tombstone structural export")
        entry = by_reason.setdefault(reason, Counter())
        entry[category] += stock
        entry["reserve"] += share
    return removed, by_reason


def check_material_ledger(ledger, amounts):
    for field in ("gross_ch2o_mg", "maintenance_paid_ch2o_mg", "maintenance_unpaid_ch2o_mg", "allocation_ch2o_mg"):
        value = amounts["selected_gross_ch2o_mg"] if field == "gross_ch2o_mg" else amounts[field]
        close(ledger[field], value, f"ledger {field}")
    for category in CLASSES:
        close(ledger["structural_gain"][f"{category}_dm_mg"],
              amounts[f"structural_gain_{category}_dm_mg"], f"ledger {category} gain")
    for reason in REASONS:
        for category in CLASSES:
            close(ledger[reason]["structure"][f"{category}_dm_mg"],
                  amounts[f"export_{reason}_{category}_dm_mg"], f"ledger {reason} {category} export")
        close(ledger[reason]["reserve_ch2o_mg"], amounts[f"export_{reason}_reserve_ch2o_mg"],
              f"ledger {reason} reserve export")


def summarize_day(dat, day, forcing, before, after, previous, current, demand_rule):
    events = day["events"]
    planned = [{"kind": item["kind"], "organ_id": item["organ_id"]} for item in events
               if item["kind"] in REMOVAL and item["kind"] != "natural_shedding"]
    need(planned == forcing["events"], "scheduled event was absent, duplicated or out of order")
    need(events[:len(planned)] == [item for item in events
                            if item["kind"] in REMOVAL and item["kind"] != "natural_shedding"],
         "scheduled event did not occur at opening")
    scheduled = [item for item in events if item["kind"] in REMOVAL and item["kind"] != "natural_shedding"]
    shedding = [item for item in events if item["kind"] == "natural_shedding"]
    need(not shedding or events[-len(shedding):] == shedding, "shedding did not occur at close")
    opening_stock = {i: organ["structural_dm_mg"] for i, organ in previous.items() if organ["attached"]}
    opening_reserve = before["reserve_ch2o_mg"]
    closing_reserve = after["reserve_ch2o_mg"]
    removed, opening_exports = audit_exports(scheduled, opening_stock, opening_reserve, previous, current, dat)
    stock = {i: mass for i, mass in opening_stock.items() if i not in removed}
    open_mass = math.fsum(stock.values())
    need(open_mass > 0, "opening mass after management is empty")
    accessible = opening_reserve - math.fsum(row["reserve"] for row in opening_exports.values())
    close(day["opening_reserve_ch2o_mg"], opening_reserve, "opening reserve")
    close(day["post_management_reserve_ch2o_mg"], accessible, "reserve after scheduled export")
    capacity = .2 * open_mass
    close(day["capacity_ch2o_mg"], capacity, "reserve-feedback capacity")
    q = min(1.0, max(0.0, (1.3 * capacity - accessible) / (.6 * capacity)))
    close(day["remaining_photosynthesis_fraction"], q, "reserve feedback q")
    foliage = {i: mass * 21.72114e-6 for i, mass in stock.items()
               if tissue(previous[i]) == "leaf" and mass > 0}
    need(set(day["leaf_areas"]) == set(foliage), "source includes missing or removed foliage")
    for i, area in foliage.items():
        close(day["leaf_areas"][i], area, "per-leaf opening area", atol=1e-15)
    close(day["opening_lamina_area_m2"], math.fsum(foliage.values()), "opening area from stocks", atol=1e-15)
    gross = day["gross_ch2o_mg"]
    history = before["relative_growth_rates_per_day"]
    temperature = forcing["mean_temperature_c"]
    requested = math.fsum(mass * MAINTENANCE[tissue(previous[i])] for i, mass in stock.items())
    requested *= 2 ** ((temperature - 25) / 10) * -math.expm1(-33 * math.fsum(history) / 5)
    paid = min(gross, requested)
    unpaid = requested - paid
    available = accessible + gross - paid
    for field, expected in (("maintenance_requested_ch2o_mg", requested),
                            ("maintenance_paid_ch2o_mg", paid), ("maintenance_unpaid_ch2o_mg", unpaid),
                            ("net_input_ch2o_mg", gross - paid)):
        close(day[field], expected, field)
    close(day["maintenance_requested_ch2o_mg"],
          day["maintenance_paid_ch2o_mg"] + day["maintenance_unpaid_ch2o_mg"], "maintenance paid/unpaid split")
    dt = max(0.0, temperature - 5.7)
    close(day["thermal_increment_degree_days"], dt, "thermal increment")
    close(after["plant_age_degree_days"], before["plant_age_degree_days"] + dt, "closing plant clock")
    rows = {row["organ_id"]: row for row in day["growth"]}
    need(list(rows) == list(previous) and len(rows) == len(day["growth"]), "organ growth row coverage mismatch")
    gains = Counter()
    eligible = {}
    for i, row in rows.items():
        if i not in stock:
            need(all(amount(value, key) == 0 for key, value in row.items() if key != "organ_id"),
                 "a removed organ has growth or demand")
            eligible[i] = 0.0
        else:
            eligible[i] = check_curve(previous[i], row, dt, demand_rule)
    eligible[1] = math.fsum(eligible[i] for i in stock if tissue(previous[i]) in ("leaf", "stem")) / 9
    total_demand = math.fsum(eligible[i] * COST[tissue(previous[i])] for i in eligible)
    close(day["total_demand_ch2o_mg"], total_demand, "whole-plant demand")
    ratio = min(1.0, available / total_demand) if total_demand else 0
    pre_shedding_stock = {}
    allocation = 0.0
    for i, row in rows.items():
        category = tissue(previous[i])
        cost = COST[category]
        close(row["eligible_gain_dm_mg"], eligible[i], "eligible organ gain")
        need(i not in removed or row["eligible_gain_dm_mg"] == 0, "exported organ requested growth")
        close(row["demand_ch2o_mg"], eligible[i] * cost, "organ demand conversion")
        allocated = row["allocation_ch2o_mg"]
        close(allocated, eligible[i] * cost * ratio, "proportional organ allocation")
        gain = row["structural_gain_dm_mg"]
        exact_zero_or_positive(gain, allocated / cost, "organ structural formation cost")
        allocation += allocated
        gains[category] += gain
        if i in stock:
            pre_shedding_stock[i] = stock[i] + gain
    close(day["total_allocation_ch2o_mg"], allocation, "plant withdrawal from per-organ allocations")
    close(allocation, min(available, total_demand), "withdrawal from single pool")
    roundoff = amount(day["reserve_exhaustion_roundoff_ch2o_mg"], "reserve exhaustion roundoff")
    need(roundoff <= available * 8 * math.ulp(1.0), "excess reserve exhaustion roundoff")
    pre_shed_reserve = day["pre_shedding_reserve_ch2o_mg"]
    close(pre_shed_reserve, available - allocation - roundoff, "reserve before shedding")
    shed_ids, closing_exports = audit_exports(shedding, pre_shedding_stock, pre_shed_reserve, previous, current, dat)
    all_removed = set(removed) | set(shed_ids)
    close(day["closing_reserve_ch2o_mg"], closing_reserve, "closing reserve snapshot")
    exports = opening_exports | closing_exports
    total_export_reserve = math.fsum(entry["reserve"] for entry in exports.values())
    close(closing_reserve + paid + allocation + total_export_reserve, opening_reserve + gross,
          "daily carbohydrate balance")
    close(closing_reserve, pre_shed_reserve - math.fsum(entry["reserve"] for entry in closing_exports.values()),
          "reserve after closing exports")
    close(day["relative_growth_rate_per_day"], math.fsum(gains.values()) / open_mass, "relative growth rate")
    need(after["relative_growth_rates_per_day"] == history[1:] + [day["relative_growth_rate_per_day"]],
         "stored RGR history did not advance")
    validate_transitions(dat, previous, current, stock, pre_shedding_stock, all_removed, day, dt)
    flux = {field: day[field] for field in FLUX_UNITS if field in day}
    flux.update(selected_gross_ch2o_mg=gross, allocation_ch2o_mg=allocation,
                scheduled_delivery_count=len(planned), structural_gain_total_dm_mg=math.fsum(gains.values()))
    flux.update({f"structural_gain_{category}_dm_mg": gains[category] for category in CLASSES})
    for reason in REASONS:
        entry = exports.get(reason, Counter())
        for category in CLASSES:
            flux[f"export_{reason}_{category}_dm_mg"] = entry[category]
        flux[f"export_{reason}_total_dm_mg"] = math.fsum(entry[category] for category in CLASSES)
        flux[f"export_{reason}_reserve_ch2o_mg"] = entry["reserve"]
    check_material_ledger(day["ledger"], flux)
    extra = {key: day[key] for key in ("opening_reserve_ch2o_mg", "post_management_reserve_ch2o_mg",
             "pre_shedding_reserve_ch2o_mg", "reserve_exhaustion_roundoff_ch2o_mg",
             "opening_lamina_area_m2", "remaining_photosynthesis_fraction")}
    extra.update(opening_structure_dm_mg=math.fsum(opening_stock.values()), post_management_structure_dm_mg=open_mass)
    return flux, extra


def validate_transitions(dat, previous, current, stock, pre_shedding, removed, day, dt):
    need(set(previous) <= set(current), "previous organ disappeared instead of persisting")
    expected = {"birth": set(), "fruit_set": set(), "ripe": set()}
    for i, organ in current.items():
        if i not in previous:
            need(organ["attached"] and not organ["ripe"] and organ["birth_day"] == dat
                 and organ["structural_dm_mg"] == 0 and organ["age_degree_days"] == 0,
                 "new organ failed the closing birth boundary")
            expected["birth"].add(i)
            if tissue(organ) == "fruit":
                expected["fruit_set"].add(i)
                parent = current[organ["parent_id"]]
                need(parent["kind"] == "truss_support" and parent["attached"]
                     and (parent["axis_id"], parent["rank"]) == (organ["axis_id"], organ["rank"]),
                     "fruit parent lineage mismatch")
            continue
        prior = previous[i]
        for field in ("parent_id", "axis_id", "rank", "slot", "kind", "birth_day", "curve"):
            need(organ[field] == prior[field], f"immutable organ field changed: {field}")
        if not prior["attached"]:
            need(organ == prior, "removed organ tombstone changed")
            continue
        close(organ["age_degree_days"], prior["age_degree_days"] + (dt if i in stock else 0),
              "organ clock after export")
        need(organ["attached"] == (i not in removed), "attachment change missing matching export")
        if organ["attached"]:
            close(organ["structural_dm_mg"], pre_shedding[i], "per-organ closing stock")
        ripe = prior["ripe"] or (
            tissue(organ) == "fruit" and i in stock and organ["age_degree_days"] >= 607
        )
        need(organ["ripe"] == ripe, "fruit maturity clock mismatch")
        if ripe and not prior["ripe"]:
            expected["ripe"].add(i)
        if i in day["observations"] and organ["age_degree_days"] > 400:
            observation = day["observations"][i]
            if abs(observation) > 1e-15:
                need((i in removed) == (observation < 0), "closing shedding threshold disagrees with observation")
    for kind, ids in expected.items():
        matching = [event for event in day["events"] if event["kind"] == kind]
        need(len(matching) == len(ids) and {event["organ_id"] for event in matching} == ids,
             f"{kind} event records disagree with snapshot transitions")
        need(all(event["exported_structural_dm_mg"] == 0 and event["exported_reserve_ch2o_mg"] == 0
                 for event in matching), "development event carries a spurious export")
    need(all(event["kind"] in expected or event["kind"] in REMOVAL for event in day["events"]),
         "unknown biological event")



def biology_hash(record):
    need(isinstance(record, list) and len(record) == 16 and
         all(type(byte) is int and 0 <= byte <= 255 for byte in record), "invalid native biology hash array")
    return bytes(record).hex()


def semantic_digest(record):
    # This digest links equal reported diagnostics and snapshots in Python.
    # Native case and biology hashes remain separate identities.
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
                          .encode("utf-8")).hexdigest()


def audit_bundle(path, receipt, scenario, records=None, *, scenario_path=None):
    """Stream native bundle records and return verified stocks, fluxes and histories."""
    case_id, depth, horizon = receipt["case_id"], receipt["depth"], receipt["committed_day"]
    demand, source = operator_rules(case_id)
    check_scenario(scenario, case_id, depth)
    root_fields = None
    if records is None:
        from controlled_runner import iter_bundle
        root_fields = set()
        records = iter_bundle(path, raw_fields={"scenario"}, _fields=root_fields)
    metadata, days, snapshots, hashes = {}, [], [], []
    for field, index, value in records:
        if index is None:
            need(field not in metadata, f"duplicate bundle field {field}")
            if field == "scenario" and isinstance(value, bytes):
                from controlled_cases import verify_native_scenario_digest
                verify_native_scenario_digest(scenario_path, value, receipt["case_sha256"])
                value = json.loads(value)
            metadata[field] = value
        elif field == "days":
            need(index == len(days) and index < horizon and value["day"] == index + 1,
                 "unordered native day records")
            try:
                areas, observations = audit_light(value, scenario["days"][index], source)
                summary = {k: v for k, v in value.items() if k not in ("opening_patches", "intervals")}
                summary.update(leaf_areas=areas, observations=observations)
                if index < 27:
                    summary["prefix_digest"] = semantic_digest(value)
                days.append(summary)
                del value
            except (EvidenceError, KeyError, TypeError, ValueError, OverflowError) as error:
                raise EvidenceError(f"DAT {index + 1}: {error}") from error
        elif field == "snapshots":
            need(index == len(snapshots) and index <= horizon, "unordered native snapshots")
            snapshots.append(value)
        elif field == "daily_hashes":
            need(index == len(hashes) and index <= horizon, "unordered biology hashes")
            hashes.append(biology_hash(value))
        else:
            raise EvidenceError(f"unexpected streamed bundle field {field!r}")
    need(len(days) == horizon and len(snapshots) == len(hashes) == horizon + 1,
         "native committed horizon differs from day/snapshot/hash evidence")
    expected = {"format": "cropsim-w4-controlled-run-1", "case_id": case_id,
                "case_sha256": receipt["case_sha256"], "demand_rule": demand,
                "source_rule": source, "subdivision_depth": depth, "committed_day": horizon,
                "forcing_horizon": HORIZON}
    required = expected.keys() | {"scenario", "closing_state", "implementation"}
    need(metadata.keys() == required, "missing or unexpected bundle metadata")
    if root_fields is not None:
        need(root_fields == required | {"days", "snapshots", "daily_hashes"}, "missing or unexpected bundle envelope")
    for key, value in expected.items():
        need(type(metadata[key]) is type(value) and metadata[key] == value, f"bundle {key} mismatch")
    need(strict_equal(metadata["scenario"], scenario), "embedded scenario differs from archived input")
    need(strict_equal(metadata["closing_state"], snapshots[-1]), "closing state differs from terminal snapshot")
    implementation = metadata["implementation"]
    native = implementation["build"]
    declared = receipt["build"]
    git_hash = native["git_hash"]
    match = re.fullmatch(r"(?:.*-g)?([a-f0-9]{12,40})", git_hash)
    need(match and declared["source_revision"].startswith(match[1])
         and native["compiler"] == declared["compiler"] and native["git_dirty"] in (0, False),
         "bundle native build differs from receipt identity")
    need(implementation["profile_revision"] == 1 and implementation["base_file_sha256"] == BASE_SHA
         and implementation["base_revision"] == "b8fa660"
         and isinstance(native["nlohmann_json_version"], str)
         and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", native["nlohmann_json_version"])
         and implementation["hash_policy"] == {"case": "sha256-nlohmann-json-compact-utf8-v1",
                                                "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1"},
         "bundle implementation or hash metadata mismatch")
    if "native_metadata" in declared:
        need(strict_equal(native, declared["native_metadata"]), "native build vector differs from receipt")
    initial = snapshots[0]
    previous = validate_snapshot(initial, 0)
    validate_initial(initial)
    initial_structure = stock_by_class(initial["organs"])
    accumulated = Counter()
    zero_flux = {field: 0 for field in FLUX_UNITS}
    check_material_ledger(initial["cumulative"], zero_flux)
    table = [daily_row(initial, zero_flux, accumulated, {
        "opening_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
        "post_management_reserve_ch2o_mg": initial["reserve_ch2o_mg"],
        "opening_structure_dm_mg": math.fsum(initial_structure.values()),
        "opening_lamina_area_m2": initial_structure["leaf"] * 21.72114e-6,
    })]
    event_history = []
    for dat, (day, after, forcing) in enumerate(zip(days, snapshots[1:], scenario["days"][:horizon],
                                                   strict=True), 1):
        try:
            current = validate_snapshot(after, dat)
            flux, extra = summarize_day(dat, day, forcing, snapshots[dat - 1], after,
                                        previous, current, demand)
            accumulated.update(flux)
            check_material_ledger(after["cumulative"], accumulated)
            table.append(daily_row(after, flux, accumulated, extra))
            check_prefix(initial, initial_structure, after, accumulated)
            event_history.extend(event_row(dat, event, current[event["organ_id"]]) for event in day["events"])
            previous = current
        except (EvidenceError, KeyError, TypeError, ValueError, OverflowError) as error:
            raise EvidenceError(f"DAT {dat}: {error}") from error
    signature = None
    load_preflight = None
    if horizon >= 27:
        signature = {"daily_biology_hashes": hashes[:28],
                     "snapshot_digests": [semantic_digest(snapshot) for snapshot in snapshots[:28]],
                     "day_diagnostic_digests": [day["prefix_digest"] for day in days[:27]]}
        load_preflight = preflight_target(snapshots[27], event_history)
    return {"days": table, "events": event_history, "native_build": native,
            "daily_biology_hashes": hashes, "prefix_signature": signature,
            "load_preflight": load_preflight, "audited_through_dat": horizon}


def preflight_target(snapshot, event_history):
    organs = {organ["id"]: organ for organ in snapshot["organs"]}
    fruit = organs.get(34, {})
    truss = organs.get(18, {})
    stem = organs.get(16, {})
    valid = (
        (fruit.get("kind"), fruit.get("parent_id"), fruit.get("axis_id"), fruit.get("rank"),
         fruit.get("slot"), fruit.get("attached"), fruit.get("ripe"), fruit.get("birth_day"))
        == ("fruit", 18, 0, 6, 1, True, False, 25)
        and (truss.get("kind"), truss.get("axis_id"), truss.get("rank"), truss.get("attached"),
             truss.get("parent_id")) == ("truss_support", 0, 6, True, 16)
        and (stem.get("kind"), stem.get("axis_id"), stem.get("rank"), stem.get("attached"))
        == ("internode", 0, 6, True)
        and fruit["structural_dm_mg"] > 0
        and [(e["dat"], e["organ_id"]) for e in event_history
             if e["kind"] == "fruit_set" and e["organ_id"] == 34] == [(25, 34)]
    )
    return {"valid": valid, "organ_id": 34, "parent_id": fruit.get("parent_id"),
            "structural_dm_mg": fruit.get("structural_dm_mg"),
            "reserve_ch2o_mg": snapshot["reserve_ch2o_mg"]}


def event_row(dat, event, organ):
    return {"dat": dat, **event, **{key: organ[key] for key in ("parent_id", "axis_id", "rank", "slot")},
            "organ_kind": organ["kind"]}


def check_prefix(initial, initial_structure, after, accumulated):
    reserve_exports = math.fsum(accumulated[f"export_{reason}_reserve_ch2o_mg"] for reason in REASONS)
    close(after["reserve_ch2o_mg"] + accumulated["maintenance_paid_ch2o_mg"]
          + accumulated["allocation_ch2o_mg"] + reserve_exports,
          initial["reserve_ch2o_mg"] + accumulated["selected_gross_ch2o_mg"], "prefix carbohydrate balance")
    structure = stock_by_class(after["organs"])
    for category in CLASSES:
        exports = math.fsum(accumulated[f"export_{reason}_{category}_dm_mg"] for reason in REASONS)
        close(structure[category] + exports, initial_structure[category]
              + accumulated[f"structural_gain_{category}_dm_mg"], f"prefix {category} structural balance")


def daily_row(snapshot, flux, accumulated, extra):
    organs = snapshot["organs"]
    stocks = stock_by_class(organs)
    fruit = [organ for organ in organs if organ["kind"] == "fruit" and organ["attached"]]
    removed_fruit = math.fsum(accumulated[f"export_{reason}_fruit_dm_mg"] for reason in REASONS)
    return {"dat": snapshot["day"], **{f"attached_{cat}_dm_mg": value for cat, value in stocks.items()},
            "attached_structure_dm_mg": math.fsum(stocks.values()),
            "attached_plus_removed_fruit_dm_mg": stocks["fruit"] + removed_fruit,
            "attached_fruit_count": len(fruit), "ripe_attached_fruit_count": sum(o["ripe"] for o in fruit),
            "closing_reserve_ch2o_mg": snapshot["reserve_ch2o_mg"], **flux, **extra,
            **{f"cumulative_{field}": accumulated[field] for field in FLUX_UNITS}}


def load_small(path):
    def unique_keys(pairs):
        document = dict(pairs)
        need(len(document) == len(pairs), "duplicate JSON object key")
        return document

    def reject_constant(token):
        raise EvidenceError(f"non-finite JSON constant {token}")

    with path.open("rb") as stream:
        limit = 16 * 1024 * 1024
        raw = stream.read(limit + 1)
    need(len(raw) <= limit, f"oversized receipt, manifest or input: {path.name}")
    return json.loads(raw, object_pairs_hook=unique_keys, parse_constant=reject_constant)


def build_identity(build):
    identity = tuple(build[key] for key in ("executable_sha256", "source_revision", "compiler"))
    need(all(isinstance(value, str) for value in identity) and HEX_SHA.fullmatch(identity[0])
         and re.fullmatch(r"[0-9a-f]{40}", identity[1]) and identity[2].strip(), "incomplete build identity")
    return identity


def effective_status(receipt):
    validation = receipt["validation"]["status"]
    state = receipt["status"]
    need(validation in ("pending", "valid", "invalid", "inconclusive")
         and state in ("planned", "running", "completed", "failed", "interrupted"), "invalid receipt state")
    if validation == "invalid":
        return "invalid"
    if state == "failed":
        unavailable = {"disk-budget", "disk-monitor", "timeout", "dependency-missing", "boundary-unavailable"}
        codes = {error["code"] for error in receipt["errors"]}
        return "inconclusive" if validation == "inconclusive" and codes and codes <= unavailable else "invalid"
    if state == "completed" and validation == "valid":
        return "valid"
    return "inconclusive"


def validate_receipt(receipt, manifest, descriptors, root, verified_archives=None, archive_executor=None,
                     archive_checks=None):
    status = effective_status(receipt)
    need(receipt["schema_version"] == "controlled-run-receipt-1", "unknown receipt schema")
    need(type(receipt["synthetic"]) is bool and receipt["synthetic"] == manifest["synthetic"],
         "mixed synthetic and experimental evidence")
    key = receipt["case_id"], receipt["depth"]
    expected = descriptors[key]
    need(type(key[1]) is int and receipt["input_raw_sha256"] == expected["input_raw_sha256"],
         "receipt case/input identity mismatch")
    build = manifest.get("cross_build") if receipt["mode"] == "cross-compiler" else manifest.get("build")
    need(build_identity(receipt["build"]) == build_identity(build), "receipt build differs from experiment")
    paths = checked_artifacts(root, receipt, verified_archives, archive_executor, archive_checks)
    if status == "valid":
        need(receipt["mode"] in ("direct", "preflight", "repeat", "checkpoint", "continuation", "noop",
                                 "plant-v1", "cross-compiler"), "unknown run mode")
        recorded_checks = {check["name"] for check in receipt["validation"]["checks"] if check["status"] == "valid"}
        checks_by_mode = {"repeat": "same-build-exact-replay", "checkpoint": "same-build-exact-replay",
                          "continuation": "same-build-exact-replay", "noop": "same-build-exact-replay",
                          "plant-v1": "plant-v1-exact-projection", "cross-compiler": "cross-compiler-numeric-discrete"}
        if receipt["mode"] in checks_by_mode:
            need(checks_by_mode[receipt["mode"]] in recorded_checks, "valid control receipt lacks its required check")
        need(receipt["committed_day"] == receipt["target_day"] and type(receipt["committed_day"]) is int
             and 0 <= receipt["committed_day"] <= HORIZON, "receipt committed horizon mismatch")
        if receipt["mode"] != "plant-v1":
            need(isinstance(receipt["case_sha256"], str) and HEX_SHA.fullmatch(receipt["case_sha256"]),
                 "missing native case digest")
        need({"bundle", "scenario", "stdout", "stderr"} <= paths.keys(), "missing required receipt artifacts")
        exit_code = receipt.get("process", {}).get("exit_code", receipt.get("exit_code"))
        need(type(exit_code) is int and exit_code == 0, "valid completed receipt lacks successful exit")
        need(receipt["artifacts"]["scenario"]["sha256"] == receipt["input_raw_sha256"],
             "archived scenario differs from receipt input identity")
        if receipt["mode"] == "direct":
            need(receipt["target_day"] == HORIZON, "direct receipt lacks DAT-80 target")
        if receipt["mode"] == "preflight":
            need(receipt["target_day"] == 27 and "-REF-" in receipt["case_id"], "invalid preflight identity")
    return status, paths


def same_plan(actual, expected):
    for key in ("run_id", "case_id", "depth", "mode", "depends_on", "checkpoint_run_id", "boundary", "optional"):
        need(actual.get(key) == expected.get(key), f"receipt differs from its plan: {key}")
    for key in ("target_day", "from_day"):
        if expected.get(key) is not None:
            need(actual.get(key) == expected[key], f"receipt differs from its plan: {key}")


def audit_receipt_bundle(receipt, bundle_path, scenario_path):
    scenario = load_small(scenario_path)
    audit = audit_bundle(bundle_path, receipt, scenario, scenario_path=scenario_path)
    if receipt["mode"] == "preflight":
        need(audit["load_preflight"]["valid"], "preflight fruit 34 lineage or stock failed")
    return audit


def receipt_index(manifest, descriptors, root, audit_workers=1):
    """Report each planned run, including missing and malformed receipts."""
    need(type(audit_workers) is int and 1 <= audit_workers <= 61, "audit worker count must be between 1 and 61")
    with ThreadPoolExecutor(max_workers=audit_workers) if audit_workers > 1 else nullcontext() as archive_pool:
        return index_receipts(manifest, descriptors, root, audit_workers, archive_pool)


def index_receipts(manifest, descriptors, root, audit_workers, archive_pool):
    plan = manifest.get("plan", [])
    expected = {item["run_id"]: item for item in plan}
    need(len(expected) == len(plan), "duplicate run ID in plan")
    results = {}
    unmatched = []
    verified_archives = {}
    archive_checkpoints = {}
    bundle_jobs = {}
    for index, entry in enumerate(manifest["runs"]):
        fallback = plan[index] if index < len(plan) else {}
        run = dict(entry) if isinstance(entry, dict) else dict(fallback)
        run.update(receipt_path=None, audit_status="inconclusive", audit_error=None)
        try:
            if isinstance(entry, str):
                path = receipt_path(root, entry)
                run["receipt_path"] = entry
                need(path.is_file() and path.stat().st_nlink == 1, "receipt file missing or aliased")
                receipt_digest = digest_file(path)
                declared = manifest.get("receipt_sha256", {})
                receipt = load_small(path)
                run.update(receipt)
                run["receipt_path"] = entry
                run["receipt_raw_sha256"] = receipt_digest
                if "receipt_sha256" in manifest:
                    known = declared.get(entry)
                    need(known == receipt_digest, "receipt hash differs from experiment manifest")
                if expected:
                    need(bool(fallback), "receipt appears outside the experiment plan")
                    same_plan(receipt, fallback)
                artifact_root = root
                relative_root = manifest.get("receipt_artifact_roots", {}).get(entry)
                need("aggregate" not in manifest or relative_root is not None,
                     "aggregate receipt is missing its original artifact root")
                if relative_root is not None:
                    artifact_root = receipt_path(root, relative_root)
                    need(artifact_root.is_dir() and path.is_relative_to(artifact_root),
                         "aggregate receipt lies outside its original artifact root")
                    run["artifact_root"] = relative_root
                checks = []
                archive_checkpoints.setdefault(receipt["run_id"], []).append(checks)
                status, paths = validate_receipt(receipt, manifest, descriptors, artifact_root, verified_archives,
                                                 archive_pool, checks)
                run["audit_status"] = status
                run["audit_scope"] = "receipt and artifacts"
                if status == "valid" and receipt["mode"] in ("direct", "preflight"):
                    bundle_jobs[receipt["run_id"]] = (receipt, paths["bundle"], paths["scenario"])
            else:
                need(isinstance(entry, dict) and entry["status"] == "planned", "unexpected planned run entry")
                if expected:
                    need(bool(fallback), "planned run appears outside the experiment plan")
                    same_plan(run, fallback)
        except (EvidenceError, EOFError, OSError, KeyError, TypeError, ValueError, OverflowError, zlib.error) as error:
            run["audit_status"] = "invalid"
            run["audit_error"] = str(error)
        run_id = run.get("run_id")
        if fallback and run["audit_status"] != "valid":
            # Use frozen plan identity for tampered or unreadable receipts.
            run_id = fallback["run_id"]
            for key, value in fallback.items():
                if key != "status":
                    run[key] = value
        if not run_id:
            unmatched.append(run)
        elif run_id in results:
            results[run_id]["audit_status"] = "invalid"
            results[run_id]["audit_error"] = "duplicate run evidence"
            unmatched.append(run)
        else:
            results[run_id] = run
    for run_id, descriptor in expected.items():
        results.setdefault(run_id, dict(descriptor, receipt_path=None, audit_error=None,
                                        audit_status="inconclusive"))
    for run_id, checkpoint_groups in archive_checkpoints.items():
        run = results.get(run_id)
        if run is None:
            continue
        try:
            for checks in checkpoint_groups:
                for future in checks:
                    future.result()
        except (EOFError, OSError, KeyError, TypeError, ValueError, OverflowError, zlib.error) as error:
            run.update(audit_status="invalid", audit_error=str(error))
    audits = {run_id: job for run_id, job in bundle_jobs.items() if results[run_id]["audit_status"] == "valid"}
    with ProcessPoolExecutor(max_workers=audit_workers) if audit_workers > 1 and audits else nullcontext() as pool:
        pending = {run_id: pool.submit(audit_receipt_bundle, *job) for run_id, job in audits.items()} if pool else {}
        for run_id, job in audits.items():
            run = results[run_id]
            try:
                run["bundle_audit"] = pending[run_id].result() if pool else audit_receipt_bundle(*job)
                run["audit_scope"] = "bundle accounting and artifacts"
            except (EOFError, OSError, KeyError, TypeError, ValueError, OverflowError, zlib.error) as error:
                run.update(audit_status="invalid", audit_error=str(error))
    check_exact_replays(results)
    return results, unmatched


def raw_bundle_identity(artifact):
    if artifact.get("compression") == "gzip":
        return artifact["raw_sha256"], artifact["raw_size_bytes"]
    return artifact["sha256"], artifact["size_bytes"]


def check_exact_replays(runs):
    # Same-build checkpoints can precede their horizon. Compare complete output
    # bytes only where the runner contract calls for byte identity.
    for run in runs.values():
        if run["audit_status"] != "valid":
            continue
        mode = run["mode"]
        if mode == "noop":
            reference_id = run.get("checkpoint_run_id")
        elif mode == "repeat" or (mode == "continuation" and run["target_day"] == HORIZON):
            dependencies = run.get("depends_on", [])
            reference_id = dependencies[0] if dependencies else None
        else:
            continue
        reference = runs.get(reference_id)
        if reference is None or reference["audit_status"] != "valid":
            state = reference["audit_status"] if reference else "inconclusive"
            run.update(audit_status=state, audit_error="same-build replay reference is missing or invalid")
            continue
        if (reference["committed_day"] != run["committed_day"] or
                raw_bundle_identity(reference["artifacts"]["bundle"]) != raw_bundle_identity(run["artifacts"]["bundle"])):
            run.update(audit_status="invalid", audit_error="same-build replay raw bundle bytes differ")


def evidence_status(states):
    if any(state == "invalid" for state in states):
        return "invalid"
    if states and all(state == "valid" for state in states):
        return "valid"
    return "inconclusive"


def validate_load_gate(case_id, depth, audit, preflights):
    reference_id = case_id.replace("-LOD-", "-REF-")
    preflight = preflights.get((reference_id, depth))
    if preflight is None:
        return "inconclusive", "matched REF preflight missing"
    status = preflight["audit_status"]
    if status != "valid" or audit is None:
        return evidence_status([status, "inconclusive"]), "matched REF preflight or direct evidence unavailable"
    reference = preflight["bundle_audit"]
    if audit["prefix_signature"] != reference["prefix_signature"]:
        return "invalid", "direct and matched REF preflight differ before intervention"
    if "-LOD-" in case_id:
        removal = [event for event in audit["events"] if event["kind"] == "thin_fruit"]
        target = reference["load_preflight"]
        if (len(removal) != 1 or (removal[0]["dat"], removal[0]["organ_id"]) != (28, 34)
                or removal[0]["exported_structural_dm_mg"] <= 0):
            return "invalid", "day-28 fruit-34 export does not reduce positive stock exactly once"
        try:
            close(removal[0]["exported_structural_dm_mg"], target["structural_dm_mg"], "preflight fruit export")
        except EvidenceError as error:
            return "invalid", str(error)
    return "valid", None


def cell_index(runs, descriptors, synthetic):
    by_cell = defaultdict(list)
    preflights = {}
    for run in runs.values():
        key = run.get("case_id"), run.get("depth")
        by_cell[key].append(run)
        if run.get("mode") == "preflight":
            if key in preflights:
                preflights[key] = dict(run, audit_status="invalid", audit_error="duplicate preflight receipts")
            else:
                preflights[key] = run
    cells = {}
    for depth in DEPTHS:
        for case_id in CASE_IDS:
            key = case_id, depth
            related = by_cell[key]
            direct = [r for r in related if r.get("mode") == "direct"]
            chosen = direct[0] if direct else {}
            audit = chosen.get("bundle_audit")
            gates = {}
            gates["direct"] = "invalid" if len(direct) > 1 else chosen.get("audit_status", "inconclusive")
            errors = [run["audit_error"] for run in direct if run.get("audit_error")]
            for mode in ("repeat", "checkpoint", "noop", "continuation", "plant-v1", "cross-compiler"):
                controls = [run for run in related if run.get("mode") == mode]
                if mode == "plant-v1" and not case_id.endswith("D1S1"):
                    continue
                gate = [run["audit_status"] for run in controls]
                expected_boundaries = {
                    "checkpoint": {"day-0", "fruit-set", "before-removal", "after-removal", "ripening"},
                    "continuation": {"day-0", "fruit-set", "before-removal", "after-removal", "ripening"},
                    "noop": {"day-0", "fruit-set", "before-removal", "after-removal", "ripening", "horizon"},
                }
                if mode in expected_boundaries and {r.get("boundary") for r in controls} != expected_boundaries[mode]:
                    gate.append("inconclusive")
                if mode != "cross-compiler" or controls:
                    gates[mode] = evidence_status(gate)
                    errors.extend(run["audit_error"] for run in controls if run.get("audit_error"))
            preflight = None
            if "-LOD-" in case_id or "-REF-" in case_id:
                preflight = preflights.get((case_id.replace("-LOD-", "-REF-"), depth))
                gate_status, explanation = validate_load_gate(case_id, depth, audit, preflights)
                gates["preflight"] = gate_status
                if explanation:
                    errors.append(explanation)
            status = evidence_status(list(gates.values()))
            endpoint = {field: audit["days"][-1][field] if audit and audit["audited_through_dat"] == HORIZON else None
                        for field in ESTIMANDS}
            cells[key] = {"case_id": case_id, "depth": depth, "synthetic": synthetic, "status": status,
                          "selected_or_required": key in descriptors, "gates": gates, "errors": errors,
                          "run_ids": [run["run_id"] for run in related],
                          "preflight_run_id": preflight["run_id"] if preflight else None,
                          "endpoint": endpoint, "audit": audit}
    return cells


def contrast_design():
    design = {}
    for treatment in TREATMENTS:
        y00, y01, y10, y11 = (f"CTRLPLANT-{treatment}-{operator}" for operator in OPERATORS)
        design.update({f"{treatment} S at D0": ((y01, 1), (y00, -1)),
                       f"{treatment} S at D1": ((y11, 1), (y10, -1)),
                       f"{treatment} D at S0": ((y10, 1), (y00, -1)),
                       f"{treatment} D at S1": ((y11, 1), (y01, -1)),
                       f"{treatment} D by S": ((y11, 1), (y10, -1), (y01, -1), (y00, 1))})
    for treatment in ("SHA", "LOD"):
        for ops in OPERATORS:
            design[f"{treatment} − REF at {ops}"] = (
                (f"CTRLPLANT-{treatment}-{ops}", 1), (f"CTRLPLANT-REF-{ops}", -1)
            )
    return design


def contrast_rows(cells, synthetic):
    rows = []
    design = contrast_design()
    for depth in DEPTHS:
        for metric, unit in ESTIMANDS.items():
            current = {}
            for name, operands in design.items():
                values = [cells[case_id, depth] for case_id, _ in operands]
                status = evidence_status([cell["status"] for cell in values])
                result = None
                if status == "valid" and all(cell["endpoint"].get(metric) is not None for cell in values):
                    result = math.fsum(cell["endpoint"][metric] * sign
                                       for cell, (_, sign) in zip(values, operands, strict=True))
                elif status == "valid":
                    status = "inconclusive"
                row = {"depth": depth, "metric": metric, "unit": unit, "contrast": name,
                       "operands": [{"case_id": key, "weight": sign} for key, sign in operands],
                       "value": result, "status": status, "synthetic": synthetic}
                current[name] = row
                rows.append(row)
            for treatment in TREATMENTS:
                interaction = current[f"{treatment} D by S"]
                if interaction["status"] == "valid":
                    value = interaction["value"]
                    by_source = current[f"{treatment} S at D1"]["value"] - current[f"{treatment} S at D0"]["value"]
                    by_demand = current[f"{treatment} D at S1"]["value"] - current[f"{treatment} D at S0"]["value"]
                    interaction["interaction_via_source_effects"] = by_source
                    interaction["interaction_via_demand_effects"] = by_demand
                    allowance = 0 if unit == COUNT else 1e-10 + 1e-10 * max(abs(value), abs(by_source), abs(by_demand))
                    if max(abs(value - by_source), abs(value - by_demand)) > allowance:
                        interaction.update(status="invalid", error="interaction identities disagree", value=None)
    return rows


def tolerance_for(unit, contrast):
    if unit == COUNT:
        return 0, 0
    if unit == INCIDENT:
        return 1e-10, 0
    absolute_scales = {DM: 1.0, CH2O: 1.0, INTERCEPTED: .0001}
    return absolute_scales[unit] * (2 if contrast else 1), (.01 if contrast else .005)


def direction(value, band):
    if value > band:
        return "positive"
    if value < -band:
        return "negative"
    return "within absolute resolution"


def refinement(x4, x5, unit, *, contrast=False, status4="valid", status5="valid"):
    absolute, relative = tolerance_for(unit, contrast)
    result = {"depth4": x4, "depth5": x5, "depth4_status": status4, "depth5_status": status5,
              "absolute_scale": absolute, "relative_allowance": relative, "signed_change_4_minus_5": None,
              "absolute_change": None, "relative_change_percent": None, "tolerance": None, "magnitude_pass": None,
              "depth4_direction": None, "depth5_direction": None, "direction_pass": None,
              "direction_unresolved": None, "raw_sign_reversal": None}
    status = evidence_status([status4, status5])
    if status != "valid" or x4 is None or x5 is None:
        return dict(result, status="invalid" if status == "invalid" else "inconclusive")
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in (x4, x5)):
        return dict(result, status="invalid")
    difference = x4 - x5
    tolerance = max(absolute, relative * abs(x5))
    magnitude = abs(difference) <= tolerance
    result.update(signed_change_4_minus_5=difference, absolute_change=abs(difference),
                  tolerance=tolerance, magnitude_pass=magnitude)
    if x5 != 0:
        result["relative_change_percent"] = 100 * difference / abs(x5)
    direction_pass = True
    if contrast:
        class4, class5 = direction(x4, absolute), direction(x5, absolute)
        direction_pass = class4 == class5
        result.update(depth4_direction=class4, depth5_direction=class5,
                      direction_pass=direction_pass, raw_sign_reversal=(x4 < 0 < x5 or x5 < 0 < x4),
                      direction_unresolved="within absolute resolution" in (class4, class5))
    return dict(result, status="locally-agrees" if magnitude and direction_pass else "resolution-sensitive")


def refinement_rows(cells, contrasts, synthetic):
    rows = []
    for case_id in CASE_IDS:
        coarse, fine = cells[case_id, 4], cells[case_id, 5]
        for metric, unit in ESTIMANDS.items():
            result = refinement(coarse["endpoint"][metric], fine["endpoint"][metric], unit,
                                status4=coarse["status"], status5=fine["status"])
            rows.append({"kind": "cell", "quantity": case_id, "metric": metric, "unit": unit,
                         "synthetic": synthetic, **result})
    by_depth = {(r["depth"], r["metric"], r["contrast"]): r for r in contrasts}
    for metric, unit in ESTIMANDS.items():
        for name in contrast_design():
            coarse, fine = by_depth[4, metric, name], by_depth[5, metric, name]
            result = refinement(coarse["value"], fine["value"], unit, contrast=True,
                                status4=coarse["status"], status5=fine["status"])
            rows.append({"kind": "contrast", "quantity": name, "metric": metric, "unit": unit,
                         "synthetic": synthetic, **result})
    return rows


def compare_discrete_events(events_low, events_high, low_depth, high_depth):
    fields = ("kind", "organ_id", "organ_kind", "parent_id", "axis_id", "rank", "slot")
    low = [(tuple(row[field] for field in fields), row["dat"]) for row in events_low]
    high = [(tuple(row[field] for field in fields), row["dat"]) for row in events_high]
    by_low, by_high = dict(low), dict(high)
    return low == high, [
        {**dict(zip(fields, key, strict=True)), f"dat{low_depth}": by_low.get(key),
         f"dat{high_depth}": by_high.get(key)}
        for key in sorted(by_low.keys() | by_high.keys()) if by_low.get(key) != by_high.get(key)
    ]


def compare_coarse_reports(coarse, current, coarse_digest):
    need(coarse["schema_version"] == "controlled-report-1" and coarse["synthetic"] == current["synthetic"],
         "coarse report schema or evidence type differs")
    if not current["synthetic"]:
        need(build_identity(coarse["build"]) == build_identity(current["build"]), "coarse report primary build differs")
        need(coarse.get("cross_build") is None or current.get("cross_build") is None or
             build_identity(coarse["cross_build"]) == build_identity(current["cross_build"]),
             "coarse report cross build differs")
    need(coarse["estimand_units"] == current["estimand_units"], "coarse report estimand units differ")
    comparisons = []
    for kind, table, column in (("cell", "dat80_endpoints", "case_id"),
                                ("contrast", "contrasts", "contrast")):
        baseline = {(row[column], row["metric"]): row for row in coarse[table] if row["depth"] == 1}
        for row in current[table]:
            if row["depth"] != 4:
                continue
            original = baseline.get((row[column], row["metric"]), {})
            x1, x4 = original.get("value"), row["value"]
            state1, state4 = original.get("status", "inconclusive"), row["status"]
            status = evidence_status([state1, state4])
            if status == "valid" and (x1 is None or x4 is None):
                status = "inconclusive"
            difference = x4 - x1 if status == "valid" else None
            if difference is not None:
                need(math.isfinite(difference), "nonfinite depth-1 versus depth-4 comparison")
            comparisons.append({"kind": kind, "quantity": row[column], "metric": row["metric"], "unit": row["unit"],
                                "depth1": x1, "depth4": x4, "depth1_status": state1, "depth4_status": state4,
                                "signed_change_4_minus_1": difference, "abs_change": abs(difference)
                                if difference is not None else None, "status": status, "synthetic": current["synthetic"]})
    index1 = {cell["case_id"]: cell["status"] for cell in coarse["cells"] if cell["depth"] == 1}
    index4 = {cell["case_id"]: cell["status"] for cell in current["cells"] if cell["depth"] == 4}
    histories = []
    for case_id in CASE_IDS:
        state = evidence_status([index1.get(case_id, "inconclusive"), index4.get(case_id, "inconclusive")])
        history = {"case_id": case_id, "status": state, "ordered_history_equal": None, "changed_events": None}
        if state == "valid":
            old = [row for row in coarse["events"] if row["depth"] == 1 and row["case_id"] == case_id]
            now = [row for row in current["events"] if row["depth"] == 4 and row["case_id"] == case_id]
            history["ordered_history_equal"], history["changed_events"] = compare_discrete_events(old, now, 1, 4)
        histories.append(history)
    baseline_counts = Counter(index1.values())
    baseline_coverage = {state: baseline_counts[state] for state in ("valid", "inconclusive", "invalid")}
    return {"coarse_report_sha256": coarse_digest, "baseline_depth1_coverage": baseline_coverage,
            "comparison": comparisons, "event_histories": histories}


def compare_histories(cells, synthetic):
    comparisons = []
    daily = []
    for case_id in CASE_IDS:
        left, right = cells[case_id, 4], cells[case_id, 5]
        a, b = left["audit"], right["audit"]
        status = evidence_status([left["status"], right["status"]])
        row = {"case_id": case_id, "synthetic": synthetic, "status": status,
               "changed_events": None, "ordered_history_equal": None}
        comparisons.append(row)
        if not a or not b:
            continue
        row["ordered_history_equal"], row["changed_events"] = compare_discrete_events(
            a["events"], b["events"], 4, 5
        )
        for metric, unit in DAY_UNITS.items():
            measured = [(u[metric] - v[metric], u["dat"]) for u, v in zip(a["days"], b["days"], strict=False)
                        if u.get(metric) is not None and v.get(metric) is not None]
            if measured:
                difference, dat = max(measured, key=lambda pair: abs(pair[0]))
                daily.append({"case_id": case_id, "metric": metric, "unit": unit, "dat": dat,
                              "signed_change_4_minus_5": difference, "absolute_change": abs(difference),
                              "status": status, "synthetic": synthetic})
    return comparisons, daily


def assemble_report(cells, runs, synthetic, build=None, cross_build=None, unmatched=()):
    contrasts = contrast_rows(cells, synthetic)
    refined = refinement_rows(cells, contrasts, synthetic)
    histories, daily_discrepancies = compare_histories(cells, synthetic)
    cell_rows = []
    daily = []
    endpoints = []
    event_rows = []
    for cell in cells.values():
        context = {key: cell[key] for key in ("case_id", "depth", "status", "synthetic")}
        cell_rows.append({key: value for key, value in cell.items() if key not in ("audit", "endpoint")})
        endpoints.extend(dict(context, metric=metric, unit=unit, value=cell["endpoint"][metric])
                         for metric, unit in ESTIMANDS.items())
        if cell["audit"]:
            daily.extend(context | day for day in cell["audit"]["days"])
            event_rows.extend(context | event for event in cell["audit"]["events"])
    coverage_by_depth = {}
    for depth in DEPTHS:
        counts = Counter(cell["status"] for cell in cells.values() if cell["depth"] == depth)
        coverage_by_depth[depth] = {state: counts[state] for state in ("valid", "inconclusive", "invalid")}
    evidence = []
    for run in (*runs.values(), *unmatched):
        row = {key: value for key, value in run.items() if key != "bundle_audit"}
        if run.get("bundle_audit"):
            audit = run["bundle_audit"]
            for key in ("native_build", "daily_biology_hashes", "audited_through_dat", "load_preflight"):
                row[key] = audit[key]
        evidence.append(row)
    return {"schema_version": "controlled-report-1", "synthetic": synthetic, "build": build,
            "cross_build": cross_build, "coverage_by_depth": coverage_by_depth,
            "refinement_coverage": dict(Counter(r["status"] for r in refined)),
            "cells": cell_rows, "evidence_receipts": evidence,
            "estimand_units": ESTIMANDS, "daily_units": DAY_UNITS, "dat80_endpoints": endpoints,
            "days": daily, "events": event_rows, "contrasts": contrasts, "refinement": refined,
            "event_history_comparison": histories, "largest_daily_discrepancies": daily_discrepancies}


def table(headers, rows, links=None):
    labels = "".join(f"<th scope='col'>{html.escape(str(header))}</th>" for header in headers)
    lines = ["<table><thead><tr>", labels, "</tr></thead><tbody>"]
    for row in rows:
        lines.append("<tr>")
        for header in headers:
            value = row.get(header)
            displayed = "—" if value is None else str(value)
            if isinstance(value, float):
                displayed = format(value, ".12g")
            if isinstance(value, (dict, list)):
                displayed = json.dumps(value, ensure_ascii=False, sort_keys=True)
            escaped = html.escape(displayed, quote=True)
            if links and header == "receipt_path" and value and value in links:
                escaped = f'<a href="{html.escape(links[value], quote=True)}">{escaped}</a>'
            lines.append(f"<td>{escaped}</td>")
        lines.append("</tr>")
    return "".join(lines + ["</tbody></table>"])


def has_completed_bundle(report):
    return any(run.get("status") == "completed" and run.get("audited_through_dat") is not None
               for run in report["evidence_receipts"])


def report_html(report, links):
    heading = "W4 controlled comparison"
    completed_bundle = has_completed_bundle(report)
    qualifier = "Archived experiment evidence" if completed_bundle else "Experiment plan · no completed bundle evidence"
    if report["synthetic"]:
        qualifier = ("Synthetic demonstration · fabricated fixture evidence" if completed_bundle
                     else "Synthetic demonstration · experiment plan with no completed bundle evidence")
    coverage = [{"depth": depth, **counts} for depth, counts in report["coverage_by_depth"].items()]
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>W4 controlled comparison</title>
<style>
:root{color-scheme:light;--text:#142823;--muted:#465e54;--line:#d5e0d9;--paper:#f7f9f6;--accent:#155945}
body{margin:0;background:var(--paper);color:var(--text);font:16px/1.5 system-ui,sans-serif}
main{max-width:86rem;margin:auto;padding:2rem clamp(1rem,4vw,4rem) 4rem}
h1{font-size:clamp(2rem,4vw,3.8rem);line-height:1.04;margin:.25rem 0 1rem}
h2{border-top:1px solid var(--line);padding-top:1.2rem;margin-top:2rem}
p{max-width:80ch}a{color:var(--accent)}.eyebrow{color:var(--accent);font-weight:700}
.scroll{overflow:auto;max-height:36rem;border:1px solid var(--line);background:white}
table{width:100%;border-collapse:collapse;font-size:.85rem;font-variant-numeric:tabular-nums}
th,td{text-align:left;vertical-align:top;padding:.45rem .7rem;border-bottom:1px solid var(--line)}
th{position:sticky;top:0;background:#e6efe8;white-space:nowrap}td{overflow-wrap:anywhere}
details{margin:.5rem 0;border-bottom:1px solid var(--line);padding-bottom:.5rem}
summary{cursor:pointer;font-weight:650}code{overflow-wrap:anywhere}
</style><main>""",
    f'<p class="eyebrow">{html.escape(qualifier)}</p><h1>{heading}</h1>',
    "<p>DAT 80 is the endpoint. Depth 1 provides regression coverage. Depth 4 is the baseline "
    "and depth 5 is the reference for local magnitude and direction decisions. Within-band "
    "contrast directions are unresolved. Local agreement applies to each named quantity at "
    "these two depths. Empirical accuracy, a continuum error bound and whole-trajectory "
    "agreement require separate evidence.</p>",
    "<p>Attached plus removed fruit is a standing stock plus cumulative exported stock. "
    "Ripe attached fruit is recorded as a separate count. The modeled Beer and leaf gross "
    "diagnostics accompany the gross selected for the carbohydrate ledger.</p>",
    '<nav aria-label="Report sections"><a href="#coverage">Coverage</a> · '
    '<a href="#results">Endpoints and contrasts</a> · <a href="#events">Events</a> · '
    '<a href="#evidence">Evidence</a></nav>',
    '<p><a href="report.json">Complete JSON</a> · <a href="days.csv">DAT tables and daily fluxes</a> · '
    '<a href="endpoints.csv">DAT-80 CSV</a> · <a href="contrasts.csv">Contrast CSV</a> · '
    '<a href="refinement.csv">Refinement CSV</a> · <a href="events.csv">Event CSV</a> · '
    '<a href="daily-discrepancies.csv">Largest daily differences</a></p>',
    '<h2 id="coverage">Coverage and validation</h2><div class="scroll">',
    table(("depth", "valid", "inconclusive", "invalid"), coverage),
    '</div><details><summary>Individual cells and gates</summary><div class="scroll">',
    table(("case_id", "depth", "status", "gates", "errors"), report["cells"]), "</div></details>",
    '<h2 id="results">DAT-80 endpoints and signed contrasts</h2>',
    "<p>Magnitude uses the larger of the prespecified absolute and relative allowances. "
    "A direction-class change fails agreement even when magnitude passes.</p>"]
    if "depth1_vs_depth4" in report:
        baseline = report["depth1_vs_depth4"]["baseline_depth1_coverage"]
        noun = "cell" if baseline["valid"] == 1 else "cells"
        scope = ("<p>The coverage table counts only receipts in this experiment manifest. "
                 f"The archived depth-1 report supplies {baseline['valid']} valid baseline {noun} "
                 "for the descriptive depth-1 to depth-4 comparison.</p>")
        parts.insert(-2, scope)
    for metric, unit in report["estimand_units"].items():
        rows = [r for r in report["refinement"] if r["metric"] == metric]
        parts.append(f'<details><summary>{html.escape(metric.replace("_", " "))} · {html.escape(unit)}</summary>')
        for depth, title in ((1, "Depth 1 exploration and regression"),
                             (4, "Depth 4 endpoints and signed effects"),
                             (5, "Depth 5 endpoints and signed effects")):
            measured = [
                {"kind": "cell", "quantity": row["case_id"], "value": row["value"], "status": row["status"]}
                for row in report["dat80_endpoints"] if row["depth"] == depth and row["metric"] == metric
            ] + [
                {"kind": "contrast", "quantity": row["contrast"], "value": row["value"], "status": row["status"]}
                for row in report["contrasts"] if row["depth"] == depth and row["metric"] == metric
            ]
            if any(row["value"] is not None for row in measured):
                parts.append(f'<h3>{title}</h3><div class="scroll">')
                parts.append(table(("kind", "quantity", "value", "status"), measured))
                parts.append("</div>")
        if "depth1_vs_depth4" in report:
            pairs = [row for row in report["depth1_vs_depth4"]["comparison"] if row["metric"] == metric]
            parts.append('<h3>Descriptive depth 1 to 4 change</h3><div class="scroll">')
            parts.append(table(("kind", "quantity", "depth1", "depth4", "signed_change_4_minus_1",
                                "abs_change", "status"), pairs))
            parts.append("</div>")
        parts.append('<h3>Depth 4 and 5 refinement</h3><div class="scroll">')
        parts.append(table(("kind", "quantity", "depth4", "depth5", "signed_change_4_minus_5",
                            "absolute_change", "tolerance", "magnitude_pass", "depth4_direction",
                            "depth5_direction", "direction_pass", "direction_unresolved",
                            "raw_sign_reversal", "status"), rows))
        parts.append("</div></details>")
    changes = []
    histories = []
    for row in report["event_history_comparison"]:
        histories.append({**row, "changed_count": len(row["changed_events"])
                          if row["changed_events"] is not None else None})
        changes.extend({"case_id": row["case_id"], **event} for event in row["changed_events"] or [])
    if "depth1_vs_depth4" in report:
        coarse_histories = report["depth1_vs_depth4"]["event_histories"]
        differences = [{"case_id": row["case_id"], **event}
                       for row in coarse_histories for event in row["changed_events"] or []]
        parts.extend(('<h2>Descriptive depth 1 to 4 comparison</h2>',
                      '<p>Signed differences use depth 4 minus depth 1. The depth-4/5 acceptance '
                      'tolerances apply only to depths 4 and 5.</p>',
                      '<p><a href="depth1-vs-depth4.csv">Endpoint and contrast changes</a> ? '
                      '<a href="depth1-vs-depth4-events.csv">Event changes</a></p><div class="scroll">',
                      table(("case_id", "status", "ordered_history_equal"), coarse_histories),
                      '</div><details><summary>Changed event identities or days</summary><div class="scroll">',
                      table(("case_id", "kind", "organ_id", "organ_kind", "parent_id", "axis_id",
                             "rank", "slot", "dat1", "dat4"), differences), "</div></details>"))
    parts.extend(('<h2 id="events">Discrete histories at depths 4 and 5</h2><div class="scroll">',
                  table(("case_id", "status", "ordered_history_equal", "changed_count"), histories),
                  '</div><details><summary>Changed event identities or days</summary><div class="scroll">',
                  table(("case_id", "kind", "organ_id", "organ_kind", "parent_id", "axis_id",
                         "rank", "slot", "dat4", "dat5"), changes), "</div></details>",
                  '<h2 id="evidence">Run receipts and build identity</h2>',
                  f'<p>Primary build <code>{html.escape(json.dumps(report["build"], ensure_ascii=False))}</code></p>',
                  f'<p>Cross build <code>{html.escape(json.dumps(report["cross_build"], ensure_ascii=False))}</code></p>',
                  '<div class="scroll">',
                  table(("run_id", "mode", "target_day", "committed_day", "audit_status", "audit_error",
                         "input_raw_sha256", "case_sha256", "receipt_path", "artifact_root", "artifacts"),
                        report["evidence_receipts"], links),
                  "</div>"))
    if "aggregate_provenance" in report:
        provenance = report["aggregate_provenance"]
        parts.extend((
            "<h3>Original case evidence</h3>",
            f'<p>{provenance["active_source_receipts"]} source receipts and '
            f'{provenance["unique_active_receipts"]} unique active receipt IDs.</p>',
            '<div class="scroll">',
            table(("path", "sha256", "counts"), provenance["sources"]),
            "</div><details><summary>Byte-identical duplicate preflight evidence</summary>",
            '<div class="scroll">',
            table(("run_id", "raw_sha256", "raw_size_bytes", "retained", "duplicate"), provenance["extra_preflights"]),
            "</div></details>",
        ))
    parts.append("</main></html>")
    return "\n".join(parts)


def csv_value(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return value


def write_csv(path, rows, fields):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: csv_value(row.get(key)) for key in fields})


def publish_report(report, root, output):
    output = output.absolute()
    parent = output.parent.resolve(strict=True)
    need(output.parent == parent, "report destination uses an aliased parent path")
    need(not output.exists() and not output.is_symlink(), "report output root already exists")
    links = {}
    for run in report["evidence_receipts"]:
        relative = run.get("receipt_path")
        if relative and run.get("receipt_raw_sha256"):
            checked = receipt_path(root, relative)
            try:
                links[relative] = quote(Path(os.path.relpath(checked, output)).as_posix(), safe="/")
            except ValueError:
                links[relative] = checked.as_uri()
    with TemporaryDirectory(prefix=".controlled-report-", dir=parent) as tmp:
        staged = Path(tmp) / "report"
        staged.mkdir()
        (staged / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False) + "\n",
                                             encoding="utf-8")
        (staged / "index.html").write_text(report_html(report, links), encoding="utf-8")
        context = ("case_id", "depth", "status", "synthetic")
        write_csv(staged / "days.csv", report["days"], (*context, "dat", *DAY_UNITS))
        write_csv(staged / "endpoints.csv", report["dat80_endpoints"], (*context, "metric", "unit", "value"))
        write_csv(staged / "events.csv", report["events"], (*context, "dat", "kind", "organ_id", "organ_kind",
                  "parent_id", "axis_id", "rank", "slot", "exported_structural_dm_mg", "exported_reserve_ch2o_mg"))
        write_csv(staged / "contrasts.csv", report["contrasts"], (
            "depth", "metric", "unit", "contrast", "value", "status", "synthetic", "operands",
            "interaction_via_source_effects", "interaction_via_demand_effects", "error"))
        write_csv(staged / "refinement.csv", report["refinement"], tuple(report["refinement"][0]))
        write_csv(staged / "daily-discrepancies.csv", report["largest_daily_discrepancies"], (
            "case_id", "metric", "unit", "dat", "signed_change_4_minus_5", "absolute_change", "status", "synthetic"))
        if "depth1_vs_depth4" in report:
            descriptive = report["depth1_vs_depth4"]
            write_csv(staged / "depth1-vs-depth4.csv", descriptive["comparison"], tuple(descriptive["comparison"][0]))
            write_csv(staged / "depth1-vs-depth4-events.csv",
                      [{"case_id": row["case_id"], "status": row["status"], **event}
                       for row in descriptive["event_histories"] for event in row["changed_events"] or []],
                      ("case_id", "status", "kind", "organ_id", "organ_kind", "parent_id",
                       "axis_id", "rank", "slot", "dat1", "dat4"))
        # Reserve the destination atomically before publishing individual files.
        output.mkdir(exist_ok=False)
        for path in staged.iterdir():
            path.rename(output / path.name)


def build_report(manifest_path, output, coarse_report_path=None, audit_workers=1):
    path = Path(manifest_path).resolve(strict=True)
    manifest = load_small(path)
    need(manifest["schema_version"] == "controlled-experiment-1" and type(manifest["synthetic"]) is bool,
         "unsupported experiment manifest or missing synthetic flag")
    descriptors = {}
    for case in manifest["cases"]:
        key = case["case_id"], case["depth"]
        need(key not in descriptors and key[0] in CASE_IDS and type(key[1]) is int and key[1] in DEPTHS,
             "duplicate or unknown case descriptor")
        need(isinstance(case["input_raw_sha256"], str) and HEX_SHA.fullmatch(case["input_raw_sha256"])
             and (case["demand_rule"], case["source_rule"]) == operator_rules(key[0]), "invalid case input identity")
        descriptors[key] = case
    root = path.parent
    output = Path(output)
    need(not output.exists() and not output.is_symlink(), "report output root already exists")
    runs, unmatched = receipt_index(manifest, descriptors, root, audit_workers)
    synthetic = manifest["synthetic"]
    cells = cell_index(runs, descriptors, synthetic)
    report = assemble_report(cells, runs, synthetic, manifest.get("build"), manifest.get("cross_build"), unmatched)
    if "aggregate" in manifest:
        report["aggregate_provenance"] = manifest["aggregate"]
    if coarse_report_path is not None:
        coarse_path = Path(coarse_report_path).resolve(strict=True)
        report["depth1_vs_depth4"] = compare_coarse_reports(load_small(coarse_path), report, digest_file(coarse_path))
    publish_report(report, root, output)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="controlled experiment manifest")
    parser.add_argument("--out", type=Path, required=True, help="new report directory")
    parser.add_argument("--coarse-report", type=Path, help="depth-1 report.json for descriptive depth comparison")
    parser.add_argument("--audit-workers", type=int, default=1, help="parallel archive checks and bundle audits")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.manifest, args.out, args.coarse_report, args.audit_workers)
    except (EvidenceError, OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        parser.error(str(error))
    label = "experiment evidence report" if has_completed_bundle(report) else "coverage report"
    if report["synthetic"]:
        label = f"synthetic {label}"
    print(f"Wrote {label} to {args.out}")


if __name__ == "__main__":
    main()
