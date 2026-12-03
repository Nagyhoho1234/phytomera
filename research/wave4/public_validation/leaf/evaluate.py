"""Evaluate the admitted Leuven native leaf area upper-bound transfer screen."""

import argparse
from collections import defaultdict
import csv
from io import StringIO
from pathlib import Path
from statistics import mean

from research.wave4.public_validation.custody import file_identity, read_json, verify_file, write_json, write_text

from .source import CONTRACT, extract
from .witness import EXAMPLES, REPO, SCENARIO, check_native


CONTRACT_SHA256 = "73db33cf3bbf0d6a9b7da26d527bc7b2fd9a9460b56cf596619a3ecf60e91cf6"
CONTRACT_BYTES = 4385
ADMISSION_REVIEW = "af754c222ea419d012f8c812f6953218c710cffc"
CONTRACT_COMMIT = "4e0788ecb77f40f364dec3ba8afa6ecbd6bdbdb1"


def _adjustments(area, mass, sensitivity):
    half_widths = sensitivity["rounding_half_widths"]
    stress = sensitivity["adverse_stress_relative"]
    lower = max(0.0, area - half_widths["area_m2"])
    upper = mass + half_widths["dry_mass_g"]
    return {
        "raw": (area, mass),
        "rounding only": (lower, upper),
        "rounding and adverse stress": (lower * (1 - stress), upper * (1 + stress)),
    }


def _row(case_id, observed, area, mass_g, upper_area, cutoff):
    excess = area - upper_area
    return {
        "case_id": case_id,
        "sample_id": observed["sample_id"],
        "source_row": observed["source_row"],
        "group": observed["group"],
        "dap": observed["dap"],
        "raw_measured_area_m2": float(observed["area_m2"]),
        "raw_total_dw_g": float(observed["dry_weight_g"]),
        "comparison_area_m2": area,
        "adjusted_total_dw_g": mass_g,
        "native_upper_area_m2": upper_area,
        "observed_minus_upper_m2": excess,
        "positive_excess_m2": max(0.0, excess),
        "exceeds_numerical_zero": excess > cutoff,
    }


def _summary(rows):
    n_exceed = sum(row["exceeds_numerical_zero"] for row in rows)
    extras = [row["positive_excess_m2"] for row in rows]
    return {
        "n_rows": len(rows),
        "n_exceed": n_exceed,
        "fraction_exceed": n_exceed / len(rows),
        "mean_positive_excess_m2": mean(extras),
        "max_positive_excess_m2": max(extras),
    }


