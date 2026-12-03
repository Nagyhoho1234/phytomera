"""Normalize the independently reviewed W4-76 results without recomputing fits."""

import argparse
import csv
import io
import math
from pathlib import Path
import stat
import subprocess

from ..public_validation.custody import decode_json, verify_file
from .report import REPO, _git_query, _identity, _json_text, _output_entry, _output_path, _revision


MODULE = "research/wave4/model_correction"
EXAMPLES = "examples/research/model_correction"
DOCS = "docs/science/W4_MODEL_CORRECTION"
PP = "percentage points"
PCT = "percent of fresh mass"
PREFIT = ("contract-review", "design-review")
REVIEWS = ("science-review", "engineering-review")
CONTRACT_REVISION = "8278e9da4caadf89fe118a058cbb890250c021ef"
EXPOSURE_REVISION = "6ebe4f21470c215f928dbd5b2b2b70553876df88"
LEAF_REVISION = "226dfa177a45fc5ebcc4cbb463771f242dfa4cd0"
SOURCE_PINS = {
    "red": ("497371a07bc47d41059eda50204b7e6507b519dc", "ed90b869b9489975c2b4165966e4ee45c54cf6d5",
            "protocol.py", "scores.json"),
    "orange": ("75ba2a3ca94e8545149625702b9654027939baa0", "43137f7487009ef9d764b71eb6aae65d64b799ea",
               "model.py", "scores.json"),
    "belgian": ("0b78efb59c02e5044df7f01745e7304c4d48537c", "c3576573462356de23a3f7d223ca6ad33df62f38",
                "run.py", "score.json"),
    "agc": ("5740d3b0f3dca480ab74249b4afb92857d1f2d33", "ae1b56cc080db353c712a4c7752bb07c8b91e1c4",
            "__main__.py", "result.json"),
}
DWARF_STAGES = {
    "fitted_adequacy": ("All-calibration fit", "Low-DLI folders 1–4",
                        "Fit or fixed comparator scored on the same low-DLI folders."),
    "nested_calibration": ("Nested low-DLI assessment", "Low-DLI folders 1–4",
                           "Hold out one chamber-year family. Choose inside the remaining training folders."),
    "published_role_challenge": ("Published-role high-DLI challenge", "High-DLI folders 1a–3a",
                                 "Low-DLI-only selection and fit. Retain the low-DLI sibling of the scored folder."),
    "family_excluded_challenge": ("Family-excluded high-DLI challenge", "High-DLI folders 1a–3a",
                                  "Choose and fit on low-DLI folders after excluding the scored folder's sibling."),
}
DWARF_ESTIMATORS = {
    "policy": "Training-selected policy",
    "cohort_weighted_median": "Cohort-weighted median",
    "cohort_weighted_mean": "Cohort-weighted mean",
    "fixed_5_6": "Fixed 5.6% baseline",
    "fixed_4_7": "Fixed 4.7% sensitivity",
    "fixed_6_5": "Fixed 6.5% sensitivity",
}


def _pin(repo, artifacts, name, role, path, revision):
    locator = f"{revision}^{{commit}}:{path}"
    data = _git_query(repo, "blob", locator, error=f"unavailable assembly input {locator}")
    identity = _identity(data)
    verify_file(repo / path, **identity)
    artifacts.append({"id": name, "role": role, "root": "repo", "path": path,
                      "revision": revision, **identity})
    return data


def _candidate(name, endpoint, source, disposition, decision):
    return {
        "id": name, "endpoint": endpoint, "source": source, "revision": SOURCE_PINS[source][0],
        "disposition": disposition, "decision": decision, "evidence": [f"{source}-implementation"],
    }


def _assessment(name, label, endpoint, kind, candidate, cohort, grouping, selection, scope,
                finding, evidence, *, status="reported", metrics=(), residuals=()):
    record = {
        "id": name, "label": label, "endpoint": endpoint, "kind": kind, "status": status,
        "candidate": candidate, "cohort": cohort, "grouping": grouping, "selection": selection,
        "prior_exposure": None if kind == "numerical_parity" else True,
        "scope": scope, "finding": finding, "evidence": list(evidence),
        "metrics": list(metrics), "residuals": list(residuals),
    }
    if kind == "retrospective_transfer":
        record["selection_within_training"] = True
    return record


