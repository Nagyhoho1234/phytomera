"""Run or reread native fruit-slot cases after the dwarf admission is accepted."""

import argparse
import json
import math
import subprocess
from pathlib import Path

from research.wave4.public_validation import custody, manifests
from research.wave4.public_validation.native_witness import quiet_child_creation
from research.wave4.public_validation.dwarf import extract as source


def run_logged(command, out, stem):
    stdout = out / f"{stem}.stdout.json"
    stderr = out / f"{stem}.stderr.txt"
    with stdout.open("xb") as output, stderr.open("xb") as errors:
        with quiet_child_creation() as flags:
            child = subprocess.Popen(command, cwd=out, stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                                     creationflags=flags)
        with child:
            try:
                status = child.wait(timeout=90)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
        if status:
            raise subprocess.CalledProcessError(status, command)
    return [stdout, stderr]


def require_build(document, build):
    actual = (document["git_hash"], document["git_dirty"], document["compiler"], document["build_type"])
    expected = (build["reported_git_hash"], build["git_dirty"], build["compiler"], build["configuration"])
    if actual != expected:
        raise ValueError(f"Native version differs from accepted build: {actual}")


def read_slots(bundle, scenario, days, build):
    if bundle["format"] != "cropsim-w4-plant-run-1" or bundle["committed_day"] != days:
        raise ValueError("Native bundle format or committed horizon differs")
    require_build(bundle["implementation"]["build"], build)
    for field in ("format", "model_profile", "parameter_set", "initial", "days"):
        if bundle["scenario"][field] != scenario[field]:
            raise ValueError(f"Native bundle scenario differs in {field}")
    if bundle["closing_state"] != bundle["snapshots"][-1]:
        raise ValueError("Native bundle closing state differs from final snapshot")
    if len(bundle["snapshots"]) != days + 1 or len(bundle["daily_hashes"]) != days + 1:
        raise ValueError("Incomplete native snapshot/hash series")
    timeline = []
    issued = set()
    for day, snapshot in enumerate(bundle["snapshots"]):
        if snapshot["day"] != day or (day == 0 and snapshot["plant_age_degree_days"] != 390):
            raise ValueError(f"Native snapshot clock differs at DAT {day}")
        identities = {(organ["parent_id"], organ["slot"]) for organ in snapshot["organs"] if organ["kind"] == "fruit"}
        nested_count = sum(truss["issued_fruit_slots"] for truss in snapshot["trusses"])
        if len(identities) != nested_count or not issued <= identities:
            raise ValueError(f"Native issued slots inconsistent at DAT {day}")
        issued = identities
        timeline.append({"day": day, "issued_fruit_slots": nested_count,
                         "plant_age_degree_days": snapshot["plant_age_degree_days"]})
    return timeline


def read_foliage_witness(bundle):
    coefficient = bundle["implementation"]["resolved_parameters"]["intrinsic_sla_mm2_per_mg"] * 10
    error, min_blade_share = 0.0, 1.0
    positive = 0
    for snapshot in bundle["snapshots"]:
        for organ in snapshot["organs"]:
            mass = organ["structural_dm_mg"]
            if organ["kind"] not in ("cotyledon", "leaf") or not organ["attached"] or mass <= 0:
                continue
            inferred = organ["intrinsic_lamina_area_m2"] * 10**7 / mass
            blade_fraction = organ["leaf_tissues"]["blade_dm_mg"] / mass
            min_blade_share = min(min_blade_share, blade_fraction)
            error = max(error, abs(inferred - coefficient))
            positive += 1
    if positive == 0 or error > 1e-10 or not math.isclose(min_blade_share, 0.75, rel_tol=0, abs_tol=1e-12):
        raise ValueError("Positive native foliage witnesses do not support the stated area and blade conventions")
    return {"area_cm2_per_g": coefficient, "min_blade_share": min_blade_share,
            "max_abs_coefficient_readback_error_cm2_per_g": error, "positive_foliage_frame_rows": positive}


def file_record(path):
    return {"path": path.name, **custody.file_identity(path)}


def verified_document(path, spec):
    return json.loads(source.checked(path.read_bytes(), spec, str(path)))


