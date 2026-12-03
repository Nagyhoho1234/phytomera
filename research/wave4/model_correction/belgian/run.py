"""Replay the bounded Hoogstraten whole-fruit total-DW correction."""

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from operator import eq, ge, gt, le
from pathlib import Path
from statistics import mean
import subprocess
from zipfile import BadZipFile

from ...public_validation.custody import (
    REVISION, decode_json, verify_file, write_json,
)
from ...public_validation.fruit.extract import INPUTS_PATH, MANIFEST_PATH, ROOT, extract


ENDPOINT = "hoogstraten_total_dw_given_measured_fw"
SOURCE = "hoogstraten-2020"
ASSAY = "measured_same_whole_fruit_fw_to_reported_total_dw"
CANDIDATE = "fw_proportional"
BASELINE = "fixed_0.056"
FIXED = {BASELINE: 0.056, "fixed_0.047": 0.047, "fixed_0.065": 0.065}
MINIMUM_IMPROVEMENT_G = 1e-12
CONTRACTS = "research/wave4/model_correction/contracts"
CONTRACT_PINS = {
    f"{CONTRACTS}/endpoints-v1.json": (
        "8278e9da4caadf89fe118a058cbb890250c021ef",
        "487bb747a3e784ca3e5d8d52d0cee218df951b0b6d7b17842d29b1b1f6ef2711",
    ),
    f"{CONTRACTS}/exposure-v1.json": (
        "6ebe4f21470c215f928dbd5b2b2b70553876df88",
        "87ad0e8e6dff0389d55b470ac754783fbea21be22b3fca9c03502b6bb13b7068",
    ),
}
DESIGN_REVIEWS = {
    "high": "8a1b09142e440faba029737ace24309932587722",
    "medium": "7b2cfb3bc2074aca351a7d991fa9aa5d97741b92",
}
HISTORICAL_PATH = "examples/research/public_validation/fruit/results/details.json"
HISTORICAL_SHA = "694b527359454df4977aca986630f60b995129a0d747e819552c49f6c227041b"
PARSER_MANIFEST_SHA = "d8c4625a88e942c250c503b18743e3dbc6ea6279e57621e7acce85e0b56a8e87"
EXPOSURE_NOTE = (
    "Previously exposed retrospective wave transfer at one site and season, "
    "with possible plant reuse and unknown cultivar."
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_pinned(path, digest):
    data = path.read_bytes()
    if sha256(data) != digest:
        raise ValueError(f"byte identity mismatch: {path}")
    return decode_json(data)


def verify_code_revision(revision):
    if not REVISION.fullmatch(revision):
        raise ValueError("specify the full frozen code commit")
    commit = subprocess.run(
        ["git", "cat-file", "-t", revision], cwd=ROOT, capture_output=True, check=True,
    )
    if commit.stdout.strip() != b"commit":
        raise ValueError("the code revision must name a Git commit")
    paths = [
        Path(__file__).resolve().relative_to(ROOT).as_posix(),
        "research/wave4/public_validation/fruit/extract.py",
        "research/wave4/public_validation/custody.py",
        "research/wave4/public_validation/xlsx.py",
    ]
    identities = {}
    for path in paths:
        blob = subprocess.run(
            ["git", "show", f"{revision}:{path}"], cwd=ROOT, capture_output=True, check=True,
        ).stdout
        if blob != (ROOT / path).read_bytes():
            raise ValueError(f"working code differs from frozen commit: {path}")
        identities[path] = sha256(blob)
    return identities


def load_evidence(archive, revision):
    code = verify_code_revision(revision)
    contract_path, exposure_path = CONTRACT_PINS
    contract = read_pinned(ROOT / contract_path, CONTRACT_PINS[contract_path][1])
    exposure = read_pinned(ROOT / exposure_path, CONTRACT_PINS[exposure_path][1])
    historical = exposure["frozen_study"]["verified_git_blobs"]
    inputs_relative = INPUTS_PATH.relative_to(ROOT).as_posix()
    verify_file(INPUTS_PATH, **historical[inputs_relative])
    read_pinned(MANIFEST_PATH, PARSER_MANIFEST_SHA)
    extracted = extract(archive)

    source_pins = contract["sources"]["belgian"]
    source_register = exposure["custody"]["sources"]["mendeley"]
    source = {
        "archive": extracted["archive"],
        "data_member": extracted["data_member"],
        "dictionary_member": extracted["dictionary_member"],
        "sheet": extracted["sheet"],
        "dataset_doi": extracted["dataset_doi"],
        "licence": extracted["licence"],
        "creators": source_register["creators"],
        "retained_archive_path": source_register["archive"],
    }
    if (source["archive"]["sha256"] != source_pins["sha256"]
            or source["data_member"]["sha256"] != source_pins["member_sha256"]
            or source["dictionary_member"]["sha256"] != source_pins["dictionary_sha256"]):
        raise ValueError("extraction differs from the accepted source identity")
    if {key: source["archive"][key] for key in ("sha256", "size_bytes")} != (
            exposure["custody"]["verified_files"][source_register["archive"]]):
        raise ValueError("archive differs from the exposure register")
    for item in (source["data_member"], source["dictionary_member"]):
        if {key: item[key] for key in ("sha256", "size_bytes")} != (
                source_register["verified_members"][item["path"]]):
            raise ValueError("workbook member differs from the exposure register")
    provenance = {
        "code_revision": revision,
        "code_sha256": code,
        "contracts": {path: {"revision": commit, "sha256": digest}
                      for path, (commit, digest) in CONTRACT_PINS.items()},
        "design_reviews": DESIGN_REVIEWS,
        "extraction_manifests": {
            inputs_relative: historical[inputs_relative]["sha256"],
            MANIFEST_PATH.relative_to(ROOT).as_posix(): PARSER_MANIFEST_SHA,
        },
        "source": source,
    }
    endpoint, = (item for item in contract["endpoints"] if item["id"] == ENDPOINT)
    return extracted, provenance, endpoint


@dataclass(frozen=True)
class Fit:
    coefficient: float
    minimum_fw_g: float
    maximum_fw_g: float

    def predict(self, fresh_weight_g, *, source, assay, unit):
        if (type(fresh_weight_g) not in (int, float)
                or not math.isfinite(fresh_weight_g) or fresh_weight_g <= 0):
            raise ValueError("fresh weight must be a positive finite number in grams")
        if (source, assay, unit) != (SOURCE, ASSAY, "g"):
            return None
        if not self.minimum_fw_g <= fresh_weight_g <= self.maximum_fw_g:
            return None
        return self.coefficient * fresh_weight_g


def grouped(rows, key):
    groups = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    return dict(sorted(groups.items()))


def fit(rows):
    dates = grouped(rows, "date")
    if len(dates) < 3:
        raise ValueError("fit requires at least three dates")
    numerator_terms = []
    denominator_terms = []
    fresh_weights = []
    for group in dates.values():
        for row in group:
            fresh, dry = float(row["fresh_weight_g"]), float(row["dry_weight_g"])
            if not (math.isfinite(fresh) and math.isfinite(dry) and 0 < dry <= fresh):
                raise ValueError("fit requires positive finite paired weights with DW <= FW")
            fresh_weights.append(fresh)
            numerator_terms.append(fresh * dry / len(group))
            denominator_terms.append(fresh * fresh / len(group))
    denominator = math.fsum(denominator_terms)
    if not math.isfinite(denominator) or denominator <= 0:
        raise ValueError("fit requires a positive finite denominator")
    numerator = math.fsum(numerator_terms)
    coefficient = numerator / denominator
    if not 0 < coefficient < 1:
        raise ValueError("fitted dry fraction must be strictly between zero and one")
    return {
        "coefficient": coefficient,
        "training_fw_interval_g": [min(fresh_weights), max(fresh_weights)],
        "training_dates_count": len(dates),
        "training_rows_count": len(rows),
        "training_source_rows_by_date": {
            day: [row["source_row"] for row in group] for day, group in dates.items()
        },
        "weighted_fw_dw_g2": numerator,
        "weighted_fw_squared_g2": denominator,
    }


def predictor(parameters):
    return Fit(parameters["coefficient"], *parameters["training_fw_interval_g"])


def wave(extracted, name, expected_rows):
    rows = [row for row in extracted["observations"] if row["cohort"] == name]
    if len(rows) != expected_rows or len(grouped(rows, "date")) != 7:
        raise ValueError(f"changed {name} triplet/date denominator")
    return rows


def calibrate(extracted, provenance):
    summer = wave(extracted, "summer", 82)
    folds = [
        {
            "held_out_date": day,
            "held_out_source_rows": [row["source_row"] for row in held_out],
            "fit": fit([row for row in summer if row["date"] != day]),
        }
        for day, held_out in grouped(summer, "date").items()
    ]
    return {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "candidate": CANDIDATE,
        "source_context": SOURCE,
        "assay_context": ASSAY,
        "input_unit": "g",
        "output_unit": "g",
        "cultivar": None,
        "training_cohort": "hoogstraten-2020-summer",
        "fit_objective": "minimize sum of within-date mean squared gram residuals through origin",
        "locked_fit": fit(summer),
        "summer_folds": folds,
        "provenance": provenance,
    }


def with_locator(row):
    sheet_row = row["source_row"]
    return {
        **row,
        "cohort_id": f"{SOURCE}-{row['cohort']}",
        "source_locator": f"Fruit_2020.xlsx/Data!A{sheet_row}:H{sheet_row}",
    }


def size_bin(fresh):
    """Fixed 50 g intervals for residual summaries only."""
    lower = 50 * math.floor(fresh / 50)
    return f"[{lower}, {lower + 50})"


def comparison(predicted, observed):
    return {"prediction_g": predicted, "residual_g": predicted - observed}


def score_rows(rows, fitted):
    result = []
    for row in rows:
        fresh, dry = float(row["fresh_weight_g"]), float(row["dry_weight_g"])
        candidate = fitted.predict(fresh, source=SOURCE, assay=ASSAY, unit="g")
        measurements = with_locator(row)
        predictions = {}
        exclusion = None
        if candidate is None:
            exclusion = ("below_training_fw_minimum" if fresh < fitted.minimum_fw_g
                         else "above_training_fw_maximum")
        else:
            predictions[CANDIDATE] = comparison(candidate, dry)
            predictions.update({name: comparison(c * fresh, dry) for name, c in FIXED.items()})
        result.append({
            **measurements, "in_domain": exclusion is None, "outside_reason": exclusion,
            "fw_size_bin_g": size_bin(fresh), "comparisons": predictions,
        })
    return result


def error_summary(rows, method):
    errors = [row["comparisons"][method]["residual_g"] for row in rows]
    return {
        "n": len(errors),
        "bias_g": mean(errors),
        "mae_g": mean(map(abs, errors)),
        "rmse_g": math.sqrt(mean(error * error for error in errors)),
    }


def span(values):
    return [min(values), max(values)]


def profile(rows, method):
    dates = {date: error_summary(group, method) for date, group in grouped(rows, "date").items()}
    dated = list(dates.values())
    if not dated:
        return None
    score_deletions = {}
    if len(dates) > 1:
        for day in dates:
            retained = [item for date, item in dates.items() if date != day]
            score_deletions[day] = {
                "date_balanced_bias": mean(item["bias_g"] for item in retained),
                "date_balanced_mae": mean(item["mae_g"] for item in retained),
            }
    return {
        "n": len(rows),
        "dates": len(dated),
        "date_balanced_bias": mean(item["bias_g"] for item in dated),
        "date_balanced_mae": mean(item["mae_g"] for item in dated),
        "row_pooled_rmse": error_summary(rows, method)["rmse_g"],
        "by_date": dates,
        "by_zone": {str(zone): error_summary(group, method)
                    for zone, group in grouped(rows, "zone").items()},
        "by_fw_bin_g": {label: error_summary(group, method)
                        for label, group in grouped(rows, "fw_size_bin_g").items()},
        "score_date_deletion": score_deletions,
    }


def coverage(rows):
    supported = sum(row["in_domain"] for row in rows)
    return {
        "supported": supported, "eligible": len(rows),
        "fraction": supported / len(rows), "rejected_fraction": (len(rows) - supported) / len(rows),
    }


def evaluation(rows):
    supported = [row for row in rows if row["in_domain"]]
    return {
        "coverage": coverage(rows),
        "coverage_by_date": {day: coverage(group) for day, group in grouped(rows, "date").items()},
        "metrics": {name: profile(supported, name) for name in (CANDIDATE, *FIXED)},
    }


def common_domain_sensitivity(rows, calibration):
    coefficients = [fold["fit"]["coefficient"] for fold in calibration["summer_folds"]]
    intervals = [fold["fit"]["training_fw_interval_g"] for fold in calibration["summer_folds"]]
    minimum = max(interval[0] for interval in intervals)
    maximum = min(interval[1] for interval in intervals)
    result = {
        "coefficient_range": span(coefficients),
        "all_folds_common_fw_interval_g": [minimum, maximum] if minimum <= maximum else None,
    }
    if minimum <= maximum:
        result["predictions_at_interval_edges_g"] = [
            {"fresh_weight_g": fresh, "prediction_range_g": span([c * fresh for c in coefficients])}
            for fresh in (minimum, maximum)
        ]
    predictions = []
    for row in rows:
        fresh = float(row["fresh_weight_g"])
        if minimum <= fresh <= maximum:
            predictions.append({
                "sample_id": row["sample_id"],
                "source_locator": row["source_locator"],
                "cohort_id": row["cohort_id"],
                "fresh_weight_g": row["fresh_weight_g"],
                "prediction_range_g": span([c * fresh for c in coefficients]),
            })
    return result, predictions


def historical_full_fall(rows):
    record = read_pinned(ROOT / HISTORICAL_PATH, HISTORICAL_SHA)
    target = record["targets"]["total_dry_weight_g_given_fw"]
    metrics = {BASELINE: target["cohorts"]["holdout"]["full"]}
    for name in ("fixed_0.047", "fixed_0.065"):
        metrics[name] = record["dry_fraction_sensitivity"][name.removeprefix("fixed_")]["holdout"]
    residuals = []
    for row in rows:
        fresh, dry = float(row["fresh_weight_g"]), float(row["dry_weight_g"])
        residuals.append({
            **with_locator(row),
            "within_historical_75g_attainable_mass": fresh <= 75,
            "comparisons": {name: comparison(c * fresh, dry) for name, c in FIXED.items()},
        })
    return {
        "artifact": HISTORICAL_PATH,
        "artifact_sha256": HISTORICAL_SHA,
        "rows_at_or_below_historical_75g": sum(
            row["within_historical_75g_attainable_mass"] for row in residuals
        ),
        "metrics": metrics,
        "checks": target["checks"],
        "verdict": target["verdict"],
    }, residuals


def gate(challenge, folds, thresholds):
    candidate = challenge["metrics"][CANDIDATE]
    baseline = challenge["metrics"][BASELINE]
    improvement = baseline["date_balanced_mae"] - candidate["date_balanced_mae"] if baseline else None
    checked = [
        ("fall_date_balanced_mae_g", candidate["date_balanced_mae"] if candidate else None,
         "<=", thresholds["max_mae_g"]),
        ("fall_absolute_date_balanced_bias_g", abs(candidate["date_balanced_bias"]) if candidate else None,
         "<=", thresholds["max_absolute_bias_g"]),
        ("fall_supported_dates", candidate["dates"] if candidate else 0,
         "==", thresholds["required_fall_dates_with_any_supported_row"]),
        ("fall_supported_row_fraction", challenge["coverage"]["fraction"],
         ">=", thresholds["min_supported_fall_fraction"]),
        ("matched_baseline_mae_improvement_g", improvement, ">", MINIMUM_IMPROVEMENT_G),
        ("reconstructible_summer_folds_with_supported_rows",
         sum(fold["coverage"]["supported"] > 0 for fold in folds), "==", 7),
    ]
    relations = {"<=": le, "==": eq, ">=": ge, ">": gt}
    return [
        {"metric": name, "value": value, "relation": relation, "limit": limit,
         "passed": value is not None and relations[relation](value, limit)}
        for name, value, relation, limit in checked
    ]


def assess(extracted, calibration, endpoint, lock_sha):
    summer = wave(extracted, "summer", 82)
    fall = wave(extracted, "fall", 84)
    locked = predictor(calibration["locked_fit"])
    summer_fit = score_rows(summer, locked)
    fall_scored = score_rows(fall, locked)
    summer_deleted = []
    fold_scores = []
    for fold in calibration["summer_folds"]:
        day = fold["held_out_date"]
        rows = score_rows([row for row in summer if row["date"] == day], predictor(fold["fit"]))
        summer_deleted.extend(rows)
        fold_scores.append({"held_out_date": day, **evaluation(rows)})
    deletion = evaluation(summer_deleted)
    deletion["folds"] = fold_scores
    deletion["supported_fold_metric_ranges"] = {
        metric: span(values)
        for metric in ("date_balanced_bias", "date_balanced_mae", "row_pooled_rmse")
        if (values := [
            fold["metrics"][CANDIDATE][metric] for fold in fold_scores if fold["metrics"][CANDIDATE]
        ])
    }
    sensitivity, common_predictions = common_domain_sensitivity(summer_fit + fall_scored, calibration)
    deletion.update(sensitivity)
    fall_challenge = evaluation(fall_scored)
    historical, historical_rows = historical_full_fall(fall)
    checks = gate(fall_challenge, fold_scores, endpoint["gate"])
    score = {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "candidate": CANDIDATE,
        "verdict": "pass" if all(check["passed"] for check in checks) else "fail",
        "assessment_scope": EXPOSURE_NOTE,
        "cultivar": None,
        "prospective_eligible": False,
        "unit": "g",
        "calibration_sha256": lock_sha,
        "locked_coefficient": locked.coefficient,
        "locked_fw_interval_g": [locked.minimum_fw_g, locked.maximum_fw_g],
        "provenance": calibration["provenance"],
        "summer_fitted_adequacy": evaluation(summer_fit),
        "summer_date_deletion": deletion,
        "fall_challenge": fall_challenge,
        "historical_full_fall": historical,
        "gate": checks,
    }
    residuals = {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "calibration_sha256": lock_sha,
        "residual_sign": "prediction minus observation",
        "summer_fitted_adequacy": summer_fit,
        "summer_date_deletion": summer_deleted,
        "fall_challenge": fall_scored,
        "historical_full_fall": historical_rows,
        "common_domain_prediction_sensitivity": common_predictions,
    }
    exclusions = {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "calibration_sha256": lock_sha,
        "raw_worksheet_denominator": len(extracted["observations"]) + len(extracted["exclusions"]),
        "missing_dw_only": extracted["exclusion_counts"]["missing_dry_weight_g"]
        - extracted["exclusion_counts"]["missing_fresh_weight_g"],
        "missing_all_three_observations": extracted["exclusion_counts"]["missing_fresh_weight_g"],
        "by_sampled_date": extracted["groups"],
        "worksheet_exclusions": [with_locator(row) for row in extracted["exclusions"]],
        "summer_date_deletion_outside_domain": [row for row in summer_deleted if not row["in_domain"]],
        "fall_challenge_outside_domain": [row for row in fall_scored if not row["in_domain"]],
    }
    return {"score.json": score, "residuals.json": residuals, "exclusions.json": exclusions}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("calibrate", "assess"):
        command = commands.add_parser(name)
        command.add_argument("--archive", required=True, type=Path)
        command.add_argument("--code-revision", required=True)
        command.add_argument("--out", required=True, type=Path)
        if name == "assess":
            command.add_argument("--calibration", required=True, type=Path)

    args = parser.parse_args(argv)
    try:
        if args.out.exists():
            raise ValueError("choose a new output path")
        extracted, provenance, endpoint = load_evidence(args.archive, args.code_revision)
        calibration = calibrate(extracted, provenance)
        if args.command == "calibrate":
            if args.out.suffix.lower() != ".json":
                raise ValueError("choose a .json file for the calibration lock")
            write_json(args.out, calibration)
            print("Hoogstraten calibration locked from summer dates")
            return

        lock_bytes = args.calibration.read_bytes()
        expected_lock = json.dumps(calibration, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
        if lock_bytes != (expected_lock + "\n").encode("utf-8"):
            raise ValueError("calibration lock does not match the frozen summer-only fit")
        artifacts = assess(extracted, calibration, endpoint, sha256(lock_bytes))
        args.out.mkdir(parents=True, exist_ok=False)
        for name, content in artifacts.items():
            write_json(args.out / name, content)
        print(f"Hoogstraten retrospective admission gate: {artifacts['score.json']['verdict']}")
    except (OSError, ValueError, ArithmeticError, KeyError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Hoogstraten replay failed: {error}\n")


if __name__ == "__main__":
    main()