def _metric(name, group, value, unit, count):
    return {"metric": name, "group": group, "value": value, "unit": unit, "n": count}


def _residual(sample, group, unit, observed, predicted, source_ref, original, reason=None,
              in_support=True):
    if predicted is None:
        if original is not None or not reason:
            raise ValueError(f"{sample} missing prediction without consistent exclusion")
    elif original is None or not math.isclose(predicted - observed, original,
                                               rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"{sample} source residual differs from prediction minus observation")
    result = {"sample": sample, "group": group, "unit": unit, "observed": observed,
              "predicted": predicted, "source_ref": source_ref, "in_support": in_support}
    if reason:
        result["reason"] = reason
    return result


def _dwarf_estimator(value):
    if value.startswith("fixed_"):
        return value.replace("_pct", "").replace(".", "_")
    return value


def _dwarf_folder_scores(calendar, stage, source):
    if source == "orange":
        return [
            (row["group"], row["fold"], _dwarf_estimator(row["estimator"]),
             row["disposition"] == "selected", row)
            for row in calendar[stage]
        ]
    return [
        (folder["cohort"], folder["fold"], _dwarf_estimator(estimator),
         folder["selected_estimator"] == estimator, metrics)
        for folder in calendar[stage]["folders"] for estimator, metrics in folder["metrics"].items()
    ]


def _dwarf_summary(calendar, stage, source, estimator):
    if source == "red":
        key = "selected" if estimator == "policy" else estimator
        if estimator.startswith("fixed_"):
            key = "fixed_" + estimator[len("fixed_"):].replace("_", ".") + "_pct"
        summary = calendar[stage]["summaries"][key]
        return summary, summary["folders"], summary["weeks"]
    key = "selected_policy" if estimator == "policy" else estimator
    summary = calendar["stage_summaries"][stage][key]
    return summary, summary["folders_scored"], summary["weeks_scored"]


