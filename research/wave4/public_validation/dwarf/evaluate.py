"""Evaluate the independently admitted 4TU dwarf transfer tests."""

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean, median

from research.wave4.public_validation import custody, native_witness
from research.wave4.public_validation.dwarf import extract as source, native, scenarios


CONTRACT_PATH = "research/wave4/public_validation/contracts/dwarf.json"
CONTRACT_COMMIT = "d38631169bc4399efaba2d02427eed19b6215d0b"
REVIEW_COMMIT = "30131ee0bcaa1b74ffd8256c6a0497ffa718bc81"
FOLIAGE = "dwarf_foliage_area_capacity"
FRUIT = "dwarf_standing_fruit_capacity"
DMC = "dwarf_fruit_dmc"
HELD = "validation"
COUNT_COLUMNS = ("n ripen fruits (#)", "n green fruits (#)", "n. tot fruits (#)")
ARCHIVE_ARTIFACTS = ("source_manifest.json", "source_audit.json", "extraction_manifest.json", "scenario_manifest.json")


def result_row(row, observed, predicted, **extras):
    return {"sample_id": source.locator(row), "group": row["sampling_cohort"], "role": row["endpoint_role"],
            "observed": observed, "predicted": predicted, "shortfall": observed - predicted, **extras}


def by_group(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    return dict(sorted(groups.items()))


def group_stat(rows, field):
    vals = [row[field] for row in rows if row[field] is not None]
    return {"n": len(vals), "median": median(vals) if vals else None,
            "range": [min(vals), max(vals)] if vals else None,
            "above_zero": sum(value > 0 for value in vals)}


def inconclusive_groups(rows, groups, minimum_count):
    expected = {row["sampling_cohort"]: row["endpoint_role"] for row in rows}
    eligible = {group["group"]: minimum_count(group) for group in groups}
    return [{"group": group, "role": role, "scored": eligible.get(group, 0), "minimum_required": 3}
            for group, role in sorted(expected.items()) if eligible.get(group, 0) < 3]


def foliage_scores(rows, discrepancies, contract):
    coefficient = contract["upper_cm2_per_g"]
    min_blade_share = contract["minimum_native_blade_share"]
    records, excluded = [], []
    for row in rows:
        raw = row["raw"]
        measured_area = source.number(raw[source.LEAF_AREA])
        measured_dry_g = source.number(raw["DW leaves (g)"])
        if measured_area is None or measured_dry_g is None or min(measured_area, measured_dry_g) <= 0:
            excluded.append({"sample_id": source.locator(row), "group": row["sampling_cohort"],
                             "reason": "missing_or_nonpositive_paired_area_or_leaf_dw"})
            continue
        area, leaf_dw = float(measured_area), float(measured_dry_g)
        upper = coefficient * leaf_dw
        blade = upper / min_blade_share
        records.append(result_row(row, area, upper, leaf_dw_g=leaf_dw,
                                  has_discrepant_total=source.locator(row) in discrepancies,
                                  whole_ratio=area / upper, blade_ratio=area / blade,
                                  blade_upper=blade, blade_shortfall=area - blade))
    groups = []
    for name, members in by_group(records).items():
        retained = [row for row in members if not row["has_discrepant_total"]]
        groups.append({"group": name, "role": members[0]["role"], "n": len(members),
                       "whole_shortfall": group_stat(members, "shortfall"), "blade_shortfall": group_stat(members, "blade_shortfall"),
                       "whole_median_ratio": median(r["whole_ratio"] for r in members),
                       "blade_median_ratio": median(r["blade_ratio"] for r in members),
                       "exclusion_sensitivity": {"n": len(retained), "whole_shortfall": group_stat(retained, "shortfall"),
                                                 "blade_shortfall": group_stat(retained, "blade_shortfall"),
                                                 "whole_median_ratio": median(r["whole_ratio"] for r in retained) if retained else None,
                                                 "blade_median_ratio": median(r["blade_ratio"] for r in retained) if retained else None}})
    heldout = [row for row in groups if row["role"] == HELD and row["n"] >= 3]
    robust = [row["group"] for row in heldout if row["blade_median_ratio"] > 1.05]
    tissue = [row["group"] for row in heldout if row["whole_median_ratio"] > 1.05 and row["blade_median_ratio"] <= 1.05]
    no_totals = [row["group"] for row in heldout if row["exclusion_sensitivity"]["n"] >= 3 and
                 row["exclusion_sensitivity"]["blade_median_ratio"] > 1.05]
    return {"rows": records, "excluded": excluded, "groups": groups, "incompatible_groups": robust,
            "tissue_sensitive_groups": tissue, "incompatible_groups_without_discrepant_totals": no_totals,
            "inconclusive_groups": inconclusive_groups(rows, groups, lambda group: group["n"]),
            "verdict": "incompatible" if robust else "tissue_sensitive" if tissue else "no_detected_incompatibility"}


def integer_count(count):
    return count is not None and count >= 0 and count == count.to_integral_value()


def fruit_count_scores(rows, timelines):
    records, excluded, components_alone = [], [], []
    for row in rows:
        source_id = source.locator(row)
        group = row["sampling_cohort"]
        coverage = row["coverage"]
        if not coverage["date_inside_timestamp_span"] or not coverage["temperature_complete_preceding"]:
            excluded.append({"sample_id": source_id, "group": group, "reason": "incomplete_temperature_history"})
            continue
        raw = row["raw"]
        ripe, green, total = [source.number(raw[label]) for label in COUNT_COLUMNS]
        if not (integer_count(ripe) and integer_count(green)):
            excluded.append({"sample_id": source_id, "group": group, "reason": "missing_or_invalid_ripe_green_components"})
            continue
        dat = coverage["dat_from_stage_i_calendar"]
        if dat != row["dat_from_stage_i_das"]:
            raise ValueError(f"Calendar and DAS disagree for {source_id}")
        timeline = timelines[f"trial-{row['trial']}-thermal"]
        capacity = timeline[dat]["issued_fruit_slots"]
        prior = timeline[dat - 1]["issued_fruit_slots"] if dat > 0 else None
        late = timeline[dat + 1]["issued_fruit_slots"] if coverage["temperature_complete_including_date"] else None
        observed = int(ripe + green)
        record = result_row(row, observed, capacity, dat=dat, prior_capacity=prior, late_capacity=late,
                            prior_shortfall=observed - prior if prior is not None else None,
                            late_shortfall=observed - late if late is not None else None)
        components_alone.append(record)
        if total is not None and total != observed:
            excluded.append({"sample_id": source_id, "group": group, "reason": "uses_different_reported_total_count",
                             "component_sum": observed, "reported_total": str(total)})
        else:
            records.append(record)
    groups = fruit_groups(records)
    sensitivity_groups = fruit_groups(components_alone)
    robust = [row["group"] for row in groups if row["role"] == HELD and row["late"]["n"] >= 3 and row["late"]["median"] >= 1]
    clock = [row["group"] for row in groups if row["role"] == HELD and row["primary"]["n"] >= 3 and
             row["primary"]["median"] > 0 and row["group"] not in robust]
    primary_ids = {row["sample_id"] for row in records}
    return {"rows": records, "excluded": excluded, "groups": groups, "incompatible_groups": robust,
            "clock_sensitive_groups": clock, "component_only_groups": sensitivity_groups,
            "inconclusive_groups": inconclusive_groups(rows, groups, lambda group: group["late"]["n"]),
            "component_only_extra_rows": [row for row in components_alone
                                          if row["sample_id"] not in primary_ids],
            "verdict": "incompatible" if robust else "clock_sensitive" if clock else "no_detected_incompatibility"}


def fruit_groups(records):
    return [{"group": name, "role": members[0]["role"], "primary": group_stat(members, "shortfall"),
             "early": group_stat(members, "prior_shortfall"), "late": group_stat(members, "late_shortfall")}
            for name, members in by_group(records).items()]


def dmc_weeks(eligible, weekday):
    grouped = defaultdict(list)
    for row in eligible:
        day = date.fromisoformat(row["date"])
        start = day - source.DAY * ((day.weekday() - weekday) % 7)
        grouped[row["folder"], start].append(row)
    weeks = []
    for (folder, start), records in sorted(grouped.items()):
        observations = sorted({source.number(row["fruit_dm_fraction"]) * 100 for row in records})
        weeks.append({"sample_id": f"{folder}/week-start-{start}", "week_start": start.isoformat(),
                      "group": folder, "role": records[0]["source_model_role"], "observed": float(median(observations)),
                      "source_rows": [source.locator(row) for row in records],
                      "distinct_source_values_percent": [float(value) for value in observations],
                      "duplicate_fraction_rows": len(records) - len(observations)})
    return weeks


def dmc_aggregate(weeks, predicted, heldout_trials):
    grouped = by_group(weeks)
    groups = []
    for name, records in grouped.items():
        differences = [predicted - row["observed"] for row in records]
        groups.append({"group": name, "role": records[0]["role"], "n": len(records),
                       "bias": mean(differences), "mae": mean(abs(diff) for diff in differences),
                       "rmse": math.sqrt(mean(diff * diff for diff in differences)),
                       "multivalue_weeks": sum(len(row["distinct_source_values_percent"]) > 1 for row in records),
                       "duplicate_fraction_rows": sum(row["duplicate_fraction_rows"] for row in records)})
    summaries = {}
    for role in (HELD, "calibration_adaptation"):
        subset = [row for row in groups if row["role"] == role]
        summaries[role] = {"n": len(subset),
                           "equal_cohort_mean": {field: mean(row[field] for row in subset) for field in ("bias", "mae", "rmse")},
                           "ranges": {field: [min(row[field] for row in subset), max(row[field] for row in subset)]
                                      for field in ("bias", "mae", "rmse")}} if subset else {"n": 0}
    missing = heldout_trials - {row["group"] for row in groups if row["role"] == HELD}
    failures = [row["group"] for row in groups if row["role"] == HELD and row["mae"] > 1.0]
    return {"prediction_percent": predicted, "groups": groups, "role_summaries": summaries,
            "failing_heldout_groups": failures, "missing_heldout_groups": sorted(missing),
            "verdict": "inconclusive" if missing else "incompatible" if failures else "agrees_under_tolerance"}


def dmc_scores(rows, contract, heldout_folders):
    eligible, excluded = [], []
    for row in rows:
        raw = row["raw"]
        values = [source.number(raw[source.FRESH_YIELD]), source.number(raw["Number of fruits (#/m2)"]),
                  source.number(row["fruit_dm_fraction"]) if row["fruit_dm_fraction"] is not None else None]
        if any(value is None or value <= 0 for value in values):
            excluded.append({"sample_id": source.locator(row), "group": row["folder"],
                             "reason": "requires_positive_fresh_yield_fruit_count_and_dmc"})
        else:
            eligible.append(row)
    monday = dmc_weeks(eligible, 0)
    thursday = dmc_weeks(eligible, 3)
    primary = contract["primary_percent"]
    heldout_trials = {row["folder"] for row in rows if row["trial"] in heldout_folders}
    primary_result = dmc_aggregate(monday, primary, heldout_trials)
    shifted_result = dmc_aggregate(thursday, primary, heldout_trials)
    verdict = (primary_result["verdict"] if primary_result["verdict"] == shifted_result["verdict"]
               else "grouping_sensitive")
    for row in monday:
        row["predicted"] = primary
        row["residual"] = primary - row["observed"]
    return {"rows": monday, "shifted_weeks": thursday, "excluded": excluded, "primary": primary_result,
            "shifted_primary": shifted_result, "verdict": verdict,
            "eligible_production_rows_by_role": dict(Counter(row["source_model_role"] for row in eligible)),
            "prior_sensitivities": [{"monday": dmc_aggregate(monday, percent, heldout_trials),
                                    "thursday": dmc_aggregate(thursday, percent, heldout_trials)}
                                   for percent in contract["sensitivity_percent"]]}


def contract_identity():
    data = native_witness.git_blob(source.ROOT, CONTRACT_COMMIT, CONTRACT_PATH)
    review = native_witness.git_blob(source.ROOT, REVIEW_COMMIT, "docs/handoffs/W4_PUBLIC_DATASET_ADMISSION_REVIEW.md")
    if CONTRACT_COMMIT.encode() not in review:
        raise ValueError("Independent review does not name this 4TU contract revision")
    return json.loads(data), {"path": CONTRACT_PATH, "sha256": hashlib.sha256(data).hexdigest(),
                              "source_commit": CONTRACT_COMMIT, "review_commit": REVIEW_COMMIT}


def jsonl_bytes(directory, name):
    return [json.loads(line) for line in scenarios.load_extraction(directory, name).splitlines()]


def run_evaluation(extracted, scenario_dir, thermal_dir, legacy_dir, out):
    protocol, identity = contract_identity()
    test = {item["id"]: item for item in protocol["endpoints"]}
    timelines, foliage_witness = native.verify_receipt(thermal_dir, scenario_dir, REVIEW_COMMIT)
    for actual, expected in ((foliage_witness["area_cm2_per_g"], test[FOLIAGE]["upper_cm2_per_g"]),
                             (foliage_witness["min_blade_share"], test[FOLIAGE]["minimum_native_blade_share"])):
        if not math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12):
            raise ValueError("Native foliage coefficient differs from the frozen contract")
    conversions = {}
    for variant in ("F", "B"):
        witness = native_witness.verify_witness(legacy_dir, variant)
        measured = (witness["fruit_dry_matter_fraction"] * 100, witness["ripe_dmc_min_pct"], witness["ripe_dmc_max_pct"])
        if any(not math.isclose(value, test[DMC]["primary_percent"], rel_tol=0, abs_tol=1e-12) for value in measured):
            raise ValueError(f"Native ripe-{variant} conversion differs from frozen contract")
        conversions[variant] = witness
    crop = [row for row in jsonl_bytes(extracted, "crop.jsonl") if row["stage"] != "I"]
    production = jsonl_bytes(extracted, "production.jsonl")
    audit = json.loads(scenarios.load_extraction(extracted, "audit.json"))
    discrepancies = {row["row"] for row in audit["dry_component_audit"]["differences_over_0_6_g"]}
    result = {"schema_version": 1, "contract": identity, "crop_source_counts": audit["counts"],
              "foliage_witness": foliage_witness, "legacy_conversion_witness": conversions,
              "thermal_timelines": timelines,
              "tests": {DMC: dmc_scores(production, test[DMC], protocol["heldout_folders"]),
                        FOLIAGE: foliage_scores(crop, discrepancies, test[FOLIAGE]),
                        FRUIT: fruit_count_scores(crop, timelines)},
              "withheld": protocol["withheld"]}
    out.mkdir(parents=True, exist_ok=False)
    source.write_json(out / "details.json", result)
    (out / "thermal_receipt.json").write_bytes((thermal_dir / "thermal_receipt.json").read_bytes())
    source.write_json(out / "result.json", common_result(result, out, legacy_dir))


