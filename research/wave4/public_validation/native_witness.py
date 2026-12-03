"""Check legacy tomato F/B/S observation operators against accepted native output."""

import argparse
import ctypes
import hashlib
import math
import os
import shutil
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from .custody import (decode_json, evidence_path, file_identity, read_json, verified_bytes,
                      verify_bytes, verify_file, write_json)
from .manifests import MANIFESTS, verify_build


PACKAGE = Path(__file__).resolve().parent
REPO = PACKAGE.parents[2]
VARIANTS = ("F", "B", "S")
TIMEOUT_SECONDS = 90
MIN_FREE_BYTES = 256 * 1024 * 1024


def git_blob(repo, revision, path):
    result = subprocess.run(
        ["git", "-C", str(repo), "show", f"{revision}:{path}"],
        capture_output=True, timeout=15, check=False,
    )
    if result.returncode:
        raise ValueError(f"unavailable Git blob {revision}:{path}: "
                         f"{result.stderr.decode('utf-8', errors='replace').strip()}")
    return result.stdout


def _artifact(root, path):
    return {"path": path.relative_to(root).as_posix(), **file_identity(path)}


@contextmanager
def quiet_child_creation():
    """Suppress Windows native error dialogs in the child during process creation."""
    if os.name != "nt":
        yield 0
        return
    kernel = ctypes.windll.kernel32
    previous = kernel.GetErrorMode()
    kernel.SetErrorMode(previous | 0x0001 | 0x0002 | 0x8000)
    try:
        yield subprocess.CREATE_NO_WINDOW
    finally:
        kernel.SetErrorMode(previous)


