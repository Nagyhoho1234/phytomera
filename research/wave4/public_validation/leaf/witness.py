"""Check or reproduce the bounded native leaf area witness."""

import argparse
import ctypes
import math
import statistics
import subprocess
from pathlib import Path

from research.wave4.public_validation.custody import file_identity, read_json, verify_file
from research.wave4.public_validation.manifests import MANIFESTS, verify_build


PACKAGE = Path(__file__).resolve().parent
REPO = PACKAGE.parents[3]
EXAMPLES = REPO / "examples/research/public_validation/leaf"
SCENARIO = EXAMPLES / "native_sla_witness.json"
SCENARIO_SHA256 = "08a099eda41e07cf42fe977fb5beedc80e31ca168e4135d6674d76425232c3a4"
SCENARIO_BYTES = 1867
STDOUT_SHA256 = "dac002a97d7b2369f547d81dec0a8dee6ff557a61fa7368ca1fb10c7d70f4901"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
RUNS = {
    "msvc": (68646, "3caf6803da1dbde469360033c8b357b70b8ff4920921f3439894dd66700b1d5a"),
    "clang": (68644, "455310afc702952249469e2c96da9220f8ed4f28db5729e44c22ca74b0782aeb"),
}
FOLIAGE = {"leaf", "cotyledon"}


def summarize_bundle(bundle, build, scenario, operator):
    if (bundle["format"] != "cropsim-w4-plant-run-1"
            or bundle["scenario"] != scenario
            or bundle["committed_day"] != 1
            or [item["day"] for item in bundle["snapshots"]] != [0, 1]
            or bundle["closing_state"] != bundle["snapshots"][-1]
            or len(bundle["daily_hashes"]) != 2):
        raise ValueError("native witness has unexpected scenario or snapshot identity")
    implementation = bundle["implementation"]
    native_build = implementation["build"]
    expected = {
        "git_hash": build["reported_git_hash"],
        "git_dirty": build["git_dirty"],
        "compiler": build["compiler"],
        "build_type": build["configuration"],
    }
    if any(native_build.get(field) != value for field, value in expected.items()):
        raise ValueError("standalone native build identity mismatch")
    params = implementation["resolved_parameters"]
    reference = operator["reference_area_m2_per_mg"]
    if (scenario["model_profile"] != {"id": operator["profile"], "version": operator["version"]}
            or scenario["parameter_set"] != operator["parameter_set"]
            or implementation["profile_revision"] != operator["version"]
            or not math.isclose(params["intrinsic_sla_mm2_per_mg"] * 1e-6, reference, rel_tol=1e-14)):
        raise ValueError("unexpected native profile or resolved area coefficient")

    records = []
    ratios = []
    positive_masses = set()
    nonfoliar = 0
    zero_foliage = 0
    for snapshot in bundle["snapshots"]:
        for organ in snapshot["organs"]:
            mass, area = organ["structural_dm_mg"], organ["intrinsic_lamina_area_m2"]
            if not all(math.isfinite(value) and value >= 0 for value in (mass, area)):
                raise ValueError(f"invalid native mass or area for organ {organ['id']}")
            row = {
                "dat": snapshot["day"], "organ_id": organ["id"], "organ_kind": organ["kind"],
                "attached": organ["attached"], "structural_dm_mg": mass, "intrinsic_lamina_area_m2": area,
            }
            if organ["kind"] in FOLIAGE and organ["attached"] and mass > 0:
                ratio = area / mass
                if not math.isclose(ratio, reference, rel_tol=1e-14):
                    raise ValueError(f"native area ratio mismatch for organ {organ['id']}")
                positive_masses.add(mass)
                ratios.append(ratio)
                row["area_per_structural_mass_m2_per_mg"] = ratio
            else:
                if area != 0:
                    raise ValueError(f"expected zero native area for organ {organ['id']}")
                nonfoliar += organ["kind"] not in FOLIAGE
                zero_foliage += organ["kind"] in FOLIAGE and mass == 0
            records.append(row)

    if len(positive_masses) < 2 or not nonfoliar or {row["dat"] for row in records if
            "area_per_structural_mass_m2_per_mg" in row and row["organ_kind"] == "leaf"} != {0, 1}:
        raise ValueError("native witness needs distinct positive leaf masses on both DATs and zero nonfoliar area")
    return {
        "per_organ": records,
        "positive_foliage_records": len(ratios),
        "distinct_positive_foliage_masses": len(positive_masses),
        "nonfoliar_zero_area_records": nonfoliar,
        "zero_stock_foliage_records": zero_foliage,
        "recovered_sla_m2_per_mg": statistics.median(ratios),
        "maximum_sla_deviation_m2_per_mg": max(abs(ratio - reference) for ratio in ratios),
    }