def _dwarf(source, data, candidate_rows, assessments, summaries):
    scores = decode_json(data[f"{source}-scores"])
    endpoint = scores["cultivar"] + " ripe-fruit DMC"
    residuals = list(csv.DictReader(io.StringIO(data[f"{source}-residuals"].decode("utf-8-sig"))))
    if any(row["stage"] not in DWARF_STAGES or row["calendar"] not in scores["calendars"]
           or _dwarf_estimator(row["estimator"]) not in DWARF_ESTIMATORS for row in residuals):
        raise ValueError(f"{source} residual has an unresolved stage, calendar or estimator")
    gate = scores["gate"]
    checks = {
        (row["calendar"], row["stage"], row.get("cohort") or row["group"]): row
        for row in gate["checks"]
    }
    failed = [row for row in gate["checks"] if not row.get("met", row.get("passed"))]
    if len(checks) != 12 or len(gate["checks"]) != len(checks) or not failed:
        raise ValueError(f"{source} archived gate checks are incomplete")
    failures = ", ".join(sorted({row.get("folder") or row["trial"] for row in failed}))
    finding = f"{len(failed)}/{len(checks)} high-DLI MAE checks failed, all in {failures}."
    summaries.append({"endpoint": endpoint, "finding": finding})
    evidence = (f"{source}-implementation", f"{source}-scores", f"{source}-calibration",
                f"{source}-residuals", *REVIEWS)
    for estimator, label in DWARF_ESTIMATORS.items():
        name = f"{source}-{estimator}"
        if estimator == "policy":
            disposition, decision = "rejected", finding + " Retain for exposed retrospective study."
        elif estimator.startswith("fixed_"):
            disposition, decision = "baseline", "Fixed comparator. Excluded from model selection."
        else:
            disposition, decision = "candidate", "Alternative estimator assessed under the frozen training rules."
        candidate_rows.append(_candidate(name, endpoint, source, disposition, decision))
        for stage, (stage_label, cohort, selection) in DWARF_STAGES.items():
            metrics, rows = [], []
            roles = {}
            for calendar_name, calendar in scores["calendars"].items():
                for cohort_id, fold, family, selected, score in _dwarf_folder_scores(calendar, stage, source):
                    if not (selected if estimator == "policy" else estimator == family):
                        continue
                    group = f"{calendar_name} / {cohort_id}"
                    roles[(calendar_name, cohort_id, fold)] = family
                    for key in ("bias_pp", "mae_pp", "rmse_pp"):
                        metric = _metric(key, group, score[key], PP, score["n"])
                        check = checks.get((calendar_name, stage, cohort_id))
                        if estimator == "policy" and key == "mae_pp" and check:
                            if score["mae_pp"] != check["mae_pp"] or score["n"] != check["n"]:
                                raise ValueError(f"{source} gate operand differs for {group}")
                            metric.update(criterion="≤ 1 percentage point",
                                          met=check.get("met", check.get("passed")))
                        metrics.append(metric)
                summary, n_folders, n_weeks = _dwarf_summary(calendar, stage, source, estimator)
                group = f"{calendar_name} / equal-folder summary"
                metrics.append(_metric("supporting_weeks", group, n_weeks, "weeks", n_folders))
                for key, value in summary["equal_folder_mean"].items():
                    metrics.append(_metric(f"equal_folder_{key}", group, value, PP, n_folders))
                    low, high = summary["between_folder_range"][key]
                    metrics.append(_metric(f"min_folder_{key}", group, low, PP, n_folders))
                    metrics.append(_metric(f"max_folder_{key}", group, high, PP, n_folders))
            for row in residuals:
                calendar_name, cohort_id = row["calendar"], row["group"]
                family = roles.get((calendar_name, cohort_id, row["fold"]))
                if row["stage"] == stage and family == _dwarf_estimator(row["estimator"]):
                    rows.append(_residual(row["sample"], f"{calendar_name} / {cohort_id}", PCT,
                                          float(row["observed"]), float(row["predicted"]),
                                          row["source_ref"], float(row["residual"])))
            if len(rows) != sum(metric["n"] for metric in metrics if metric["metric"] == "mae_pp"):
                raise ValueError(f"{source} {stage} {estimator} score/residual denominator mismatch")
            reported_finding = decision
            if estimator == "policy" and stage == "fitted_adequacy":
                reported_finding = "Descriptive agreement with calibration folders."
            elif estimator == "policy" and stage == "nested_calibration":
                reported_finding = "Exposed low-DLI assessment with selection inside training folds."
            assessments.append(_assessment(
                f"{name}-{stage}", f"{endpoint} · {stage_label} · {label}", endpoint,
                "fitted_adequacy" if stage == "fitted_adequacy" else "retrospective_transfer",
                name, f"{source.title()} {cohort}",
                "Cultivar/folder weeks under Monday and Thursday calendars, within chamber-year families",
                selection if not estimator.startswith("fixed_") else "Fixed comparator, no selection.",
                "Fully ripe harvest DMC in named cultivar and archived chamber regimes.",
                reported_finding, evidence, metrics=metrics, residuals=rows,
            ))


