"""Exact grouped fitting and retrospective scoring for the frozen Orange protocol."""

import math
from collections import defaultdict
from fractions import Fraction


MEDIAN = "cohort_weighted_median"
MEAN = "cohort_weighted_mean"
ESTIMATORS = (MEDIAN, MEAN)
FITTED = "fitted_adequacy"
NESTED = "nested_calibration"
PUBLISHED = "published_role_challenge"
EXCLUDED = "family_excluded_challenge"


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def weeks_percent(weeks):
    return [Fraction(week["observed_percent_exact"]) for week in weeks]


def weighted_median(values_by_folder):
    weights = defaultdict(Fraction)
    for values in values_by_folder:
        weight = Fraction(1, len(values))
        for value in values:
            weights[value] += weight
    target = sum(weights.values()) / 2
    accumulated = Fraction(0)
    ordered = sorted(weights)
    for index, value in enumerate(ordered):
        accumulated += weights[value]
        if accumulated > target:
            return value
        if accumulated == target:
            return (value + ordered[index + 1]) / 2
    raise ValueError("Weighted median requires nonempty training folders")


def fold_data(weeks, protocol):
    grouped = defaultdict(list)
    roles = {
        family[role]: (family["id"], role)
        for family in protocol["families"]
        for role in ("calibration", "challenge")
        if family[role] is not None
    }
    ids = set()
    for week in weeks:
        sample = week["sample"]
        if sample in ids:
            raise ValueError(f"Duplicate weekly observation: {sample}")
        ids.add(sample)
        trial = week["trial"]
        if (
            roles.get(trial) != (week["family"], week["role"])
            or week["group"] != f"Dataset{trial}_Orange"
            or not 0 < Fraction(week["observed_percent_exact"]) <= 100
        ):
            raise ValueError(f"Weekly observation outside the registered Orange assay: {sample}")
        grouped[trial].append(week)
    if set(grouped) != roles.keys():
        raise ValueError(f"Missing registered Orange trial(s): {sorted(roles.keys() - grouped.keys())}")
    return (
        {trial: grouped[trial] for trial in protocol["calibration_folders"]},
        {trial: grouped[trial] for trial in protocol["challenge_folders"]},
    )


def fit(calibration, training, estimator):
    if (
        len(training) < 2 or len(set(training)) != len(training)
        or any(trial not in calibration or not calibration[trial] for trial in training)
        or any(
            week["role"] != "calibration" or week["trial"] != trial
            for trial in training for week in calibration[trial]
        )
    ):
        raise ValueError("Training must contain at least two distinct complete low-DLI folders")
    values = [weeks_percent(calibration[trial]) for trial in training]
    if estimator == MEDIAN:
        parameter = weighted_median(values)
    elif estimator == MEAN:
        parameter = mean(mean(folder) for folder in values)
    else:
        raise ValueError(f"Unknown Orange estimator: {estimator}")
    if not 0 < parameter <= 100:
        raise ValueError("Fitted constant outside the physical DMC interval")
    return parameter


def parameter_record(parameter):
    return {"parameter_pct": float(parameter), "parameter_pct_exact": str(parameter)}


def fit_candidates(calibration, training):
    results = {}
    for estimator in ESTIMATORS:
        try:
            parameter = fit(calibration, training, estimator)
        except (ValueError, ArithmeticError) as error:
            results[estimator] = {"status": "failed", "error": str(error)}
        else:
            results[estimator] = {"status": "fitted", **parameter_record(parameter)}
    return results


def error_summary(prediction, observed):
    errors = [prediction - value for value in observed]
    return {
        "n": len(errors),
        "bias_pp": float(mean(errors)),
        "mae_pp": float(mean(abs(error) for error in errors)),
        "mae_pp_exact": str(mean(abs(error) for error in errors)),
        "rmse_pp": math.sqrt(float(mean(error * error for error in errors))),
    }


