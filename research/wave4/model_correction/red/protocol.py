"""Prespecified grouped fits and retrospective scoring for F12414 Red."""

from collections import defaultdict
from fractions import Fraction
from math import sqrt
from statistics import mean

from .source import CULTIVAR, STUDY


MEDIAN = "cohort_weighted_median"
MEAN = "cohort_weighted_mean"
ESTIMATORS = (MEDIAN, MEAN)
FITTED = "fitted_adequacy"
NESTED = "nested_calibration"
PUBLISHED = "published_role_challenge"
EXCLUDED = "family_excluded_challenge"


def validate_domain(source, cultivar, ripe, folder, protocol):
    allowed = protocol["calibration_folders"] + protocol["challenge_folders"]
    if (source != STUDY or cultivar != CULTIVAR or ripe is not True or folder not in allowed):
        raise ValueError("outside the archived F12414 Red fully ripe harvest assay scope")


def parameter(training, estimator):
    """Equal-folder constants. Rational weights resolve weighted-median ties exactly."""
    if len(training) < 2:
        raise ValueError("fit requires at least two low-DLI training folders")
    for weeks in training.values():
        if not weeks or any(not 0 < week["observed"] <= 100 for week in weeks):
            raise ValueError("fit requires nonempty folders and 0 < weekly DMC <= 100 percent")

    if estimator == MEAN:
        return mean(mean(week["observed"] for week in weeks) for weeks in training.values())
    if estimator != MEDIAN:
        raise ValueError(f"unknown DMC estimator: {estimator}")
    weights = defaultdict(Fraction)
    for weeks in training.values():
        for week in weeks:
            weights[week["observed"]] += Fraction(1, len(weeks))
    half = Fraction(len(training), 2)
    values = sorted(weights)
    cumulative = Fraction(0)
    for index, value in enumerate(values):
        cumulative += weights[value]
        if cumulative == half:
            return (value + values[index + 1]) / 2
        if cumulative > half:
            return value
    raise ValueError("weighted median could not be calculated")


def losses(weeks, value):
    if not weeks:
        raise ValueError("cannot score an empty weekly folder")
    errors = [value - week["observed"] for week in weeks]
    return {
        "n": len(errors),
        "bias_pp": mean(errors),
        "mae_pp": mean(map(abs, errors)),
        "rmse_pp": sqrt(mean(error * error for error in errors)),
    }


def fit(training, tolerance):
    """Select in inner low-DLI folds, then refit both estimators on training only."""
    if len(training) not in (3, 4):
        raise ValueError("selection requires three or four complete calibration families")
    inner_folds = []
    for held_out, testing in training.items():
        subset = {folder: weeks for folder, weeks in training.items() if folder != held_out}
        values = {method: parameter(subset, method) for method in ESTIMATORS}
        inner_folds.append({
            "calibration_folder_held_out": held_out,
            "training_folders": {folder: len(weeks) for folder, weeks in subset.items()},
            "testing_weeks": len(testing),
            "fits": {method: {"parameter_pct": value, "parameter_exact_pct": str(value),
                              "metrics": losses(testing, value)}
                     for method, value in values.items()},
        })
    means = {method: mean(inner["fits"][method]["metrics"]["mae_pp"] for inner in inner_folds)
             for method in ESTIMATORS}
    selected = MEDIAN if means[MEDIAN] <= means[MEAN] + tolerance else MEAN
    values = {method: parameter(training, method) for method in ESTIMATORS}
    return {
        "training_folders": {folder: len(weeks) for folder, weeks in training.items()},
        "selected_estimator": selected,
        "selection_rule": "lower inner mean folder MAE with median preferred within 1e-12 pp",
        "inner_mean_folder_mae_pp": means,
        "inner_folds": inner_folds,
        "fits": {method: {"parameter_pct": value, "parameter_exact_pct": str(value),
                         "disposition": "selected" if method == selected else "not_selected"}
                 for method, value in values.items()},
    }