def _partition(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return {str(group): _summary(records) for group, records in sorted(groups.items())}


def _scope_summary(rows):
    plants = _partition(rows, "group")
    dates = _partition(rows, "dap")
    return {
        **_summary(rows),
        "n_plant_groups": len(plants),
        "n_dap": len(dates),
        "n_exceeding_plant_groups": sum(group["n_exceed"] > 0 for group in plants.values()),
        "n_exceeding_dap": sum(date["n_exceed"] > 0 for date in dates.values()),
        "equal_plant_group_mean_positive_excess_m2": mean(
            group["mean_positive_excess_m2"] for group in plants.values()
        ),
        "by_plant_dap": plants,
        "by_dap": dates,
    }


def score(rows, slope, contract):
    operator = contract["operator"]
    sensitivity = contract["sensitivity"]
    rule = contract["rule"]
    table = []
    summaries = []
    case_id = 0
    for area_factor in operator["area_factors"]:
        for tissue_fraction in operator["tissue_fractions"]:
            for branch in sensitivity["branches"]:
                case_id += 1
                case_rows = []
                for item in rows:
                    area, mass = _adjustments(float(item["area_m2"]), float(item["dry_weight_g"]), sensitivity)[branch]
                    upper_area = (slope * operator["mass_input_mg_per_g"] * mass
                                  * operator["mass_fraction"] * area_factor / tissue_fraction)
                    case_rows.append(_row(case_id, item, area, mass, upper_area, rule["numerical_zero_m2"]))
                table.extend(case_rows)
                summaries.append({
                    "case_id": case_id,
                    "area_factor": area_factor,
                    "tissue_fraction": tissue_fraction,
                    "branch": branch,
                    "all_dates": _scope_summary(case_rows),
                    "without_dap71": _scope_summary([item for item in case_rows if item["dap"] != 71]),
                })

    robust, = [case for case in summaries if case["area_factor"] == 2 and case["tissue_fraction"] == 0.75
               and case["branch"] == "rounding and adverse stress"]
    subsets = ("all_dates", "without_dap71") if rule["require_repeats_excluding_dap71"] else ("all_dates",)
    decision = all(
        robust[subset]["n_exceeding_plant_groups"] >= rule["min_distinct_groups_with_at_least_one_positive_excess"]
        and robust[subset]["n_exceeding_dap"] >= rule["min_distinct_dap_with_at_least_one_positive_excess"]
        for subset in subsets
    )
    return table, {
        "cases": summaries,
        "robust_case_id": robust["case_id"],
        "contract_rule": rule,
        "meets_replicated_excess_rule": decision,
        "verdict": "fail" if decision else "inconclusive",
        "empirical_predictive_pass": False,
    }


def _identity(path):
    return {"path": path.relative_to(REPO).as_posix(), **file_identity(path)}


def _residuals(path, table):
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    write_text(path, output.getvalue())


def _metric(name, unit, value, n, group):
    return {"name": name, "unit": unit, "value": value, "n": n, "group": group}


def _result(contract, observations, sensitivity, table, slope, products):
    robust, = [case for case in sensitivity["cases"] if case["case_id"] == sensitivity["robust_case_id"]]
    robust_rows = [row for row in table if row["case_id"] == robust["case_id"]]
    all_dates = robust["all_dates"]
    reduced = robust["without_dap71"]
    exceeding_dap = ", ".join(dap for dap, date in all_dates["by_dap"].items() if date["n_exceed"])
    metrics = [_metric("Native area coefficient", "m2/mg", slope, 10, "DAT0 / DAT1, MSVC")]
    for case in sensitivity["cases"]:
        group = f"Area x{case['area_factor']}, tissue {case['tissue_fraction']}, {case['branch']}"
        for subset, suffix in (("all_dates", ""), ("without_dap71", ", excluding DAP 71")):
            summary = case[subset]
            metrics.extend([
                _metric("Fraction of leaves exceeding bound", "fraction", summary["fraction_exceed"],
                        summary["n_rows"], group + suffix),
                _metric("Equal-plant-group mean positive excess", "m2",
                        summary["equal_plant_group_mean_positive_excess_m2"], summary["n_plant_groups"], group + suffix),
                _metric("Maximum area excess", "m2", summary["max_positive_excess_m2"], summary["n_rows"], group + suffix),
            ])
    finding = (
        "The preregistered rule identifies replicated conditional failure of fixed-area transfer."
        if sensitivity["meets_replicated_excess_rule"]
        else "The preregistered rule leaves robust fixed-area transfer inconclusive."
    )
    return {
        "schema_version": 1,
        "endpoint": "leaf",
        "contract": {"path": CONTRACT.relative_to(REPO).as_posix(), "sha256": CONTRACT_SHA256,
                     "source_commit": CONTRACT_COMMIT, "review_commit": ADMISSION_REVIEW},
        "verdict": sensitivity["verdict"],
        "scope": ("Leuven 2021 leaf area conditional upper-bound screen against the unchanged "
                  "Twiggy Red inventory relation. The bound assumes mass covers the complete leaf "
                  "or all measured blades and an applicable one- or two-surface area convention."),
        "counts": [
            {"label": "Calibration rows", "count": len(observations["calibration_rows"])},
            {"label": "Evaluation rows", "count": all_dates["n_rows"]},
            {"label": "Plant-by-DAP groups", "count": all_dates["n_plant_groups"]},
            {"label": "Dates after planting", "count": all_dates["n_dap"]},
            {"label": "Greenhouse experiments", "count": contract["design"]["independent_experiments"]},
            {"label": "Evaluation rows excluding DAP 71", "count": reduced["n_rows"]},
            {"label": "Plant-by-DAP groups excluding DAP 71", "count": reduced["n_plant_groups"]},
            {"label": "Robust exceedance rows", "count": all_dates["n_exceed"]},
            {"label": "Robust exceedance plant-by-DAP groups", "count": all_dates["n_exceeding_plant_groups"]},
            {"label": "Robust exceedance dates", "count": all_dates["n_exceeding_dap"]},
            {"label": "Robust exceedance rows excluding DAP 71", "count": reduced["n_exceed"]},
            {"label": "Robust exceedance groups excluding DAP 71", "count": reduced["n_exceeding_plant_groups"]},
            {"label": "Robust exceedance dates excluding DAP 71", "count": reduced["n_exceeding_dap"]},
        ],
        "metrics": metrics,
        "residuals": [
            {"sample_id": row["sample_id"], "group": row["group"], "unit": "m2",
             "observed": row["comparison_area_m2"], "predicted": row["native_upper_area_m2"],
             "residual": -row["observed_minus_upper_m2"], "target": "area upper bound, permissive stressed case",
             "role": "evaluation"}
            for row in robust_rows
        ],
        "findings": [
            finding,
            (f"The most permissive stressed case exceeds the bound for {all_dates['n_exceed']} of "
             f"{all_dates['n_rows']} leaves in {all_dates['n_exceeding_plant_groups']} plant groups and "
             f"{all_dates['n_exceeding_dap']} distinct DAP (recorded DAP values {exceeding_dap}). Excluding DAP 71, "
             f"{reduced['n_exceed']} of {reduced['n_rows']} leaves exceed it in "
             f"{reduced['n_exceeding_plant_groups']} plant groups and {reduced['n_exceeding_dap']} distinct DAP."),
            ("The detailed CSV reports measured comparison area minus upper bound. The common "
             "residual table uses upper bound minus comparison area."),
            ("Two pinned native toolchains match in DAT 0 and DAT 1 biological hashes and per-organ "
             "areas. Both have five distinct positive foliage masses, eight nonfoliar zero-area "
             "records, and no zero-stock foliage records."),
            ("Cultivar identity, tissue preparation and area method remain unresolved. The uncertainty "
             "branches are design sensitivity scenarios. The cohort has no instrument confidence interval "
             "or cultivar-matched predictive pass."),
            ("The companion mass workbook supplies lineage checks only. Thirty-nine exact-key matches "
             "and twelve DAP 71 suffix candidates with identical masses do not add evaluation rows."),
        ],
        "artifacts": [_identity(path) for path in products],
        "reproduction": [
            "See examples/research/public_validation/leaf/README.md for the two pinned native runs and exact evaluation commands.",
            "python -m unittest research.wave4.public_validation.test_xlsx research.wave4.public_validation.leaf.test_leaf",
        ],
    }


def evaluate(literature_root, native_output, build_roots, out):
    out = out.resolve()
    out.relative_to(REPO)
    verify_file(CONTRACT, sha256=CONTRACT_SHA256, size_bytes=CONTRACT_BYTES)
    contract = read_json(CONTRACT)
    witness = check_native(native_output, build_roots, contract["operator"])
    observations = extract(literature_root, contract)
    slope = witness["runs"]["msvc"]["organ_readback"]["recovered_sla_m2_per_mg"]
    table, sensitivity = score(observations["evaluation_rows"], slope, contract)

    sources = out / "observations.json"
    native = out / "native_readback.json"
    detail = out / "sensitivity.json"
    residuals = out / "residuals.csv"
    write_json(sources, observations)
    write_json(native, witness)
    write_json(detail, {
        "schema_version": 1,
        "native_sla_m2_per_mg": slope,
        "admitted_contract_commit": CONTRACT_COMMIT,
        "independent_review_commit": ADMISSION_REVIEW,
        **sensitivity,
    })
    _residuals(residuals, table)
    result = _result(contract, observations, sensitivity, table, slope, (SCENARIO, sources, native, detail, residuals))
    write_json(out / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--literature-root", type=Path, required=True, help="directory named literature/work")
    parser.add_argument("--native-out", type=Path, required=True, help="directory with the two verified DAT1 bundles and logs")
    parser.add_argument("--msvc-root", type=Path, required=True)
    parser.add_argument("--clang-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=EXAMPLES)
    args = parser.parse_args()
    roots = {"msvc": args.msvc_root, "clang": args.clang_root}
    result = evaluate(args.literature_root, args.native_out, roots, args.out)
    print(f"{result['endpoint']}: {result['verdict']}")


if __name__ == "__main__":
    main()
