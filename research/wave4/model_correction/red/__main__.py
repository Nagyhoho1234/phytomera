"""Reproduce the W4-74 F12414 Red assessments from retained 4TU source files."""

import argparse
import csv
import io
import json
import stat
import subprocess
import sys
from decimal import DecimalException
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from . import protocol, source


RESULT_FILES = ("scores.json", "residuals.csv", "observations.json")
PUBLISHED = Path("examples/research/model_correction/red")
MODULE = "research.wave4.model_correction.red"


def json_text(payload):
    def encode(value):
        if isinstance(value, Fraction):
            return float(value)
        raise TypeError(f"cannot encode {type(value)} as JSON")
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False, default=encode) + "\n"


def residual_csv(residuals):
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, residuals[0].keys(), lineterminator="\n")
    writer.writeheader()
    for row in residuals:
        writer.writerow({key: float(value) if isinstance(value, Fraction) else value for key, value in row.items()})
    return text.getvalue()


def artifacts(project_root, revision, archive_tool):
    code = source.code_identity(revision)
    inputs, input_identities = source.frozen_inputs()
    contract = inputs["contract"]
    design = contract["dwarf_dmc_protocol"]
    design_endpoint, = [entry for entry in contract["endpoints"] if entry["id"] == source.ENDPOINT]
    records, members = source.extract(project_root, inputs, archive_tool)
    folders = design["calibration_folders"] + design["challenge_folders"]
    if set(members) != set(folders):
        raise ValueError("the seven required Red production tables are not present")
    weekly = {calendar: source.weekly_groups(records, folders, weekday)
              for calendar, weekday in source.WEEKDAYS.items()}
    calendars, fits, gate, residuals = protocol.assess(weekly, contract)

    identity = {
        "schema_version": 1, "endpoint_id": source.ENDPOINT, "cultivar": design_endpoint["cultivar"],
        "source": source.STUDY, "dataset_doi": contract["sources"]["dwarf"]["doi"],
        "assessment_label": contract["exposure"]["assessment_label"], "candidate_code_revision": revision,
    }
    scores = {
        **identity, "calendars": calendars, "gate": gate, "target": design["target"],
        "units": "percentage points for error; percent fresh mass for predicted and observed DMC",
        "high_dli_selection": "none; alternative and baseline challenge scores are diagnostics",
        "identifiability": design["identifiability"],
    }
    evidence = {
        **identity, "production_rows": records, "production_members": members, "weekly": weekly,
        "exclusions": design["exclusions"],
    }
    result_texts = dict(zip(RESULT_FILES, (json_text(scores), residual_csv(residuals), json_text(evidence))))

    archive_path = inputs["exposure"]["custody"]["sources"]["dwarf"]["archive"]
    archive = inputs["exposure"]["custody"]["verified_files"][archive_path]
    manifest = {
        **identity, "pinned_git_inputs": input_identities, "code_files": code,
        "archive": {"root": "project", "path": archive_path, **archive},
        "production_members": members,
        "protocol": design, "calibrations": fits, "summary_gate": gate["disposition"],
        "retrospective_only_evidence": True, "prospective_cohort_ids": [],
        "source_roles": "Published calibration and challenge roles preserved; siblings share a chamber/year.",
        "fit_exposure": "W4-74 selection and fitting use low-DLI training weeks exclusively, by calendar and split.",
        "assessment_exposure": "All seven Red folders were already exposed under W4-72.",
        "historical_reference": "examples/research/public_validation/dwarf/details.json",
        "reproduction": f'python -m {MODULE} --project-root "<project root>" --code-revision {revision} '
                        f'--output {PUBLISHED.as_posix()} --check',
        "outputs": {name: {"sha256": sha256(text.encode("utf-8")).hexdigest(),
                           "size_bytes": len(text.encode("utf-8"))} for name, text in result_texts.items()},
    }
    return {**result_texts, "calibration-manifest.json": json_text(manifest)}, gate


def reject_redirected(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError(f"redirected output path: {path}")


def output_directory(destination, project_root, check):
    output = destination.absolute()
    if ".." in output.parts:
        raise ValueError("output must use an explicit path without parent traversal")
    for path in (*reversed(output.parents), output):
        reject_redirected(path)

    literature = (project_root / "literature").resolve()
    historical_output = (source.REPO / "examples/research/public_validation").resolve()
    if any(output.resolve().is_relative_to(root) for root in (literature, historical_output)):
        raise ValueError("output must be outside retained input and frozen public-validation directories")
    if check:
        for name in (*RESULT_FILES, "calibration-manifest.json"):
            reject_redirected(output / name)
    elif output.exists():
        raise ValueError("generation requires a fresh output directory; use --check to verify existing evidence")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, type=Path,
                        help="retained source root containing literature/")
    parser.add_argument("--code-revision", required=True, help="full frozen Git commit of executable sources")
    parser.add_argument("--archive-tool", default="tar", help="bsdtar with 7z support (default: tar)")
    parser.add_argument("--output", required=True, type=Path, help="fresh Red evidence directory (existing directory only with --check)")
    parser.add_argument("--check", action="store_true", help="compare regenerated bytes to existing output")
    args = parser.parse_args()
    try:
        output = output_directory(args.output, args.project_root, args.check)
        payloads, gate = artifacts(args.project_root, args.code_revision, args.archive_tool)
        if args.check:
            differences = [name for name, text in payloads.items()
                           if not (output / name).is_file()
                           or (output / name).read_bytes() != text.encode("utf-8")]
            if differences:
                raise ValueError(f"Red evidence differs: {', '.join(differences)}")
        else:
            output.mkdir(parents=True, exist_ok=False)
            for name, text in payloads.items():
                with (output / name).open("xb") as stream:
                    stream.write(text.encode("utf-8"))
    except (ValueError, KeyError, OSError, DecimalException, subprocess.SubprocessError) as error:
        print(f"F12414 Red assessment failed: {error}", file=sys.stderr)
        return 2
    print(f"F12414 Red {gate['disposition']} "
          f"({len(gate['failed_checks'])}/{gate['required_checks']} high-DLI checks outside tolerance)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
