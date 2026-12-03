"""Verify the native fruit operators, then score their frozen conditional transfer."""

import argparse
from collections import defaultdict
import math
from pathlib import Path
from statistics import mean

from ..custody import file_identity, read_json, write_json
from ..native_witness import verify_witness
from .extract import extract, ROOT


CONTRACT_REL = "research/wave4/public_validation/contracts/fruit.json"
CONTRACT_SHA256 = "a44343a68f11817db015dc024318a54dcdc65a08ba460bf8f020d2a781015066"
CONTRACT_COMMIT = "593be81ec118ffc5fea70c8109933df3d4782d71"
REVIEW_COMMIT = "a4d6f2574790c7fa4cadf73da748cec0f9c72c96"
TEMPLATE_PARAMS = {"fruit_mass_g": 75, "fruit_radius_m": 0.026, "fruit_dry_matter_fraction": 0.056}
DIAMETER_ID = "diameter_mm_given_fw"
DRY_ID = "total_dry_weight_g_given_fw"


def diameter_mm(fresh_g):
    return 2000 * TEMPLATE_PARAMS["fruit_radius_m"] * math.cbrt(
        min(fresh_g / TEMPLATE_PARAMS["fruit_mass_g"], 1))


def verify_native(witness_root):
    witness_path = witness_root / "native_witness.json"
    receipt = read_json(witness_path)
    result = {}
    for variant in "FBS":
        summary = verify_witness(witness_root, variant)
        if any(summary[key] != value for key, value in TEMPLATE_PARAMS.items()):
            raise ValueError(f"{variant}: native coefficients differ from frozen operator")
        # F/B witness both capped ripe fruit and smaller fruit. S need not reach its cap.
        if variant == "S":
            distinct = summary["min_positive_fruit_mass_g"] < summary["max_positive_fruit_mass_g"]
            parity_error = 2000 * summary["max_abs_radius_error_m"]
            tolerance, unit = 1e-4, "mm"
        else:
            distinct = (summary["first_ripe_fruit"]["mass_g"] == TEMPLATE_PARAMS["fruit_mass_g"]
                        and summary["positive_uncapped_rows"] > 0)
            parity_error = summary["max_abs_dry_mass_error_g"]
            tolerance, unit = 1e-5, "g"
        if not distinct or not 0 <= parity_error <= tolerance:
            raise ValueError(f"{variant}: native verification lacks multiple positive masses or parity")
        result[variant] = {
            "summary": summary,
            "parity_error": parity_error,
            "parity_tolerance": tolerance,
            "unit": unit,
            "bundle": receipt["runs"][variant]["bundle"],
        }
    return {"receipt": file_identity(witness_path), "build": receipt["build"], "variants": result}