def _belgian(data, candidate_rows, assessments, summaries):
    endpoint = "Hoogstraten measured total fruit DW"
    scores = decode_json(data["belgian-scores"])
    details = decode_json(data["belgian-residuals"])
    if scores["verdict"] != "fail" or details["calibration_sha256"] != scores["calibration_sha256"]:
        raise ValueError("Belgian archived gate or calibration lock differs")
    fall = scores["fall_challenge"]
    candidate_mae = fall["metrics"]["fw_proportional"]["date_balanced_mae"]
    baseline_mae = fall["metrics"]["fixed_0.056"]["date_balanced_mae"]
    finding = (f"Fall MAE {candidate_mae:.6f} g exceeds 0.5 g and worsens the matched 5.6% "
               f"baseline ({baseline_mae:.6f} g). Absolute bias also fails. "
               f"Support {fall['coverage']['supported']}/{fall['coverage']['eligible']} fruit.")
    summaries.append({"endpoint": endpoint, "finding": finding})
    estimators = {
        "fw_proportional": ("fw-proportional", "Summer-fitted FW-only conversion"),
        "fixed_0.056": ("fixed-056", "Fixed 5.6% baseline"),
        "fixed_0.047": ("fixed-047", "Fixed 4.7% sensitivity"),
        "fixed_0.065": ("fixed-065", "Fixed 6.5% sensitivity"),
    }
    stages = {
        "summer_fitted_adequacy": ("Summer fit", "Hoogstraten summer wave",
                                   "One coefficient fitted from summer triplets.", "fitted_adequacy"),
        "summer_date_deletion": ("Summer date deletion", "Hoogstraten summer wave",
                                 "Refit using all other dates, keeping both zones together.",
                                 "retrospective_transfer"),
        "fall_challenge": ("Matched-support fall challenge", "Hoogstraten fall wave",
                           "Locked summer training and FW support. Fall outcomes score only.",
                           "retrospective_transfer"),
        "historical_full_fall": ("Historical full fall", "Hoogstraten fall wave",
                                 "Frozen W4-72 fixed comparison on the full wave.",
                                 "retrospective_transfer"),
    }
    evidence = ("belgian-implementation", "belgian-scores", "belgian-calibration",
                "belgian-residuals", "belgian-exclusions", *REVIEWS)
    for estimator, (tag, label) in estimators.items():
        candidate = "belgian-" + tag
        fitted = estimator == "fw_proportional"
        decision = finding if fitted else "Fixed comparison. Matched and historical full support are separate."
        candidate_rows.append(_candidate(candidate, endpoint, "belgian",
                                         "rejected" if fitted else "baseline", decision))
        for stage, (stage_label, cohort, selection, kind) in stages.items():
            source = scores[stage]["metrics"]
            if estimator not in source:
                continue
            score = source[estimator]
            metrics = [_metric(key, "Overall", score[key], "g", score["n"])
                       for key in ("date_balanced_bias", "date_balanced_mae", "row_pooled_rmse")]
            if fitted and stage == "fall_challenge":
                for check in scores["gate"]:
                    key = check["metric"]
                    unit = "g" if key.endswith("_g") else ("fraction" if key.endswith("_fraction") else "dates")
                    count = score["n"] if unit == "g" else score["dates"]
                    if unit == "fraction":
                        count = fall["coverage"]["eligible"]
                    metrics.append({**_metric(key, "Frozen gate", check["value"], unit, count),
                                    "criterion": f'{check["relation"]} {check["limit"]} {unit}',
                                    "met": check["passed"]})
            for date, daily in score["by_date"].items():
                for metric in ("bias", "mae", "rmse"):
                    key = metric if stage == "historical_full_fall" else metric + "_g"
                    metrics.append(_metric(key, date, daily[key], "g", daily["n"]))
            rows = []
            for row in details[stage]:
                values = row["comparisons"].get(estimator, {})
                rows.append(_residual(
                    row["sample_id"], row["group"], "g", float(row["dry_weight_g"]), values.get("prediction_g"),
                    row["source_locator"], values.get("residual_g"), row.get("outside_reason"),
                    row.get("in_domain", row.get("within_historical_75g_attainable_mass")),
                ))
                if stage == "historical_full_fall" and not row["within_historical_75g_attainable_mass"]:
                    rows[-1]["reason"] = "Outside historical 75 g attainable FW; fixed diagnostic retained."
            if score["n"] != sum(row["predicted"] is not None for row in rows):
                raise ValueError(f"Belgian {stage} {estimator} score/residual denominator mismatch")
            assessments.append(_assessment(
                f"{candidate}-{stage}", f"{endpoint} · {stage_label} · {label}", endpoint,
                kind, candidate, cohort, "Destructive fruit samples grouped by date across both zones",
                selection, "Measured same-fruit FW to reported whole-fruit total DW. Cultivar unknown.",
                decision, evidence, metrics=metrics, residuals=rows,
            ))