def common_result(details, out, legacy_dir):
    tests = details["tests"]
    findings = []
    counts = [{"label": name, "count": count} for name, count in details["crop_source_counts"].items()]
    residuals, metrics = [], []
    units = {DMC: "percentage points", FOLIAGE: "cm2 per plant", FRUIT: "fruit per plant"}
    for endpoint, result in tests.items():
        held_rows = [row for row in result["rows"] if row["role"] == HELD]
        counts.extend(({"label": f"{endpoint} held-out observations", "count": len(held_rows)},
                       {"label": f"{endpoint} held-out observation groups", "count": len(by_group(held_rows))},
                       {"label": f"{endpoint} excluded rows across roles", "count": len(result["excluded"])}))
        for row in held_rows:
            residuals.append({"target": endpoint, "sample_id": row["sample_id"], "group": row["group"],
                              "role": row["role"], "unit": units[endpoint], "observed": row["observed"],
                              "predicted": row["predicted"], "residual": row["predicted"] - row["observed"]})
        if endpoint == DMC:
            primary = result["primary"]
            for group in primary["groups"]:
                if group["role"] == HELD:
                    for metric in ("bias", "mae", "rmse"):
                        metrics.append({"name": f"DMC {metric}", "unit": units[DMC], "value": group[metric],
                                        "n": group["n"], "group": group["group"]})
            findings.append(f"Ripe F/B dry-matter conversion: {result['verdict'].replace('_', ' ')}. "
                            f"{len(primary['failing_heldout_groups'])} held-out cultivar × treatment cohorts exceed 1 percentage point MAE.")
            for metric, value in primary["role_summaries"][HELD]["equal_cohort_mean"].items():
                metrics.append({"name": f"DMC equal-cohort {metric}", "unit": units[DMC], "value": value,
                                "n": primary["role_summaries"][HELD]["n"], "group": "six held-out cultivar × treatment series"})
        else:
            name = "Foliage area" if endpoint == FOLIAGE else "Standing fruit"
            findings.append(f"{name} conditional capacity: {result['verdict'].replace('_', ' ')}. "
                            f"{len(result['incompatible_groups'])} held-out groups exceed the conservative criterion.")
            counts.append({"label": f"{endpoint} held-out cohorts with fewer than three eligible conservative comparisons",
                           "count": sum(group["role"] == HELD for group in result["inconclusive_groups"])})
            for group in result["groups"]:
                if group["role"] == HELD:
                    field = group["whole_shortfall"] if endpoint == FOLIAGE else group["primary"]
                    metrics.append({"name": f"{name} median observed minus capacity", "unit": units[endpoint],
                                    "value": field["median"], "n": field["n"], "group": group["group"]})
    findings.extend(["Source low-DLI results are descriptive. Stage I rows are reserved for the source clock and initialization audit.",
                     "The seven accepted native thermal runs used measured complete-day temperature means. Trial 2a matched its lit control at every snapshot.",
                     "Biomass and yield trajectories require matched cultivar initialization, density and optical history, and tissue or harvest mass boundaries."])
    artifact_dir = source.EXAMPLES.relative_to(source.ROOT).as_posix()
    artifacts = [{"path": f"{artifact_dir}/{name}", **custody.file_identity(source.EXAMPLES / name)}
                 for name in ARCHIVE_ARTIFACTS]
    artifacts.extend({"path": f"{artifact_dir}/{name}", **custody.file_identity(out / name)}
                     for name in ("details.json", "thermal_receipt.json"))
    artifacts.append({"path": "research/wave4/public_validation/evidence/legacy-native-witness.json",
                      **custody.file_identity(legacy_dir / "native_witness.json")})
    return {"schema_version": 1, "endpoint": "dwarf", "contract": details["contract"],
            "verdict": "fail" if any(test["verdict"] == "incompatible" for test in tests.values()) else "inconclusive",
            "scope": "Three conditional cultivar transfer tests on 4TU chamber measurements using unchanged native operators and measured temperature.",
            "counts": counts, "metrics": metrics, "residuals": residuals, "findings": findings, "artifacts": artifacts,
            "reproduction": [f"{artifact_dir}/README.md"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--scenarios", type=Path, required=True)
    parser.add_argument("--thermal", type=Path, required=True)
    parser.add_argument("--legacy", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for result artifacts")
    args = parser.parse_args()
    run_evaluation(args.extracted, args.scenarios, args.thermal, args.legacy, args.out)


if __name__ == "__main__":
    main()