def by(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return dict(sorted(groups.items()))


def error_summary(rows):
    residuals = [row["residual"] for row in rows]
    return {
        "n": len(rows),
        "bias": mean(residuals),
        "mae": mean(map(abs, residuals)),
        "rmse": math.sqrt(mean(error ** 2 for error in residuals)),
    }


def profile(rows):
    if not rows:
        return {"n": 0, "dates": 0}
    dates = {key: error_summary(group) for key, group in by(rows, "group").items()}
    estimates = list(dates.values())
    leave_out = {}
    if len(estimates) > 1:
        for metric in ("bias", "mae"):
            values = [
                mean(estimate[metric] for index, estimate in enumerate(estimates) if index != omitted)
                for omitted in range(len(estimates))
            ]
            leave_out[metric] = [min(values), max(values)]
    return {
        "n": len(rows),
        "dates": len(dates),
        "date_balanced_bias": mean(estimate["bias"] for estimate in estimates),
        "date_balanced_mae": mean(estimate["mae"] for estimate in estimates),
        "row_pooled_rmse": error_summary(rows)["rmse"],
        "by_date": dates,
        "by_zone": {str(key): error_summary(group) for key, group in by(rows, "zone").items()},
        "leave_one_date_out": leave_out,
    }


def residuals(observations, target, unit, field, predictor):
    rows = []
    for observation in observations:
        fresh_g = float(observation["fresh_weight_g"])
        observed = float(observation[field])
        predicted = predictor(fresh_g)
        rows.append({
            "sample_id": observation["sample_id"],
            "group": observation["group"],
            "unit": unit,
            "observed": observed,
            "predicted": predicted,
            "residual": predicted - observed,
            "target": target,
            "role": observation["role"],
            "zone": observation["zone"],
            "daa": observation["daa"],
            "truss_position": observation["truss_position"],
            "fresh_weight_g": fresh_g,
            "in_native_mass_support": fresh_g <= TEMPLATE_PARAMS["fruit_mass_g"],
            "source_row": observation["source_row"],
        })
    return rows


def limits(summary, contract_operator, coverage):
    checks = [
        {"metric": "date_balanced_mae", "value": summary["date_balanced_mae"],
         "limit": contract_operator["mae_limit"], "relation": "<="},
        {"metric": "absolute_date_balanced_bias", "value": abs(summary["date_balanced_bias"]),
         "limit": contract_operator["absolute_bias_limit"], "relation": "<="},
    ]
    if contract_operator["id"] == DIAMETER_ID:
        checks.append({
            "metric": "attainable_mass_fraction", "value": coverage,
            "limit": contract_operator["minimum_attainable_mass_fraction"], "relation": ">=",
        })
    for check in checks:
        value, limit = check["value"], check["limit"]
        check["passed"] = value <= limit if check["relation"] == "<=" else value >= limit
    return checks


def evaluate(extracted, contract, native):
    observations = extracted["observations"]
    diameter, dry = contract["operators"]
    if [diameter["id"], dry["id"]] != [DIAMETER_ID, DRY_ID]:
        raise ValueError("fruit operator contract does not match the implementation")
    all_rows = {
        DIAMETER_ID: residuals(observations, DIAMETER_ID, "mm", "diameter_mm", diameter_mm),
        DRY_ID: residuals(observations, DRY_ID, "g", "dry_weight_g",
                          lambda fresh: fresh * TEMPLATE_PARAMS["fruit_dry_matter_fraction"]),
    }
    results = {}
    for operator in (diameter, dry):
        target = operator["id"]
        cohorts = {}
        partitions = by(all_rows[target], "role")
        if set(partitions) != {"reference", "holdout"}:
            raise ValueError(f"{target}: missing reference or holdout cohort")
        for role, rows in partitions.items():
            spec = contract["source"][role]
            full = profile(rows)
            if full["n"] != spec["eligible"] or full["dates"] != spec["dates"]:
                raise ValueError(f"{target}: incomplete {role} cohort")
            supported = [row for row in rows if row["in_native_mass_support"]]
            outside = [row for row in rows if not row["in_native_mass_support"]]
            coverage = len(supported) / len(rows)
            cohorts[role] = {
                "full": full,
                "in_support": profile(supported),
                "support_fraction": coverage,
                "above_cap_rows": len(outside),
                "above_cap_sample_ids": [row["sample_id"] for row in outside],
                "maximum_positive_excess_g": max(
                    (row["fresh_weight_g"] - TEMPLATE_PARAMS["fruit_mass_g"] for row in outside),
                    default=0.0,
                ),
            }
        holdout = cohorts["holdout"]
        checks = limits(holdout["full"], operator, holdout["support_fraction"])
        results[target] = {
            "unit": operator["units"], "variant": operator["variant"],
            "cohorts": cohorts, "checks": checks,
            "verdict": "pass" if all(check["passed"] for check in checks) else "fail",
        }

    dry_sensitivity = {}
    for fraction in dry["sensitivity_dry_fractions"]:
        rows = residuals(observations, DRY_ID, "g", "dry_weight_g",
                         lambda fresh: fresh * fraction)
        dry_sensitivity[str(fraction)] = {
            role: profile(group) for role, group in by(rows, "role").items()
        }
    return {
        "schema_version": 1,
        "native_witness": native,
        "targets": results,
        "dry_fraction_sensitivity": dry_sensitivity,
    }, [row for rows in all_rows.values() for row in rows]


def report_stats(details, extracted):
    counts = [
        {"label": "Worksheet rows", "count": extracted["count_complete"] + extracted["count_excluded"]},
        {"label": "Complete destructive fruit pairs", "count": extracted["count_complete"]},
        {"label": "Excluded worksheet rows", "count": extracted["count_excluded"]},
    ]
    first = details["targets"][DIAMETER_ID]["cohorts"]
    for role, cohort in first.items():
        counts.extend([
            {"label": f"{role.capitalize()} complete observations", "count": cohort["full"]["n"]},
            {"label": f"{role.capitalize()} sampled dates with pairs", "count": cohort["full"]["dates"]},
            {"label": f"{role.capitalize()} fruit above 75 g", "count": cohort["above_cap_rows"]},
        ])
    metrics = []
    for target, result in details["targets"].items():
        for role, cohort in result["cohorts"].items():
            for label, scope in (("all", cohort["full"]), ("within 75 g", cohort["in_support"])):
                if not scope["n"]:
                    continue
                for metric in ("date_balanced_bias", "date_balanced_mae", "row_pooled_rmse"):
                    metrics.append({
                        "name": f"{target} {metric}",
                        "group": f"{role}, {label}",
                        "unit": result["unit"],
                        "value": scope[metric],
                        "n": scope["n"],
                    })
    for role, cohort in first.items():
        metrics.append({
            "name": "Fraction of fruit within native mass support", "unit": "fraction",
            "value": cohort["support_fraction"], "n": cohort["full"]["n"], "group": role,
        })
        metrics.append({
            "name": "Largest positive fresh-weight excess over 75 g", "unit": "g",
            "value": cohort["maximum_positive_excess_g"], "n": cohort["full"]["n"], "group": role,
        })
    return counts, metrics


def publish(archive, witness_root, evidence_root, output):
    if not output.is_relative_to(evidence_root):
        raise ValueError("fruit output directory must be under the reported evidence root")
    if output.is_relative_to(witness_root) or output == archive.parent:
        raise ValueError("put fruit outputs outside the frozen input directories")
    contract_path = ROOT / CONTRACT_REL
    if file_identity(contract_path)["sha256"] != CONTRACT_SHA256:
        raise ValueError("fruit admission contract identity changed")
    contract = read_json(contract_path)
    extracted = extract(archive)
    native = verify_native(witness_root)
    details, rows = evaluate(extracted, contract, native)
    counts, metrics = report_stats(details, extracted)
    # Keep the flat report envelope compact. Worksheet joins recover zone, age, FW and flags.
    report_fields = ("sample_id", "group", "unit", "observed", "predicted", "residual", "target", "role")
    details["row_context"] = {
        row["sample_id"]: {key: row[key] for key in (
            "source_row", "daa", "zone", "truss_position", "fresh_weight_g", "in_native_mass_support",
        )}
        for row in rows
    }
    extraction_path = output / "observations.json"
    details_path = output / "details.json"
    write_json(extraction_path, extracted)
    write_json(details_path, details)
    s_witness = native["variants"]["S"]["summary"]
    mass_span = (f"{s_witness['min_positive_fruit_mass_g']:.6g} to "
                 f"{s_witness['max_positive_fruit_mass_g']:.6g} g")
    findings = [
        "There is one reference wave and one held-out wave, each with seven paired dates. "
        "Date and zone summaries and leave-one-date-out ranges describe this greenhouse collection.",
        "S diameter compares a spherical component with measured maximum diameter. "
        "Above-cap fruit contribute to the full capped diagnostic and failure of coverage when applicable.",
        "F and B share one empirical dry fraction. Sensitivity runs at 0.047 and 0.065 use unchanged "
        "observations, and dry conversion above 75 g is flagged as scalar extrapolation.",
        "Native parity used conventional synthetic F, B and S runs. "
        f"The S witness covered positive fruit masses from {mass_span}. "
        "Measured fresh weight conditions each reported operator value.",
        "The public cohorts lack a confirmed cultivar, measurement variances and longitudinal fruit identity.",
    ]
    for target, result in details["targets"].items():
        checks = ", ".join(
            f"{item['metric']} {item['value']:.6g} ({item['relation']} {item['limit']}: "
            f"{'pass' if item['passed'] else 'fail'})" for item in result["checks"]
        )
        findings.append(f"{target} held-out verdict {result['verdict']}. {checks}.")
    envelope = {
        "schema_version": 1,
        "endpoint": "fruit",
        "contract": {
            "path": CONTRACT_REL, "sha256": CONTRACT_SHA256,
            "source_commit": CONTRACT_COMMIT, "review_commit": REVIEW_COMMIT,
        },
        "verdict": "pass" if all(item["verdict"] == "pass" for item in details["targets"].values()) else "fail",
        "scope": contract["scope"],
        "counts": counts,
        "metrics": metrics,
        "residuals": [{key: row[key] for key in report_fields} for row in rows],
        "findings": findings,
        "artifacts": [
            {"path": path.relative_to(evidence_root).as_posix(), **file_identity(path)}
            for path in (extraction_path, details_path)
        ],
        "reproduction": [
            "python -m research.wave4.public_validation.native_witness --build-root <verified-native-bin> "
            "--out <new-native-output>",
            "python -m research.wave4.public_validation.fruit.score --archive <pinned-Mendeley-zip> "
            "--witness-root <native-output> --evidence-root <evidence-root> --out <fruit-output>",
        ],
    }
    write_json(output / "result.json", envelope)
    return envelope


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("archive", "witness-root", "evidence-root", "out"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = publish(args.archive.resolve(), args.witness_root.resolve(),
                         args.evidence_root.resolve(), args.out.resolve())
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"fruit evaluation failed: {error}\n")
    print(f"fruit conditional transfer: {result['verdict']}")


if __name__ == "__main__":
    main()