def _agc(data, candidate_rows, assessments, summaries):
    endpoint = "Axiany/Maxifort Reference laboratory DMC"
    result = decode_json(data["agc-scores"])
    fit = result["scores"]["all_date_fit"]["mae_pp"]
    deletion = result["scores"]["leave_one_date_out"]["mae_pp"]
    finding = (f"Offline within-crop adequacy thresholds met. Fit MAE {fit:.6f} pp. "
               f"Leave-one-date-out MAE {deletion:.6f} pp. Six dates from one managed crop.")
    if not result["gate"]["passes"] or result["native_admission"] or result["prospective_eligible"]:
        raise ValueError("Axiany archived scope or gate differs")
    summaries.append({"endpoint": endpoint, "finding": finding})
    evidence = ("agc-implementation", "agc-scores", *REVIEWS)
    candidate_rows.append(_candidate("agc-reference-median", endpoint, "agc", "selected",
                                     finding + " Retain offline at the archived assay boundary."))
    labels = {
        "all_date_fit": "All-date fit", "leave_one_date_out": "Within-crop leave-one-date-out",
        "adjacent_pair_deletion": "Within-crop adjacent-pair sensitivity", "baseline_5_6": "Fixed 5.6% baseline",
        "baseline_4_7": "Fixed 4.7% sensitivity", "baseline_6_5": "Fixed 6.5% sensitivity",
    }
    for stage, label in labels.items():
        baseline = stage.startswith("baseline")
        candidate = "agc-" + stage if baseline else "agc-reference-median"
        scope_finding = "Fixed comparison on the six archived dates." if baseline else finding
        if stage == "adjacent_pair_deletion":
            scope_finding = "Descriptive sensitivity. The formal gate uses all-date fit and leave-one-date-out."
        if baseline:
            candidate_rows.append(_candidate(candidate, endpoint, "agc", "baseline", scope_finding))
        score = result["scores"][stage]
        metrics = [_metric(key, "Reference dates", score[key], PP, score["n_dates"])
                   for key in ("bias_pp", "mae_pp", "rmse_pp", "max_absolute_error_pp")]
        if not baseline:
            for metric, limit_key in ((metrics[1], "max_mae_pp"), (metrics[3], "max_absolute_error_pp")):
                limit = result["gate"][limit_key]
                sensitivity = " (sensitivity only)" if stage == "adjacent_pair_deletion" else ""
                metric.update(criterion=f"≤ {limit} pp{sensitivity}", met=metric["value"] <= limit)
        rows = [
            _residual(str(row["excel_day"]), row["observed_on"], PCT, row["observed_pct_fw"],
                      row["predicted_pct_fw"], f'{row["source_member"]}:{row["source_line"]}'
                      f' field {row["source_field_one_based"]}', row["residual_pp"])
            for row in result["residuals"] if row["assessment_id"] == stage
        ]
        if score["n_dates"] != len(rows) or score["n_crops"] != 1:
            raise ValueError(f"Axiany {stage} date or crop denominator differs")
        assessments.append(_assessment(
            "agc-" + stage, f"{endpoint} · {label}", endpoint,
            "fitted_adequacy",
            candidate, "Axiany/Maxifort Reference crop", "Equal-weight laboratory dates in one crop",
            "Prespecified median on the stage's training dates." if not baseline else "Fixed comparator.",
            result["domain"], scope_finding, evidence, metrics=metrics, residuals=rows,
        ))