def scenarios_at(directory):
    frozen = json.loads((source.EXAMPLES / "scenario_manifest.json").read_text(encoding="utf-8"))
    if json.loads((directory / "scenario_manifest.json").read_text(encoding="utf-8")) != frozen:
        raise ValueError("Prepared scenario manifest differs from repository freeze")
    for case in frozen["cases"]:
        member = directory / case["scenario"]
        yield case, member, verified_document(member, case)


def run_cases(scenarios, build_root, out, review_commit):
    build = manifests.verify_build(build_root, "msvc")
    executable = str((build_root / "cropsim.exe").resolve())
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    version_paths = run_logged([executable, "version", "--json"], out, "version")
    version = json.loads(version_paths[0].read_text(encoding="utf-8"))
    require_build(version, build)
    runs = {}
    for case, member, scenario in scenarios_at(scenarios):
        name = case["case_id"]
        # Feed the exact bytes that are pinned and independently revalidated in the receipt.
        copied = out / member.name
        copied.write_bytes(source.checked(member.read_bytes(), case, str(member)))
        output = out / f"{name}.csrun"
        command = [executable, "run", copied.name, "--days", str(case["days"]),
                   "--hash-every-day", "--out", output.name]
        logs = run_logged(command, out, name)
        bundle = json.loads(output.read_text(encoding="utf-8"))
        read_slots(bundle, scenario, case["days"], build)
        runs[name] = {"command": command, "scenario": file_record(copied), "bundle": file_record(output),
                      "logs": [file_record(path) for path in logs]}
    source.write_json(out / "thermal_receipt.json", {"schema_version": 1, "build": build, "native_version": version,
                                                     "version_logs": [file_record(path) for path in version_paths],
                                                     "review_commit": review_commit, "runs": runs})


def verify_receipt(out, scenarios, review_commit):
    receipt = json.loads((out / "thermal_receipt.json").read_text(encoding="utf-8"))
    build_manifest = json.loads((manifests.MANIFESTS / "builds.json").read_text(encoding="utf-8"))
    build = build_manifest["builds"]["msvc"]
    if receipt["build"] != build or receipt["review_commit"] != review_commit:
        raise ValueError("Thermal receipt does not identify accepted build and contract review")
    require_build(receipt["native_version"], build)
    for record in receipt["version_logs"]:
        source.checked(custody.evidence_path(out, record["path"]).read_bytes(), record, record["path"])
    series = {}
    foliage = None
    cases = list(scenarios_at(scenarios))
    if receipt["runs"].keys() != {case["case_id"] for case, _, _ in cases}:
        raise ValueError("Thermal receipt case inventory differs from frozen scenario set")
    for case, _, scenario in cases:
        name = case["case_id"]
        run = receipt["runs"][name]
        copied = verified_document(out / case["scenario"], case)
        if copied != scenario or run["scenario"] != file_record(out / case["scenario"]):
            raise ValueError(f"Thermal receipt source scenario differs for {name}")
        bundle = verified_document(out / f"{name}.csrun", run["bundle"])
        series[name] = read_slots(bundle, scenario, case["days"], build)
        for record in run["logs"]:
            source.checked(custody.evidence_path(out, record["path"]).read_bytes(), record, record["path"])
        if name == "trial-2a-nominal-light-parity":
            foliage = read_foliage_witness(bundle)
    if series["trial-2a-thermal"] != series["trial-2a-nominal-light-parity"]:
        raise ValueError("Native light parity failed for trial 2a")
    return series, foliage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", type=Path, required=True)
    parser.add_argument("--build-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--review-commit", required=True, help="Independent review commit accepting the dwarf contract")
    args = parser.parse_args()
    if not custody.REVISION.fullmatch(args.review_commit):
        parser.error("--review-commit must be a full Git commit hash")
    subprocess.run(["git", "-C", str(source.ROOT), "cat-file", "-e", f"{args.review_commit}^{{commit}}"], check=True)
    run_cases(args.scenarios, args.build_root, args.out, args.review_commit)
    verify_receipt(args.out, args.scenarios, args.review_commit)


if __name__ == "__main__":
    main()
