"""Reproduce the v1 offline Axiany Reference laboratory DMC summary."""

import argparse
import csv
import hashlib
import subprocess
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from statistics import median

from research.wave4.public_validation.agc.observations import (
    COMPARTMENTS, QUALITY_DATES, QUALITY_HEADER, excel_date, table_rows,
)
from research.wave4.public_validation.custody import (
    REVISION, decode_json, verified_bytes, verify_bytes, write_json,
)
from research.wave4.public_validation.native_witness import git_blob, quiet_child_creation


ROOT = Path(__file__).resolve().parents[4]
ENDPOINT = "agc_reference_fruit_dmc"
MEMBER = "Reference/TomQuality.csv"
MERGED_HEADER = "Weight\tDMC_fruit"
DMC_FIELD = 8
CONTRACT = {
    "path": "research/wave4/model_correction/contracts/endpoints-v1.json",
    "revision": "8278e9da4caadf89fe118a058cbb890250c021ef",
    "size_bytes": 24544,
    "sha256": "487bb747a3e784ca3e5d8d52d0cee218df951b0b6d7b17842d29b1b1f6ef2711",
}
EXPOSURE = {
    "path": "research/wave4/model_correction/contracts/exposure-v1.json",
    "revision": "6ebe4f21470c215f928dbd5b2b2b70553876df88",
    "size_bytes": 61411,
    "sha256": "87ad0e8e6dff0389d55b470ac754783fbea21be22b3fca9c03502b6bb13b7068",
}
INPUTS = {
    "path": "examples/research/public_validation/agc/inputs.json",
    "size_bytes": 2560,
    "sha256": "5799eece1061943195fe92f4e9247e9fd324c234801cf4cc6834584482995413",
}
CODE_PATHS = (
    Path(__file__).resolve().relative_to(ROOT).as_posix(),
    "research/wave4/public_validation/agc/observations.py",
    "research/wave4/public_validation/custody.py",
    "research/wave4/public_validation/native_witness.py",
    "research/wave4/public_validation/manifests.py",
)
REVIEW_REVISIONS = {
    "high": "8a1b09142e440faba029737ace24309932587722",
    "medium": "7b2cfb3bc2074aca351a7d991fa9aa5d97741b92",
}
ADMISSION_BASE = "cee5b557b95cbaffda1574ee8bebd9ec4a0a3564"
ADJACENT_PAIRS = ((43908, 43922), (43936, 43950), (43964, 43980))
BASELINES = {
    "baseline_5_6": Decimal("5.6"),
    "baseline_4_7": Decimal("4.7"),
    "baseline_6_5": Decimal("6.5"),
}


def identity(pin):
    return {"size_bytes": pin["size_bytes"], "sha256": pin["sha256"]}


def checked_json(pin):
    return decode_json(verified_bytes(ROOT / pin["path"], **identity(pin)))