def _holds(data, assessments, summaries):
    exposure = decode_json(data["exposure"])
    register = exposure["cohort_register"]
    count = (len(register["dwarf"]["cohorts"]) + len(register["hoogstraten_fruit"]["cohorts"])
             + 1 + len(register["agc_axiany"]["compartments"]))
    if count != 23 or exposure["prospective_status"]["eligible_cohort_ids"]:
        raise ValueError("Prospective eligibility differs from the frozen exposure review")
    exposure_finding = f"All {count} registered cohorts were exposed. Zero fresh eligible cohorts."
    native_finding = ("Zero qualifying operators. Three empirical gates failed. Axiany's archived "
                      "laboratory assay boundary lacks an admitted native input.")
    holds = [
        ("prospective", "Prospective validation", "prospective_validation", "pending",
         "All cohorts in exposure v1", "Independent plant, trial or site groups are required.",
         exposure_finding, ("contract", "exposure", *REVIEWS)),
        ("native", "W4-75 numerical parity", "numerical_parity", "pending",
         "All assessed source/endpoint combinations", "Native observation operator or witness",
         native_finding, ("contract", "leaf-decision", *REVIEWS)),
    ]
    leaf = decode_json(data["leaf-decision"])
    contract = decode_json(data["contract"])
    diameter = next(row for row in contract["endpoints"]
                    if row["id"] == "hoogstraten_maximum_diameter_given_fw")
    holds.append(("belgian-diameter", "Hoogstraten maximum diameter", "unsupported_endpoint",
                  "unsupported", diameter["cohort"], diameter["grouping"],
                  diameter["hold_reason"], ("contract", *REVIEWS)))
    leaf_finding = {
        "leuven_leaf_area_capacity": ("Leuven individual-leaf area", "Inconclusive screen. Nine excesses "
                                      "occurred on DAP 46 only. No admissible parameter change."),
        "dwarf_foliage_area_capacity": ("Dwarf foliage area", "No detected incompatibility with the "
                                        "generous bound. No predictive pass or parameter change."),
        "dwarf_standing_fruit_capacity": ("Dwarf standing fruit count", "Three groups exceeded the "
                                         "fixed clock/topology inventory. No replacement clock or capacity identified."),
    }
    for row in leaf["endpoints"]:
        label, finding = leaf_finding[row["id"]]
        holds.append((row["id"], label, "unsupported_endpoint", "unsupported",
                      row.get("cohort", "Righini dwarf trial folders"),
                      "Preserved W4-72 sampling and eligibility boundaries", finding,
                      ("leaf-decision", "leaf-note", *REVIEWS)))
    for name, endpoint, kind, status, cohort, grouping, finding, evidence in holds:
        scope = "No new assessment score in this category. Preserve the linked evidence and decision."
        assessments.append(_assessment(name, endpoint, endpoint, kind, None, cohort, grouping,
                                       "No new fit or model selection.", scope, finding, evidence,
                                       status=status))
        summaries.append({"endpoint": endpoint, "finding": finding})


def _source_artifacts(repo, artifacts, assembly_revision):
    static_pins = (
        ("contract", "contract", f"{MODULE}/contracts/endpoints-v1.json", CONTRACT_REVISION),
        ("exposure", "exposure", f"{MODULE}/contracts/exposure-v1.json", EXPOSURE_REVISION),
        ("contract-review", "review", f"{DOCS}_CONTRACT_REVIEW.md",
         "7b2cfb3bc2074aca351a7d991fa9aa5d97741b92"),
        ("design-review", "review", f"{DOCS}_HIGH_REVIEW.md",
         "8a1b09142e440faba029737ace24309932587722"),
        ("science-review", "review", f"{DOCS}_ASSESSMENT_REVIEW.md",
         "241231eb1a3924097a4ff1a15b32f91ec27d18a5"),
        ("engineering-review", "review", f"{DOCS}_ENGINEERING_REVIEW.md",
         "703c06975702d817020151f4af8236091c91888d"),
        ("leaf-decision", "result", f"{EXAMPLES}/leaf_count/decision.json", LEAF_REVISION),
        ("leaf-note", "result", f"{DOCS}_LEAF_COUNT.md", LEAF_REVISION),
        ("assembly-tool", "tool", f"{MODULE}/assemble.py", assembly_revision),
        ("report-tool", "tool", f"{MODULE}/report.py", assembly_revision),
    )
    pins = list(static_pins)
    for source, (code, results, implementation, scores) in SOURCE_PINS.items():
        pins.extend((
            (f"{source}-implementation", "implementation", f"{MODULE}/{source}/{implementation}", code),
            (f"{source}-scores", "result", f"{EXAMPLES}/{source}/{scores}", results),
            (f"{source}-note", "result", f"{DOCS}_{source.upper()}.md", results),
        ))
        if source in {"red", "orange"}:
            pins.extend((
                (f"{source}-calibration", "calibration", f"{EXAMPLES}/{source}/calibration-manifest.json", results),
                (f"{source}-residuals", "result", f"{EXAMPLES}/{source}/residuals.csv", results),
                (f"{source}-observations", "result", f"{EXAMPLES}/{source}/observations.json", results),
            ))
        elif source == "belgian":
            for name in ("calibration", "residuals", "exclusions"):
                pins.append((f"{source}-{name}", "calibration" if name == "calibration" else "result",
                             f"{EXAMPLES}/{source}/{name}.json", results))
    return {name: _pin(repo, artifacts, name, role, path, revision)
            for name, role, path, revision in pins}