def check_native(output, build_roots, operator):
    verify_file(SCENARIO, sha256=SCENARIO_SHA256, size_bytes=SCENARIO_BYTES)
    scenario = read_json(SCENARIO)
    runs = {}
    biological_hashes = None
    for name, (size, sha) in RUNS.items():
        build = verify_build(build_roots[name], name)
        bundle_path = output / f"{name}.csrun"
        stdout = output / f"{name}.stdout.json"
        stderr = output / f"{name}.stderr.txt"
        verify_file(bundle_path, sha256=sha, size_bytes=size)
        verify_file(stdout, sha256=STDOUT_SHA256, size_bytes=8297)
        verify_file(stderr, sha256=EMPTY_SHA256, size_bytes=0)
        bundle = read_json(bundle_path)
        data = summarize_bundle(bundle, build, scenario, operator)
        if biological_hashes is not None and (
            biological_hashes != bundle["daily_hashes"]
            or data != runs["msvc"]["organ_readback"]
        ):
            raise ValueError("MSVC and clang DAT hashes or leaf readbacks differ")
        biological_hashes = bundle["daily_hashes"]
        runs[name] = {
            "build": build,
            "embedded_build": bundle["implementation"]["build"],
            "bundle": {"filename": bundle_path.name, **file_identity(bundle_path)},
            "stdout": {"filename": stdout.name, **file_identity(stdout)},
            "stderr": {"filename": stderr.name, **file_identity(stderr)},
            "organ_readback": data,
        }
    return {
        "schema_version": 1,
        "purpose": "DAT0 / DAT1 synthetic component witness",
        "scenario": {"path": SCENARIO.relative_to(REPO).as_posix(), **file_identity(SCENARIO)},
        "matching_biology_hashes": biological_hashes,
        "toolchain_match": True,
        "runs": runs,
    }


def capture(output, build_roots):
    """Run the two pinned native executables serially, with private logs."""
    verify_file(SCENARIO, sha256=SCENARIO_SHA256, size_bytes=SCENARIO_BYTES)
    output.mkdir(parents=True)
    windows = hasattr(subprocess, "CREATE_NO_WINDOW")
    previous_mode = ctypes.windll.kernel32.GetErrorMode() if windows else None
    if windows:
        ctypes.windll.kernel32.SetErrorMode(previous_mode | 0x0001 | 0x0002 | 0x8000)
    try:
        for name, build_root in build_roots.items():
            verify_build(build_root, name)
            command = [
                str(build_root.resolve() / "cropsim.exe"), "run", str(SCENARIO), "--days", "1",
                "--hash-every-day", "--out", str(output.resolve() / f"{name}.csrun"),
            ]
            with (output / f"{name}.stdout.json").open("xb") as stdout, (output / f"{name}.stderr.txt").open("xb") as stderr:
                subprocess.run(command, stdout=stdout, stderr=stderr, timeout=30, check=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            verify_build(build_root, name)
    finally:
        if windows:
            ctypes.windll.kernel32.SetErrorMode(previous_mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--msvc-root", type=Path, required=True)
    parser.add_argument("--clang-root", type=Path, required=True)
    args = parser.parse_args()
    roots = {"msvc": args.msvc_root, "clang": args.clang_root}
    capture(args.out, roots)
    operator = read_json(MANIFESTS.parent / "contracts/leaf.json")["operator"]
    check_native(args.out, roots, operator)


if __name__ == "__main__":
    main()