def code_identity(revision):
    if not REVISION.fullmatch(revision):
        raise ValueError("use a full lowercase Git commit ID for --code-revision")
    resolved = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", f"{revision}^{{commit}}"],
        check=True, capture_output=True, timeout=15,
    ).stdout.decode("ascii").strip()
    if resolved != revision:
        raise ValueError("--code-revision must identify a Git commit")
    files = []
    for path in CODE_PATHS:
        blob = git_blob(ROOT, revision, path)
        pin = {"size_bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()}
        verified_bytes(ROOT / path, **pin)
        files.append({"path": path, **pin})
    return {"revision": revision, "files": files}


def read_member(archive, archive_pin, member_pin, seven_zip):
    data = verified_bytes(archive, **identity(archive_pin))
    if hashlib.md5(data, usedforsecurity=False).hexdigest() != archive_pin["publisher_md5"]:
        raise ValueError("archive disagrees with publisher MD5")
    with tempfile.TemporaryDirectory(prefix="cropsim-agc-fit-") as directory:
        snapshot = Path(directory) / archive_pin["path"]
        snapshot.write_bytes(data)
        with quiet_child_creation() as flags:
            result = subprocess.run(
                [seven_zip, "x", "-so", "-spd", "--", str(snapshot), member_pin["path"]],
                stdin=subprocess.DEVNULL, capture_output=True, creationflags=flags,
                check=True, timeout=30,
            )
    return verify_bytes(result.stdout, **identity(member_pin), label=member_pin["path"])


def parse_reference(raw, fit_dates):
    """Validate all eight date locators and retain only the DMC field."""
    header = QUALITY_HEADER[:-2] + (MERGED_HEADER,)
    rows = table_rows(raw, header, MEMBER, row_fields=len(QUALITY_HEADER))
    if tuple(cells[0] for _, cells in rows) != tuple(map(str, QUALITY_DATES)):
        raise ValueError(f"{MEMBER}: quality dates differ from the frozen source series")
    if fit_dates != QUALITY_DATES[2:]:
        raise ValueError("fit dates differ from the six complete Reference dates")
    observations = []
    missing = []
    for (source_line, cells), day in zip(rows, QUALITY_DATES, strict=True):
        field = cells[DMC_FIELD - 1]
        row = {
            "excel_day": day,
            "observed_on": excel_date(day),
            "compartment": "Reference",
            "source_member": MEMBER,
            "source_line": source_line,
            "source_field_one_based": DMC_FIELD,
            "source_field_name": "DMC_fruit",
            "source_token": field,
        }
        if day not in fit_dates:
            if field.casefold() != "nan":
                raise ValueError(f"{MEMBER}:{source_line}: expected missing DMC")
            missing.append({**row, "reason": "missing laboratory DMC"})
            continue
        try:
            value = Decimal(field)
        except InvalidOperation as error:
            raise ValueError(f"{MEMBER}:{source_line}: invalid DMC") from error
        if not value.is_finite() or not 0 < value <= 100:
            raise ValueError(f"{MEMBER}:{source_line}: DMC must satisfy 0 < pct <= 100")
        observations.append((row, value))
    return observations, missing


def record_split(split_id, train_dates, score_dates, values, fixed_pct=None):
    fitted_pct = median(values[day] for day in train_dates) if fixed_pct is None else fixed_pct
    split = {
        "split_id": split_id,
        "fit_excel_days": train_dates,
        "score_excel_days": score_dates,
        "prediction_pct_fw": float(fitted_pct),
        "origin": "equal-date median" if fixed_pct is None else "fixed historical baseline",
    }
    return split, {day: (split_id, fitted_pct) for day in score_dates}


def assess(observations, gate):
    values = {row["excel_day"]: value for row, value in observations}
    fit_dates = tuple(values)
    if fit_dates != QUALITY_DATES[2:] or len(observations) != gate["required_dates"]:
        raise ValueError("assessment requires six unique Reference dates in source order")
    designs = {
        "all_date_fit": ((),),
        "leave_one_date_out": tuple((day,) for day in fit_dates),
        "adjacent_pair_deletion": ADJACENT_PAIRS,
        **{assessment_id: ((),) for assessment_id in BASELINES},
    }
    assessments = {}
    scores = {}
    residuals = []
    for assessment_id, deletions in designs.items():
        predictions = {}
        splits = []
        fixed_pct = BASELINES.get(assessment_id)
        for index, deleted in enumerate(deletions, start=1):
            train = tuple(day for day in fit_dates if day not in deleted) if fixed_pct is None else ()
            scored = deleted or fit_dates
            split, prediction = record_split(f"{assessment_id}/{index}", train, scored, values, fixed_pct)
            splits.append(split)
            predictions.update(prediction)
        errors = []
        for row, value in observations:
            split_id, prediction_pct = predictions[row["excel_day"]]
            error = prediction_pct - value
            errors.append(error)
            residuals.append({
                **row, "assessment_id": assessment_id, "split_id": split_id,
                "observed_pct_fw": float(value), "predicted_pct_fw": float(prediction_pct),
                "residual_pp": float(error), "date_weight": 1,
            })
        n_dates = len(errors)
        mae = sum(map(abs, errors)) / n_dates
        max_abs = max(map(abs, errors))
        assessments[assessment_id] = {"splits": splits}
        scores[assessment_id] = {
            "n_dates": n_dates, "n_crops": 1,
            "bias_pp": float(sum(errors) / n_dates),
            "mae_pp": float(mae),
            "rmse_pp": float((sum(error ** 2 for error in errors) / n_dates).sqrt()),
            "max_absolute_error_pp": float(max_abs),
            "passes_thresholds": bool(
                n_dates == gate["required_dates"]
                and mae <= Decimal(str(gate["max_mae_pp"]))
                and max_abs <= Decimal(str(gate["max_absolute_error_pp"]))
            ),
        }
    return assessments, scores, residuals


def deletion_range(assessments, assessment_ids):
    parameters = [split["prediction_pct_fw"] for name in assessment_ids
                  for split in assessments[name]["splits"]]
    return {"min_pct_fw": min(parameters), "max_pct_fw": max(parameters)}


def run(archive, seven_zip, revision, output):
    code = code_identity(revision)
    contract = checked_json(CONTRACT)
    endpoint = next(entry for entry in contract["endpoints"] if entry["id"] == ENDPOINT)
    exposure = checked_json(EXPOSURE)
    cohort = next(row for row in exposure["cohort_register"]["agc_axiany"]["compartments"]
                  if row["compartment"] == "Reference")
    inputs = checked_json(INPUTS)
    archive_pin = inputs["archive"]
    member_pin = inputs["quality_tables"]["Reference"]
    raw = read_member(archive, archive_pin, member_pin, seven_zip)
    observations, missing = parse_reference(raw, tuple(endpoint["dates_excel"]))
    gate = endpoint["gate"]
    assessments, scores, residuals = assess(observations, gate)
    passes = all(scores[key]["passes_thresholds"] for key in gate["apply_to"])
    blocked_passes = scores["adjacent_pair_deletion"]["passes_thresholds"]
    blocked_gate = scores["all_date_fit"]["passes_thresholds"] and blocked_passes
    deletion_ids = ("leave_one_date_out", "adjacent_pair_deletion")
    result = {
        "schema_version": 1,
        "endpoint_id": ENDPOINT,
        "candidate_id": endpoint["candidate"]["id"],
        "disposition": "offline_within_crop_adequate" if passes else "offline_within_crop_inadequate",
        "native_admission": False,
        "native_hold": endpoint["native_candidate"],
        "prospective_eligible": cohort["prospective_eligible"],
        "assessment_scope": endpoint["assessment"],
        "domain": endpoint["domain"],
        "identifiability": endpoint["identifiability"],
        "source": {
            "dataset": inputs["dataset"], "dataset_version": inputs["dataset_version"],
            "doi": inputs["doi"], "record_url": inputs["record_url"], "license": inputs["license"],
            "archive": archive_pin, "reference_member": member_pin, "input_manifest": INPUTS,
            "data_dictionary": inputs["readme"], "merged_header_field": MERGED_HEADER,
            "cultivar": "Axiany", "rootstock": "Maxifort", "cohort": cohort,
            "n_reference_crops": 1, "assay": endpoint["assay"],
            "uncertainty": exposure["cohort_register"]["agc_axiany"]["observation_unit"],
            "grade": None, "ripeness_subclass": None, "sample_count": None,
            "sample_weights": None, "drying_procedure": None,
        },
        "exclusions": {
            "missing_reference_dates": missing,
            "other_compartments": [group for group in COMPARTMENTS if group != "Reference"],
            "other_quality_fields": list(QUALITY_HEADER[1:-1]),
            "other_sources": [
                "Production.csv and registered harvest counts and grades",
                "CropParameters.csv and other management and forcing records",
                "Published aggregate DMC, modeled yield and computed dry yield",
            ],
        },
        "calibration_manifest": {
            "code": code, "admitted_base_revision": ADMISSION_BASE,
            "contract": CONTRACT, "exposure_register": EXPOSURE,
            "pre_fit_review_revisions": REVIEW_REVISIONS,
            "candidate": endpoint["candidate"], "assessments": assessments,
            "deletion_parameter_ranges": {
                **{name: deletion_range(assessments, (name,)) for name in deletion_ids},
                "all_deletions": deletion_range(assessments, deletion_ids),
            },
        },
        "gate": {
            **gate, "passes": passes,
            "passes_with_adjacent_pair_deletion_substituted": blocked_gate,
            "adjacent_pair_deletion_changes_disposition": blocked_gate != passes,
        },
        "units": {"dmc": "percent of fresh weight", "errors": "percentage points"},
        "residual_definition": "prediction minus observation",
        "scores": scores,
        "residuals": residuals,
    }
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "result.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--seven-zip", default="7z")
    parser.add_argument("--code-revision", required=True)
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    args = parser.parse_args()
    try:
        run(args.archive, args.seven_zip, args.code_revision, args.out)
    except subprocess.CalledProcessError as error:
        diagnostic = (error.stderr or error.stdout or b"").decode("utf-8", errors="replace").strip()
        parser.exit(2, f"AGC assessment failed (child exit {error.returncode}): {diagnostic}\n")
    except (OSError, ValueError, csv.Error, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"AGC assessment failed: {error}\n")


if __name__ == "__main__":
    main()