def _run(command, cwd, stdout, stderr):
    start = time.perf_counter()
    with stdout.open("xb") as output, stderr.open("xb") as errors:
        with quiet_child_creation() as flags:
            child = subprocess.Popen(command, cwd=cwd, stdout=output, stderr=errors, creationflags=flags)
        with child:
            try:
                status = child.wait(timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise
    if status:
        raise ValueError(f"native status {status}: see {stderr}")
    return time.perf_counter() - start


def _verify_native_version(version, build):
    expected = {"git_hash": build["reported_git_hash"], "compiler": build["compiler"],
                "build_type": build["configuration"], "git_dirty": build["git_dirty"]}
    if any(version.get(key) != value for key, value in expected.items()):
        raise ValueError(f"native build information does not match manifest: {version}")


def _sample(day, organ):
    return {"day": day, "organ_id": organ["id"], "mass_g": organ["mass_g"],
            "dry_mass_g": organ["dry_mass_g"], "maturity": organ["maturity"],
            "radius_m": organ["radius_m"], "harvested": organ["harvested"]}


def summarize_bundle(bundle, build, variant, days):
    if (bundle["format"] != "cropsim-run-2" or bundle["last_day"] != days
            or bundle["run_spec"]["variant"] != variant
            or bundle["run_spec"]["paramset"] != "rx958_managed_reference"
            or bundle["manifest"]["variant"] != variant):
        raise ValueError(f"unexpected native witness scenario identity ({variant})")
    _verify_native_version(bundle["manifest"]["software"], build)
    records = bundle["manifest"]["used_parameters"]
    dry = records["fruit_dry_matter_fraction"]["used_si_value"]
    radius = records["fruit_radius_m"]["used_si_value"]
    mass = records["fruit_mass_g"]["used_si_value"]
    if (not all(math.isfinite(value) and value > 0 for value in (dry, radius, mass))
            or not math.isclose(dry, .056, abs_tol=1e-14)
            or not math.isclose(radius, .026, abs_tol=1e-14)
            or not math.isclose(mass, 75, abs_tol=1e-12)):
        raise ValueError(f"native fruit coefficients changed ({variant})")

    frames = bundle["frames"]
    if [frame["day"] for frame in frames] != list(range(days + 1)):
        raise ValueError(f"witness frame clock is incomplete ({variant})")
    if any(frame["crop"] != "tomato" or frame["variant"] != variant for frame in frames):
        raise ValueError(f"witness frame identity mismatch ({variant})")
    fruit = [_sample(frame["day"], organ) for frame in frames for organ in frame["organs"]
             if organ["type"] == "fruit" and not organ["removed"] and organ["mass_g"] > 0]
    ripe_rows = [row for row in fruit if row["maturity"] >= 1 - 1e-9]
    ripe = ripe_rows[0] if ripe_rows else None
    harvested = next((row for row in fruit if row["harvested"]), None)
    uncapped = [row for row in fruit if row["mass_g"] < mass]
    if not ripe or not harvested or not uncapped:
        raise ValueError(f"native witness has insufficient positive fruit support ({variant})")
    max_dm_error = max(abs(row["dry_mass_g"] - dry * row["mass_g"]) for row in fruit)
    if max_dm_error > 1e-10:
        raise ValueError(f"native dry-to-fresh mass relation differs ({variant})")
    ripe_dmc = [100 * row["dry_mass_g"] / row["mass_g"] for row in ripe_rows]
    witnesses = {
        "fruit_dry_matter_fraction": dry, "fruit_radius_m": radius, "fruit_mass_g": mass,
        "positive_fruit_frame_rows": len(fruit), "positive_uncapped_rows": len(uncapped),
        "first_ripe_fruit": ripe, "first_harvest_day": harvested["day"],
        "ripe_fruit_frame_rows": len(ripe_rows),
        "distinct_ripe_organ_ids": len({row["organ_id"] for row in ripe_rows}),
        "ripe_dmc_min_pct": min(ripe_dmc), "ripe_dmc_max_pct": max(ripe_dmc),
        "first_harvested_fruit": harvested, "max_abs_dry_mass_error_g": max_dm_error,
    }
    if variant == "S":
        max_radius_error = max(abs(row["radius_m"] - radius * math.cbrt(min(1, row["mass_g"] / mass)))
                               for row in fruit)
        if max_radius_error > 1e-10:
            raise ValueError("native S radius relation differs")
        witnesses.update(max_abs_radius_error_m=max_radius_error,
                         min_positive_fruit_mass_g=min(row["mass_g"] for row in fruit),
                         max_positive_fruit_mass_g=max(row["mass_g"] for row in fruit),
                         first_uncapped_fruit=uncapped[0])
    return witnesses


def capture(build_root, output, *, build_id="msvc"):
    build_root = Path(build_root).resolve(strict=True)
    output = Path(output).resolve()
    build = verify_build(build_root, build_id)
    recipe = read_json(MANIFESTS / "legacy-witness.json")
    if recipe["source_revision"] != build["source_revision"]:
        raise ValueError("witness and native input revisions differ")
    inputs = []
    for pin in recipe["inputs"]:
        blob = git_blob(REPO, recipe["source_revision"], pin["source_path"])
        verify_bytes(blob, sha256=pin["sha256"], size_bytes=pin["size_bytes"], label=pin["source_path"])
        inputs.append((pin, blob))

    output.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(output.parent).free < MIN_FREE_BYTES:
        raise ValueError("native witness requires 256 MiB free output capacity")
    output.mkdir()
    for pin, blob in inputs:
        path = evidence_path(output, pin["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)

    executable = evidence_path(build_root, "cropsim.exe")
    version_path = output / "version.json"
    version_errors = output / "version.stderr.txt"
    version_seconds = _run([str(executable), "version", "--json"], output, version_path, version_errors)
    version = read_json(version_path)
    _verify_native_version(version, build)
    runs = {}
    witnesses = {}
    for variant in VARIANTS:
        scenario_path = output / f"{variant}.scenario.json"
        bundle_path = output / f"{variant}.bundle.json"
        stdout = output / f"{variant}.stdout.json"
        stderr = output / f"{variant}.stderr.txt"
        write_json(scenario_path, {**recipe["scenario"], "variant": variant})
        command = [str(executable), "run", scenario_path.name, "--days",
                   str(recipe["days"]), "--out", bundle_path.name, "--threads", "1"]
        seconds = _run(command, output, stdout, stderr)
        witnesses[variant] = summarize_bundle(read_json(bundle_path), build, variant, recipe["days"])
        print(f"Native {variant} witness verified in {seconds:.3f} s", flush=True)
        runs[variant] = {"command": command, "wall_seconds": seconds,
                         "scenario": _artifact(output, scenario_path), "bundle": _artifact(output, bundle_path),
                         "stdout": _artifact(output, stdout), "stderr": _artifact(output, stderr)}

    verify_build(build_root, build_id)
    receipt = {"schema_version": 1, "purpose": "native operator parity without empirical observations",
               "build_id": build_id, "build": build, "native_version": version, "inputs": recipe["inputs"],
               "recipe_sha256": hashlib.sha256((MANIFESTS / "legacy-witness.json").read_bytes()).hexdigest(),
               "version_stdout": _artifact(output, version_path), "version_stderr": _artifact(output, version_errors),
               "version_wall_seconds": version_seconds,
               "runs": runs, "witnesses": witnesses}
    write_json(output / "native_witness.json", receipt)
    return receipt



def verify_witness(output, variant):
    """Check one saved run and recompute its summary from the native bundle."""
    output = Path(output)
    receipt = read_json(output / "native_witness.json")
    recipe_path = MANIFESTS / "legacy-witness.json"
    recipe_digest = file_identity(recipe_path)["sha256"]
    recipe = read_json(recipe_path)
    build = read_json(MANIFESTS / "builds.json")["builds"][receipt["build_id"]]
    if (variant not in VARIANTS or receipt["schema_version"] != 1
            or receipt["recipe_sha256"] != recipe_digest or receipt["build"] != build
            or receipt["inputs"] != recipe["inputs"]):
        raise ValueError("unrecognized saved native witness identity")
    records = [*recipe["inputs"], receipt["version_stderr"]]
    records.extend(receipt["runs"][variant][key] for key in ("stdout", "stderr"))
    for record in records:
        verify_file(evidence_path(output, record["path"]), sha256=record["sha256"],
                    size_bytes=record["size_bytes"])

    def read_record(record):
        return decode_json(verified_bytes(evidence_path(output, record["path"]),
                                          sha256=record["sha256"], size_bytes=record["size_bytes"]))

    scenario = read_record(receipt["runs"][variant]["scenario"])
    if scenario != {**recipe["scenario"], "variant": variant}:
        raise ValueError(f"saved native scenario differs from witness recipe ({variant})")
    version = read_record(receipt["version_stdout"])
    _verify_native_version(version, build)
    if version != receipt["native_version"]:
        raise ValueError("native version record differs from receipt")
    bundle = read_record(receipt["runs"][variant]["bundle"])
    for key in ("paramset", "scenario", "environment"):
        if bundle["run_spec"][key] != scenario[key]:
            raise ValueError(f"native bundle does not retain the witness scenario {key}")
    if bundle["manifest"]["seed"] != scenario["seed"]:
        raise ValueError("native bundle does not retain the witness seed")
    summary = summarize_bundle(bundle, build, variant, recipe["days"])
    if summary != receipt["witnesses"][variant]:
        raise ValueError(f"saved native witness summary differs from its bundle ({variant})")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-id", choices=("msvc", "clang"), default="msvc")
    parser.add_argument("--build-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        capture(args.build_root, args.out, build_id=args.build_id)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Native witness error: {error}\n")


if __name__ == "__main__":
    main()