def assess(weekly, contract):
    """Fit using only calibration groups before computing any high-DLI score."""
    protocol = contract["dwarf_dmc_protocol"]
    common = contract["common_reporting"]
    calibration = protocol["calibration_folders"]
    challenge = protocol["challenge_folders"]
    tolerance = Fraction(str(common["tie_tolerance_original_units"]))
    priors = {f"fixed_{float(Fraction(str(value)) * 100):g}_pct": Fraction(str(value)) * 100
              for value in common["fixed_ratio_baselines_fraction"]}
    family_by_folder = {folder: family["id"] for family in protocol["families"]
                        for folder in (family["calibration"], family["challenge"]) if folder is not None}
    gate = protocol["gate"]
    threshold = Fraction(str(gate["max_mae_pp_per_high_dli_folder"]))
    if tuple(weekly) != tuple(gate["required_week_starts"]):
        raise ValueError("all prescribed weekly origins are required")
    if len(challenge) != gate["required_high_dli_folders"]:
        raise ValueError("all prescribed high-DLI challenge groups are required")

    calendars, all_fits, residuals, checks = {}, {}, [], []
    for calendar, groups in weekly.items():
        if set(groups) != set(calibration + challenge):
            raise ValueError(f"incorrect group membership in {calendar}")
        low = {folder: groups[folder] for folder in calibration}
        all_fit = fit(low, tolerance)
        deletions = {omitted: fit({folder: weeks for folder, weeks in low.items() if folder != omitted},
                                  tolerance) for omitted in low}
        all_fits[calendar] = {"all_calibration": all_fit, "family_deletions": deletions}
        notes = [
            (FITTED, [(folder, "all_calibration", all_fit) for folder in calibration]),
            (NESTED, [(folder, f"exclude_family_{family_by_folder[folder]}", deletions[folder])
                      for folder in calibration]),
            (PUBLISHED, [(folder, "all_calibration", all_fit) for folder in challenge]),
            (EXCLUDED, [(folder, f"exclude_family_{family_by_folder[folder]}",
                         deletions[family_by_folder[folder]]) for folder in challenge]),
        ]
        calendar_scores = {}
        for stage, evaluations in notes:
            folder_scores = []
            for folder, fold, selection in evaluations:
                validate_domain(STUDY, CULTIVAR, True, folder, protocol)
                selected = selection["selected_estimator"]
                comparisons = {method: selection["fits"][method]["parameter_pct"] for method in ESTIMATORS}
                comparisons.update(priors)
                weeks = groups[folder]
                metrics = {method: losses(weeks, value) for method, value in comparisons.items()}
                record = {
                    "folder": folder, "family": family_by_folder[folder], "fold": fold,
                    "cohort": f"Dataset{folder}_Red", "selected_estimator": selected,
                    "training_folders": selection["training_folders"], "predictions_pct": comparisons,
                    "metrics": metrics,
                    "coverage": {"supported_weeks": len(weeks), "total_weeks": len(weeks),
                                 "harvest_rows": sum(len(week["source_rows"]) for week in weeks),
                                 "duplicate_fraction_rows": sum(week["duplicate_fraction_rows"] for week in weeks),
                                 "multivalue_weeks": sum(len(week["distinct_dmc_pct"]) > 1 for week in weeks)},
                }
                folder_scores.append(record)
                for method, predicted in comparisons.items():
                    residuals.extend(weekly_residual(calendar, stage, method, fold, record["cohort"], week, predicted)
                                     for week in weeks)
                if stage in gate["apply_to"]:
                    mae = metrics[selected]["mae_pp"]
                    checks.append({
                        "calendar": calendar, "stage": stage, "folder": folder, "cohort": record["cohort"],
                        "selected_estimator": selected, "mae_pp": mae, "limit_pp": threshold,
                        "n": metrics[selected]["n"], "met": mae <= threshold,
                    })
            calendar_scores[stage] = {
                "folders": folder_scores,
                "summaries": {
                    method: summarize([row["metrics"][row["selected_estimator"] if method == "selected" else method]
                                       for row in folder_scores])
                    for method in ("selected", *ESTIMATORS, *priors)
                },
            }
        values = {folder: fit_by_fold["fits"][fit_by_fold["selected_estimator"]]["parameter_pct"]
                  for folder, fit_by_fold in deletions.items()}
        calendar_scores["family_deletion"] = {
            "selected_estimator_by_excluded_family": {folder: fit_by_fold["selected_estimator"]
                                                     for folder, fit_by_fold in deletions.items()},
            "selected_parameter_and_prediction_pp_by_excluded_family": values,
            "selected_parameter_and_prediction_pp_range": [min(values.values()), max(values.values())],
        }
        calendars[calendar] = calendar_scores

    expected_checks = {(calendar, stage, folder) for calendar in gate["required_week_starts"]
                       for stage in gate["apply_to"] for folder in challenge}
    actual_checks = {(row["calendar"], row["stage"], row["folder"]) for row in checks}
    if not actual_checks == expected_checks or len(checks) != len(expected_checks):
        raise ValueError("incomplete or duplicated high-DLI gate checks")
    passed = all(row["met"] for row in checks)
    delivery = all_fits["Monday"]["all_calibration"]
    value = delivery["fits"][delivery["selected_estimator"]]["parameter_pct"]
    decision = {
        "met": passed, "required_checks": len(expected_checks), "checks": checks,
        "disposition": "qualifies_for_separate_native_review" if passed else "retrospective_only",
        "monday_all_calibration_fit": {
            "estimator": delivery["selected_estimator"], "parameter_pct": value, "dmc_fraction": value / 100,
            "parameter_exact_pct": str(value), "locked_for_native_review": passed,
        },
        "failed_checks": [row for row in checks if not row["met"]],
    }
    return calendars, all_fits, decision, residuals


def summarize(rows):
    properties = ("bias_pp", "mae_pp", "rmse_pp")
    return {
        "folders": len(rows),
        "weeks": sum(row["n"] for row in rows),
        "equal_folder_mean": {name: mean(row[name] for row in rows) for name in properties},
        "between_folder_range": {name: [min(row[name] for row in rows), max(row[name] for row in rows)]
                                 for name in properties},
    }


def weekly_residual(calendar, stage, method, fold, cohort, week, predicted):
    return {
        "sample": week["sample"], "group": cohort, "unit": "percentage points",
        "observed": week["observed"], "predicted": predicted, "source_ref": "|".join(week["source_rows"]),
        "calendar": calendar, "stage": stage, "estimator": method, "fold": fold,
        "residual": predicted - week["observed"], "in_support": True,
    }
