"""Evaluate the admitted AGC fixed tomato dry-matter-fraction transfer."""

import argparse
import json
import math
from pathlib import Path
from statistics import fmean

from research.wave4.public_validation.agc.observations import ROOT, excel_date
from research.wave4.public_validation.custody import (
    evidence_path,
    file_identity,
    read_json,
    verified_bytes,
    write_json,
)
from research.wave4.public_validation.native_witness import verify_witness


EXAMPLE = Path("examples/research/public_validation/agc")
CONTRACT = Path("research/wave4/public_validation/contracts/agc.json")
CONTRACT_SHA256 = "19873923deed6311dc3947be6168b5c565e445676e87a89f1247b80f677bb934"
CONTRACT_SOURCE_COMMIT = "a16c0c19ba938cce0c80d88fadef0e9836ba1f07"
ADMISSION_REVIEW_COMMIT = "5a81a72aa7df67bc0be6875a2cab27d447a7cc7d"
WITNESS = Path("research/wave4/public_validation/evidence/legacy-native-witness.json")
UNIT = "percentage points"
VARIANT = "F"
SENSITIVITY_PCT = (4.7, 6.5)


def verified_prediction(receipt: dict, native_run_root: Path) -> float:
    """Recheck the native calculation on the pinned full F output."""
    private_receipt = read_json(native_run_root / "native_witness.json")
    if private_receipt["runs"][VARIANT]["bundle"] != receipt["runs"][VARIANT]["bundle"]:
        raise ValueError("the native F bundle identity differs from the committed witness")
    summary = verify_witness(native_run_root, VARIANT)
    if summary != receipt["witnesses"][VARIANT]:
        raise ValueError("the native F bundle does not reproduce the committed witness summary")
    default = summary["fruit_dry_matter_fraction"]
    if default != 0.056:
        raise ValueError("the native witness does not use the unmodified generic tomato dry-matter fraction")
    fruit = summary["first_ripe_fruit"]
    prediction = 100 * fruit["dry_mass_g"] / fruit["mass_g"]
    bounds = (summary["ripe_dmc_min_pct"], summary["ripe_dmc_max_pct"])
    if summary["ripe_fruit_frame_rows"] < 1 or not all(
        math.isclose(ratio, 100 * default, rel_tol=0, abs_tol=1e-10)
        for ratio in (prediction, *bounds)
    ):
        raise ValueError("the native F ripe fruit dry/fresh percentage is not invariant")
    return prediction


def reference_values(observations: dict, contract: dict) -> list[tuple[str, float]]:
    group = contract["roles"]["evaluation_compartment"]
    if group != "Reference" or contract["roles"]["calibration"]:
        raise ValueError("the frozen AGC comparison reserves Reference and specifies no calibration rows")
    rows = [row for row in observations["rows"] if row["compartment"] == group
            and row["values"]["dry_matter_content_pct"] is not None]
    dates = contract["dmc"]["expected_excel"]
    if [row["excel_day"] for row in rows] != dates:
        raise ValueError("the frozen Reference DMC cohort is incomplete or contains unexpected dates")
    if len(dates) != contract["dmc"]["pass_if"]["n_dates"]:
        raise ValueError("the contract date list and pass count differ")
    values = []
    for row in rows:
        observed = row["values"]["dry_matter_content_pct"]
        if (row["analysis_role"] != "reserved_reference" or row["management_group"] != group
                or row["id"] != f"{group}/{excel_date(row['excel_day'])}"
                or type(observed) not in (int, float) or not 0 < observed <= 100):
            raise ValueError(f"invalid Reference DMC observation: {row['id']}")
        values.append((row["id"], observed))
    return values


def error_metrics(prediction: float, observed: list[tuple[str, float]]) -> dict[str, float]:
    differences = [prediction - value for _, value in observed]
    return {
        "bias": fmean(differences),
        "MAE": fmean(abs(value) for value in differences),
        "RMSE": math.sqrt(fmean(value ** 2 for value in differences)),
        "maximum absolute error": max(abs(value) for value in differences),
    }


