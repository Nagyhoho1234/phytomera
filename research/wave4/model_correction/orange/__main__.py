"""Reproduce the frozen F13469B Orange assessment from local 4TU evidence."""

import argparse
import csv
import io
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

from . import model, source


ARTIFACT_DIR = "examples/research/model_correction/orange"
CODE_FILES = ("__init__.py", "__main__.py", "model.py", "source.py", "test_orange.py")
RESIDUAL_FIELDS = (
    "sample", "group", "unit", "observed", "predicted", "source_ref", "calendar",
    "stage", "estimator", "fold", "family", "role", "disposition", "residual", "residual_exact",
)


def code_pin(revision):
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("--code-revision requires a full immutable 40-hex commit")
    if source.git("cat-file", "-t", revision).strip() != b"commit":
        raise ValueError("--code-revision does not identify a commit")
    freeze = source.git("log", "-1", "--format=%H", revision, "--", source.CODE_DIR)
    if freeze.strip().decode("ascii") != revision:
        raise ValueError("--code-revision must identify the frozen Orange code commit")
    documents = {}
    for filename in CODE_FILES:
        path = f"{source.CODE_DIR}/{filename}"
        blob = source.git("show", f"{revision}:{path}")
        expected = source.identity(blob)
        source.historical.checked((source.ROOT / path).read_bytes(), expected, path)
        documents[path] = expected
    return {"revision": revision, "verified_files": documents}


def historical_comparison(details, path_pin):
    fixed = details["tests"]["dwarf_fruit_dmc"]
    results = {}
    for calendar, key in (("Monday", "primary"), ("Thursday", "shifted_primary")):
        old = fixed[key]
        groups = [row for row in old["groups"] if row["group"].endswith("_Orange")]
        results[calendar] = {
            "prediction_percent": old["prediction_percent"],
            "orange_folder_metrics": groups,
            "orange_failing_heldout_groups": [
                group for group in old["failing_heldout_groups"] if group.endswith("_Orange")
            ],
            "frozen_full_dwarf_verdict": old["verdict"],
        }
    return {
        "study": "Frozen W4-72 fixed comparison",
        "source_pin": path_pin,
        "calendars": results,
        "frozen_full_dwarf_verdict": fixed["verdict"],
    }


def assess(project_root, archive_tool, revision):
    frozen_code = code_pin(revision)
    contract, exposure, manifest, old_details, provenance = source.pins()
    endpoint, = [entry for entry in contract["endpoints"] if entry["id"] == source.ENDPOINT]
    if endpoint["cultivar"] != source.CULTIVAR:
        raise ValueError("Frozen endpoint cultivar conflicts with the Orange runner")
    protocol = contract[endpoint["protocol"]]
    common = contract["common_reporting"]
    rows, input_sources = source.extract(project_root, archive_tool, contract, exposure, manifest)
    observations = {"schema_version": 1, "raw_production_rows": rows, "calendars": {}}
    scores = {
        "schema_version": 1,
        "endpoint_id": source.ENDPOINT,
        "source": "dwarf",
        "cultivar": source.CULTIVAR,
        "assessment_label": contract["exposure"]["assessment_label"],
        "calendars": {},
    }
    calibration_manifest = {
        "schema_version": 1,
        "endpoint_id": source.ENDPOINT,
        "cultivar": source.CULTIVAR,
        "assay": source.ASSAY,
        "unit": "percent of fresh mass",
        "code": frozen_code,
        "provenance": provenance,
        "inputs": input_sources,
        "study_domain": protocol["domain"],
        "group_families": protocol["families"],
        "eligibility": protocol["eligibility"],
        "exclusions": protocol["exclusions"],
        "candidate_definitions": protocol["candidates"],
        "selection_rule": protocol["selection"],
        "prior_baselines": common["baseline_roles"],
        "exposure": {
            "label": contract["exposure"]["assessment_label"],
            "prior_use": protocol["exposure"],
            "assessment_use": (
                "Only low-DLI training weeks select or fit. High-DLI responses are scored after "
                "both selections, including unselected candidate diagnostics."
            ),
            "prospective_eligible_cohorts": contract["exposure"]["fresh_independent_cohorts"],
        },
        "reproduction": (
            "python -m research.wave4.model_correction.orange --project-root <project-root> "
            f"--code-revision {revision} --output {ARTIFACT_DIR} --check"
        ),
        "calendars": {},
    }
    residuals = []
    for calendar in protocol["calendar_week_starts"]:
        weeks = source.weekly_rows(rows, calendar)
        counts = {}
        for trial, family, role in source.trial_folders(protocol):
            folder_rows = [row for row in rows if row["trial"] == trial]
            folder_weeks = [week for week in weeks if week["trial"] == trial]
            counts[trial] = {
                "role": role,
                "family": family["id"],
                "source_rows": len(folder_rows),
                "eligible_source_rows": sum(row["eligible"] for row in folder_rows),
                "excluded_source_rows": sum(not row["eligible"] for row in folder_rows),
                "eligible_weeks": len(folder_weeks),
                "multivalue_weeks": sum(week["multivalue_week"] for week in folder_weeks),
                "duplicate_fraction_rows": sum(week["duplicate_fraction_rows"] for week in folder_weeks),
                "coverage": "archived_eligible_weekly_assay",
                "weekly_sample_ids": [week["sample"] for week in folder_weeks],
            }
        observations["calendars"][calendar] = weeks
        calendar_scores, calendar_residuals, calendar_folds = model.calendar_assessment(weeks, protocol, common)
        scores["calendars"][calendar] = calendar_scores
        calibration_manifest["calendars"][calendar] = {
            "folder_counts_and_week_ids": counts, **calendar_folds,
        }
        residuals.extend(calendar_residuals)
    scores["gate"] = model.gate(
        scores["calendars"], calibration_manifest["calendars"], protocol["gate"],
        protocol["challenge_folders"],
    )
    scores["historical_fixed_comparison"] = historical_comparison(old_details, provenance["historical_details"])
    calibration_manifest["gate_passed"] = scores["gate"]["passed"]
    monday = calibration_manifest["calendars"]["Monday"]["all_calibration"]
    candidate = monday["candidates"].get(monday["selected_estimator"])
    calibration_manifest["candidate"] = {
        "calendar": "Monday",
        "fit": "all_calibration",
        "estimator": monday["selected_estimator"],
        "status": "locked_for_separate_admission_review" if scores["gate"]["passed"] else "retrospective_only",
        "native_admission": scores["gate"]["native_disposition"],
        **({key: candidate[key] for key in ("parameter_pct", "parameter_pct_exact")} if candidate else {}),
    }
    return {
        "scores.json": json_bytes(scores),
        "residuals.csv": csv_bytes(residuals),
        "observations.json": json_bytes(observations),
        "calibration-manifest.json": json_bytes(calibration_manifest),
    }