def _commands(assembly_revision, data):
    red = decode_json(data["red-calibration"])["reproduction"].replace('"<project root>"', '$project')
    orange = decode_json(data["orange-calibration"])["reproduction"].replace("<project-root>", "$project")
    return [
        '$project = "E:/Paradicsom_fejlődés"',
        red, orange,
        "$belgian = Join-Path $project 'literature/work/w4_public_dataset_audit_wholeplant_2026-12-03/Mendeley_9hyv69sm82-1.zip'",
        f"python -m research.wave4.model_correction.belgian.run calibrate --archive $belgian --code-revision {SOURCE_PINS['belgian'][0]} --out out/hoogstraten-replay/calibration.json",
        f"python -m research.wave4.model_correction.belgian.run assess --archive $belgian --code-revision {SOURCE_PINS['belgian'][0]} --calibration out/hoogstraten-replay/calibration.json --out out/hoogstraten-replay/assessment",
        "$agc = Join-Path $project 'literature/work/fruit_dataset_audit/AutonomousGreenhouseChallenge_edition2.7z'",
        f'python -m research.wave4.model_correction.agc --archive $agc --seven-zip "C:/Program Files/7-Zip/7z.exe" --code-revision {SOURCE_PINS["agc"][0]} --out out/model-correction/agc-replay',
        f"python -m research.wave4.model_correction.assemble --assembly-revision {assembly_revision} --output {EXAMPLES}/report/evidence.json --check",
        f'python -m research.wave4.model_correction.report --input {EXAMPLES}/report/evidence.json --output {EXAMPLES}/report --evidence-root "project=$project" --check',
    ]


def assemble(assembly_revision, repo=REPO):
    """Return a deterministic envelope derived from the exact reviewed artifacts."""
    assembly_revision = _revision(assembly_revision, "assembly revision")
    repo = Path(repo).resolve()
    artifacts, candidates, assessments, summary = [], [], [], []
    data = _source_artifacts(repo, artifacts, assembly_revision)
    exposure = decode_json(data["exposure"])
    for i, (path, pin) in enumerate(exposure["custody"]["verified_files"].items(), 1):
        artifacts.append({"id": f"raw-{i:02}", "role": "input", "root": "project", "path": path,
                          "size_bytes": pin["size_bytes"], "sha256": pin["sha256"]})
    for source in ("red", "orange"):
        _dwarf(source, data, candidates, assessments, summary)
    _belgian(data, candidates, assessments, summary)
    _agc(data, candidates, assessments, summary)
    _holds(data, assessments, summary)
    count = sum(len(row["residuals"]) for row in assessments)
    summary.append({"endpoint": "Residual views",
                    "finding": f"{count:,} report residual rows. Selected-policy, alternative and "
                               "baseline views can reuse the same measurements. See assessment grouping "
                               "and metric denominators for the count in each comparison."})
    return {"schema_version": 1, "artifacts": artifacts, "candidates": candidates,
            "assessments": assessments, "summary": summary,
            "reproduction": _commands(assembly_revision, data)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assembly-revision", required=True, help="frozen assembly tool commit")
    parser.add_argument("--output", type=Path, required=True, help="envelope path")
    parser.add_argument("--check", action="store_true", help="compare existing envelope bytes")
    args = parser.parse_args(argv)
    try:
        output = _output_path(args.output)
        for parent in reversed(output.parents):
            entry = _output_entry(parent)
            if entry is not None and not stat.S_ISDIR(entry.st_mode):
                raise ValueError(f"envelope parent is not a directory: {parent}")
        entry = _output_entry(output)
        if args.check and (entry is None or not stat.S_ISREG(entry.st_mode)):
            raise ValueError(f"missing regular evidence envelope: {output}")
        if not args.check and entry is not None:
            raise ValueError(f"evidence envelope already exists: {output}")
        rendered = _json_text(assemble(args.assembly_revision)).encode("utf-8")
        if args.check:
            if output.read_bytes() != rendered:
                raise ValueError(f"evidence envelope differs: {output}")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as stream:
                stream.write(rendered)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Model correction assembly error: {error}\n")


if __name__ == "__main__":
    main()