def evaluate(repo: Path, native_run_root: Path, output: Path) -> None:
    contract_path = repo / CONTRACT
    if file_identity(contract_path)["sha256"] != CONTRACT_SHA256:
        raise ValueError("the current contract differs from the independently admitted AGC contract")
    contract = read_json(contract_path)
    dmc = contract["dmc"]
    if dmc["status"] != "admit_fixed_default_transfer":
        raise ValueError("the current contract does not admit a fixed default DMC transfer score")
    data_manifest = read_json(repo / EXAMPLE / "data_manifest.json")
    if data_manifest["manifest_identity"] != file_identity(repo / EXAMPLE / "inputs.json"):
        raise ValueError("the source pins disagree with the observation manifest")
    data_pin = data_manifest["observations"]
    observations_path = evidence_path(repo / EXAMPLE, data_pin["path"])
    observations = json.loads(verified_bytes(observations_path, sha256=data_pin["sha256"],
                                            size_bytes=data_pin["size_bytes"]))
    receipt = read_json(repo / WITNESS)
    prediction = verified_prediction(receipt, native_run_root)
    observed = reference_values(observations, contract)
    primary = error_metrics(prediction, observed)
    thresholds = dmc["pass_if"]
    passed = (primary["MAE"] <= thresholds["mae_max_pp"]
              and primary["maximum absolute error"] <= thresholds["max_absolute_error_max_pp"])
    settings = [(f"Reference / fixed native F ({prediction:.1f}%)", primary)] + [
        (f"Reference / sensitivity ({prior:.1f}%)", error_metrics(prior, observed))
        for prior in SENSITIVITY_PCT
    ]
    paths = (EXAMPLE / "inputs.json", EXAMPLE / "data_manifest.json",
             observations_path.relative_to(repo), WITNESS)
    write_json(output, {
        "schema_version": 1,
        "endpoint": "agc",
        "contract": {"path": CONTRACT.as_posix(), "sha256": CONTRACT_SHA256,
                     "source_commit": CONTRACT_SOURCE_COMMIT, "review_commit": ADMISSION_REVIEW_COMMIT},
        "verdict": "pass" if passed else "fail",
        "scope": "Fixed generic tomato F whole-fruit dry-matter percentage transferred to one Axiany Reference compartment.",
        "counts": [
            {"label": "Quality summary rows", "count": observations["summary"]["n_rows"]},
            {"label": "Compartment management groups", "count": observations["summary"]["n_management_groups"]},
            {"label": "Site-seasons", "count": 1},
            {"label": "Reference DMC dates evaluated", "count": len(observed)},
            {"label": "Reference dates without DMC", "count": 2},
            {"label": "All compartments without DMC (summary rows)", "count": 12},
            {"label": "Calibration rows", "count": 0},
            {"label": "Dates with predicted mean fruit fresh weight", "count": 0},
        ],
        "metrics": [{"group": group, "name": name, "unit": UNIT, "value": value, "n": len(observed)}
                    for group, metrics in settings for name, value in metrics.items()],
        "residuals": [
            {"sample_id": sample_id, "group": "Reference", "target": "dry_matter_content_pct",
             "role": "reserved_reference", "unit": UNIT, "observed": value,
             "predicted": prediction, "residual": prediction - value}
            for sample_id, value in observed
        ],
        "findings": [
            "The witness reproduces the constant on all positive ripe fruit frame records. "
            "Its generic RX958 scenario exercises the mass conversion only.",
            f"The default transfer requires MAE ≤ {thresholds['mae_max_pp']:.1f} percentage point and "
            f"maximum absolute error ≤ {thresholds['max_absolute_error_max_pp']:.1f} percentage points. "
            "The 4.7% and 6.5% calculations reuse the six dates as fixed prior-bound sensitivity checks.",
            "The six equal-weight dates are from the same managed compartment. The quality summaries "
            "lack fruit-level counts, identities, variability and errors for constructing confidence intervals.",
            "Mean ripe fruit fresh weight remains blocked pending an Axiany profile or justified transfer, "
            "aligned crop state, realized climate and management, and identification of the harvested laboratory cohort.",
            "Eight Reference quality dates share a date with a production row. Seven have a positive class A "
            "count. Those counts and weights cover ten sampled stems and do not identify the quality sample.",
            "Brix describes total soluble solids. Flavour, acidity, juice recovery, firmness, Brix, "
            "sugar composition and full-fruit transport remain unscored.",
        ],
        "artifacts": [{"path": item.as_posix(), **file_identity(repo / item)} for item in paths],
        "reproduction": [
            "See examples/research/public_validation/agc/README.md for archive, native and score replay commands.",
            "Use the pinned F bundle bytes from the common legacy native witness and the independently admitted contract.",
        ],
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    parser.add_argument("--native-run-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        evaluate(args.repo_root.resolve(), args.native_run_root, args.out)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"AGC evaluation failed: {error}\n")


if __name__ == "__main__":
    main()