def json_bytes(data):
    return (json.dumps(data, indent=2, allow_nan=False, ensure_ascii=True) + "\n").encode()


def csv_bytes(rows):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=RESIDUAL_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode()


def output_kind(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "missing"
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"Redirected output path is unsupported: {path}")
    if stat.S_ISDIR(info.st_mode):
        return "directory"
    if stat.S_ISREG(info.st_mode):
        return "file"
    raise ValueError(f"Unsupported output path type: {path}")


def write_artifacts(output, artifacts, check):
    if ".." in output.parts:
        raise ValueError("Output path cannot contain a parent-directory component")
    output = output.absolute()
    for parent in reversed(output.parents):
        if output_kind(parent) == "file":
            raise ValueError(f"Output parent is not a directory: {parent}")
    kind = output_kind(output)
    if check:
        if kind != "directory":
            raise ValueError(f"Assessment output directory is missing or invalid: {output}")
        mismatches = [
            name for name, data in artifacts.items()
            if output_kind(output / name) != "file" or (output / name).read_bytes() != data
        ]
        if mismatches:
            raise ValueError(f"Missing or different assessment artifact(s): {', '.join(mismatches)}")
        print(f"Verified {len(artifacts)} deterministic Orange assessment artifacts")
    else:
        if kind != "missing":
            raise ValueError(f"Generation requires a fresh output directory: {output}")
        output.mkdir(parents=True, exist_ok=False)
        for name, data in artifacts.items():
            with (output / name).open("xb") as artifact:
                artifact.write(data)
        print(f"Wrote {len(artifacts)} Orange assessment artifacts")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True, help="Local root containing literature/")
    parser.add_argument("--code-revision", required=True, help="Full hash of the frozen Orange code commit")
    parser.add_argument("--output", type=Path, required=True, help="Directory containing assessment artifacts")
    parser.add_argument("--archive-tool", default="tar", help="bsdtar with 7z support, default tar")
    parser.add_argument("--check", action="store_true", help="Compare generated bytes without writing files")
    args = parser.parse_args()
    try:
        artifacts = assess(args.project_root, args.archive_tool, args.code_revision)
        write_artifacts(args.output, artifacts, args.check)
    except subprocess.CalledProcessError as error:
        print(f"Orange assessment failed: {error}: {error.stderr.decode(errors='replace').strip()}", file=sys.stderr)
        return 2
    except (ValueError, OSError, ArithmeticError, csv.Error, KeyError) as error:
        print(f"Orange assessment failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