def select(calibration, training, tolerance):
    inner_folds = []
    errors = {estimator: [] for estimator in ESTIMATORS}
    for held in training:
        inner_training = [trial for trial in training if trial != held]
        candidates = fit_candidates(calibration, inner_training)
        observed = weeks_percent(calibration[held])
        for estimator, result in candidates.items():
            if result["status"] == "fitted":
                parameter = Fraction(result["parameter_pct_exact"])
                result["held_folder_metrics"] = error_summary(parameter, observed)
                errors[estimator].append(Fraction(result["held_folder_metrics"]["mae_pp_exact"]))
        inner_folds.append({
            "held_calibration_folder": held,
            "held_family": calibration[held][0]["family"],
            "training_folders": inner_training,
            "training_families": [calibration[trial][0]["family"] for trial in inner_training],
            "candidates": candidates,
        })
    objective = {
        estimator: mean(scores) if len(scores) == len(training) else None
        for estimator, scores in errors.items()
    }
    selected = None
    candidates = fit_candidates(calibration, training)
    if all(value is not None for value in objective.values()) and all(
        result["status"] == "fitted" for result in candidates.values()
    ):
        selected = MEDIAN if objective[MEDIAN] <= objective[MEAN] + tolerance else MEAN
    return {
        "selected_estimator": selected,
        "failure": None if selected else "Required estimator fit or selection failed. No fallback.",
        "training_folders": training,
        "training_families": [calibration[trial][0]["family"] for trial in training],
        "training_weeks": sum(len(calibration[trial]) for trial in training),
        "inner_folds": inner_folds,
        "inner_objective_mae_pp": {
            estimator: float(value) if value is not None else None
            for estimator, value in objective.items()
        },
        "inner_objective_mae_pp_exact": {
            estimator: str(value) if value is not None else None
            for estimator, value in objective.items()
        },
        "candidates": candidates,
    }


def score_folder(stage, fold, weeks, fit_result, baselines):
    first = weeks[0]
    observed = weeks_percent(weeks)
    selected = fit_result["selected_estimator"]
    fold_scores, fold_residuals = [], []
    for estimator, result in {**fit_result["candidates"], **baselines}.items():
        if result["status"] == "failed":
            disposition = "failed"
        elif estimator == selected:
            disposition = "selected"
        elif estimator in baselines:
            disposition = "fixed_diagnostic"
        else:
            disposition = "unselected"
        record = {
            "stage": stage,
            "fold": fold,
            "calendar": first["calendar"],
            "group": first["group"],
            "trial": first["trial"],
            "family": first["family"],
            "role": first["role"],
            "estimator": estimator,
            "disposition": disposition,
            "unit": "percentage points",
            "required_weeks": len(weeks),
            **result,
        }
        if disposition != "failed":
            prediction = Fraction(result["parameter_pct_exact"])
            record.update(error_summary(prediction, observed))
            for week, value in zip(weeks, observed):
                fold_residuals.append({
                    "sample": week["sample"],
                    "group": week["group"],
                    "unit": "percentage points",
                    "observed": float(value),
                    "predicted": float(prediction),
                    "source_ref": "|".join(week["source_rows"]),
                    "calendar": first["calendar"],
                    "stage": stage,
                    "estimator": estimator,
                    "fold": fold,
                    "family": week["family"],
                    "role": week["role"],
                    "disposition": disposition,
                    "residual": float(prediction - value),
                    "residual_exact": str(prediction - value),
                })
        fold_scores.append(record)
    return fold_scores, fold_residuals


def summarize(records, expected_folders, groups):
    for group in groups:
        subset = [row for row in records if group(row)]
        if len(subset) != expected_folders or any(row["status"] == "failed" for row in subset):
            yield {"status": "incomplete", "folders_scored": sum("mae_pp" in row for row in subset)}
            continue
        yield {
            "status": "scored",
            "folders_scored": len(subset),
            "weeks_scored": sum(row["n"] for row in subset),
            "equal_folder_mean": {
                key: mean(row[key] for row in subset) for key in ("bias_pp", "mae_pp", "rmse_pp")
            },
            "between_folder_range": {
                key: [min(row[key] for row in subset), max(row[key] for row in subset)]
                for key in ("bias_pp", "mae_pp", "rmse_pp")
            },
        }


def deletion_spread(folds):
    spread = {}
    for estimator in (*ESTIMATORS, "selected_policy"):
        parameters = {}
        for omitted, fold in folds.items():
            choice = fold["selected_estimator"] if estimator == "selected_policy" else estimator
            result = fold["candidates"].get(choice, {})
            parameters[omitted] = result.get("parameter_pct")
        fitted = [parameter for parameter in parameters.values() if parameter is not None]
        spread[estimator] = {
            "prediction_equals_parameter": True,
            "parameter_and_prediction_pp_by_omitted_family": parameters,
            "parameter_and_prediction_pp_range": [min(fitted), max(fitted)] if fitted else None,
        }
    return spread


def calendar_assessment(weeks, protocol, common):
    calibration, challenge = fold_data(weeks, protocol)
    training = list(calibration)
    tolerance = Fraction(str(common["tie_tolerance_original_units"]))
    full = select(calibration, training, tolerance)
    outer = {
        held: {
            "held_calibration_folder": held,
            "held_family": calibration[held][0]["family"],
            **select(calibration, [trial for trial in training if trial != held], tolerance),
        }
        for held in calibration
    }
    baselines = {
        f"fixed_{Fraction(str(ratio)) * 100:.1f}".replace(".", "_"): {
            "status": "fixed", **parameter_record(Fraction(str(ratio)) * 100),
        }
        for ratio in common["fixed_ratio_baselines_fraction"]
    }
    challenge_family = {
        family["challenge"]: family["calibration"]
        for family in protocol["families"] if family["challenge"] is not None
    }
    design = {
        FITTED: [(trial, "all_calibration", records, full) for trial, records in calibration.items()],
        NESTED: [(trial, f"exclude_family_{trial}", records, outer[trial])
                 for trial, records in calibration.items()],
        PUBLISHED: [(trial, "all_calibration", records, full) for trial, records in challenge.items()],
        EXCLUDED: [
            (trial, f"exclude_family_{challenge_family[trial]}", records, outer[challenge_family[trial]])
            for trial, records in challenge.items()
        ],
    }
    result, residuals, summaries = {}, [], {}
    for stage, folders in design.items():
        scores = []
        for _, fold, records, fitted in folders:
            group_scores, group_residuals = score_folder(stage, fold, records, fitted, baselines)
            scores.extend(group_scores)
            residuals.extend(group_residuals)
        result[stage] = scores
        names = ("selected_policy", *ESTIMATORS, *baselines)
        matchers = [
            lambda row: row["disposition"] == "selected",
            *(lambda row, estimator=estimator: row["estimator"] == estimator for estimator in names[1:]),
        ]
        summaries[stage] = dict(zip(names, summarize(scores, len(folders), matchers)))
    result.update({
        "selected_estimator": full["selected_estimator"],
        "stage_summaries": summaries,
        "family_deletion_spread": deletion_spread(outer),
    })
    folds = {"all_calibration": full, "family_deletions": outer}
    return result, residuals, folds


def gate(calendars, folds, gate_rules, challenge_trials):
    checks = []
    tolerance = Fraction(str(gate_rules["max_mae_pp_per_high_dli_folder"]))
    if len(challenge_trials) != gate_rules["required_high_dli_folders"]:
        raise ValueError("Registered challenge cohort count conflicts with gate")
    for calendar in gate_rules["required_week_starts"]:
        for stage in gate_rules["apply_to"]:
            for trial in challenge_trials:
                scores = calendars[calendar][stage]
                selected = [row for row in scores if row["trial"] == trial and row["disposition"] == "selected"]
                score = selected[0] if len(selected) == 1 else None
                checks.append({
                    "calendar": calendar,
                    "stage": stage,
                    "trial": trial,
                    "group": f"Dataset{trial}_Orange",
                    "estimator": score["estimator"] if score else None,
                    "mae_pp": score["mae_pp"] if score else None,
                    "n": score["n"] if score else 0,
                    "passed": bool(score and Fraction(score["mae_pp_exact"]) <= tolerance),
                })
    fit_failures = [
        {"calendar": calendar, "fold": label, "reason": fit_result["failure"]}
        for calendar, fit_set in folds.items()
        for label, fit_result in [
            ("all_calibration", fit_set["all_calibration"]),
            *[(f"exclude_family_{family}", fold) for family, fold in fit_set["family_deletions"].items()],
        ]
        if fit_result["failure"] is not None
    ]
    passed = all(row["passed"] for row in checks) and not fit_failures
    return {
        "passed": passed,
        "status": "passes_retrospective_gate" if passed else "failed_retrospective_gate",
        "max_mae_pp_per_high_dli_folder": float(tolerance),
        "checks": checks,
        "fit_failures": fit_failures,
        "native_disposition": "separate_W4_75_admission_required" if passed else "not_admitted_v1",
    }
