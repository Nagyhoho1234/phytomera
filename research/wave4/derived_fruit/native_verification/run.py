"""Run registered native derived-fruit parity and publish exact-build receipts."""

from __future__ import annotations

import argparse
from hashlib import file_digest, sha256
from pathlib import Path
import platform
import re

from ..verification.checks import compare_rows
from ..verification.run import ROOT, git, pins, tracked, write_bundle
from .parity import SCHEMA, canonical_json, run_suite

FROZEN = "5f0646a15581b8eef928852712d9427682b85fd4"
FROZEN_ROOT = "examples/research/derived_fruit/reference_evidence"
NATIVE_FILES = ("CMakeLists.txt", "core/CMakeLists.txt", "cli/CMakeLists.txt", "cli/src/main.cpp",
                "tests/CMakeLists.txt", "CMakePresets.json", "cmake/Version.cmake", "cmake/version.hpp.in",
                "vcpkg.json", "vcpkg-configuration.json")


def binary_hash(path):
    with path.open("rb") as content:
        return file_digest(content, "sha256").hexdigest()


def frozen_inputs():
    freeze_paths = [f"{FROZEN_ROOT}/{file}.json" for file in ("manifest", "trajectories", "verification")]
    sources = pins(FROZEN, freeze_paths)
    root = ROOT / FROZEN_ROOT
    manifest = canonical_json((root / "manifest.json").read_bytes())
    for filename, hash_value in manifest["outputs"].items():
        if binary_hash(root / filename) != hash_value:
            raise ValueError(f"Reference evidence payload differs from its manifest: {filename}")
    frozen_sources = {name: pins(details["revision"], details["sha256"])
                      for name, details in manifest["input_pins"].items()}
    if frozen_sources != manifest["input_pins"]:
        raise ValueError("Reference evidence input hashes differ from its frozen manifest")
    return canonical_json((root / "trajectories.json").read_bytes()), (
        canonical_json((root / "verification.json").read_bytes())), {"frozen_bundle": sources, **frozen_sources}


def read_build_record(path):
    data = path.read_bytes()
    record = canonical_json(data)
    required = {"id", "executable", "source_revision", "compiler", "configuration"}
    if required - record.keys() or not re.fullmatch(r"[A-Za-z0-9_-]+", record["id"]):
        raise ValueError(f"Incomplete build record: {path}")
    revision = record["source_revision"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError(f"Build record must pin the full source revision: {path}")
    executable = Path(record["executable"]).resolve(strict=True)
    actual_sha = binary_hash(executable)
    if record.get("binary_sha256", actual_sha) != actual_sha:
        raise ValueError(f"Build record names different executable bytes: {executable}")
    return record | {"executable": str(executable), "build_record_sha256": sha256(data).hexdigest(),
                     "binary_sha256": actual_sha}


def source_pin(revision):
    all_files = git("ls-tree", "-r", "--name-only", revision).decode().splitlines()
    native_modules = [name for name in all_files if name.startswith(("core/", "cli/"))
                      and ("/derived_fruit" in name or name.startswith("cli/src/cmd_derived_fruit"))]
    paths = sorted(set(NATIVE_FILES) | set(native_modules))
    if not native_modules:
        raise ValueError(f"No native derived-fruit modules at {revision}")
    return {"revision": revision, "sha256": {name: sha256(git("show", f"{revision}:{name}")).hexdigest()
                                           for name in paths}}


def confirm_build(record, version):
    git_hash = version["git_hash"]
    match = re.search(r"(?:^|-g)([0-9a-f]{12,40})$", git_hash)
    same = bool(match and record["source_revision"].startswith(match[1]))
    if not same or version.get("git_dirty"):
        raise ValueError(f"Native version does not match the clean build record source: {version}")
    if version["compiler"] != record["compiler"] or version["build_type"] != record["configuration"]:
        raise ValueError(f"Native version differs from its declared build toolchain: {version}")


def compiler_comparison(trajectories):
    results = []
    labels = list(trajectories)
    for i, label in enumerate(labels):
        baseline = trajectories[label]
        for other in labels[i + 1:]:
            candidate = trajectories[other]
            cases = {}
            for name in sorted(set(baseline) - {"sealed_oxidation_enlarged_boundary"}):
                first, second = baseline[name], candidate[name]
                assert first["status"] == second["status"]
                matches = compare_rows(second["rows"], first["rows"])
                cases[name] = {"rows_checked": len(first["rows"]), "maximum_errors": matches,
                               "identical_parsed_rows": first["rows"] == second["rows"]}
            results.append({"builds": [label, other], "cases": cases,
                            "comparisons": len(cases), "rows_checked": sum(c["rows_checked"] for c in cases.values())})
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--build-record", action="append", type=Path, default=[])
    parser.add_argument("--harness-revision")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.repository.resolve() != ROOT.resolve():
        parser.error("The harness must run with its own repository root")
    if bool(args.output) != bool(args.build_record) or bool(args.output) != bool(args.harness_revision):
        parser.error("Evidence output requires --output, --harness-revision, and --build-record together")
    reference, reference_checks, input_pins = frozen_inputs()
    if not args.output:
        _, verification = run_suite(args.executable, reference, reference_checks)
        print(f"Audited {len(verification['cases'])} native trajectories in {verification['cli_processes']} CLI invocations")
        return

    build_records = [read_build_record(path) for path in args.build_record]
    if (str(args.executable.resolve(strict=True)) not in {record["executable"] for record in build_records}
            or len({record["id"] for record in build_records}) != len(build_records)):
        parser.error("The primary executable must have a unique build record")
    harness_paths = ["tests/capi/derived_fruit_cli.py", *tracked(
        args.harness_revision, "research/wave4/derived_fruit/native_verification")]
    input_pins["native_harness"] = pins(args.harness_revision, harness_paths)
    builds, trajectories, verification = {}, {}, {}
    for record in build_records:
        label = record["id"]
        executable = Path(record["executable"])
        traces, audit = run_suite(executable, reference, reference_checks)
        confirm_build(record, audit["native_version"])
        assert binary_hash(executable) == record["binary_sha256"]
        builds[label] = record | {"source": source_pin(record["source_revision"]),
                                  "observed_version": audit["native_version"]}
        trajectories[label], verification[label] = traces, audit
        print(f"{label}: {len(audit['cases'])} native trajectories passed in {audit['cli_processes']} CLI invocations")
    checks = {"builds": verification, "compiler_parity": compiler_comparison(trajectories)}
    manifest = {"contract": SCHEMA, "schema": "derived-fruit-native-verification/1", "builds": builds,
                "environment": {"python": platform.python_version(), "platform": platform.platform()},
                "input_pins": input_pins, "outputs": {}}
    write_bundle(args.output, manifest, trajectories, checks)
    print(f"Published {args.output}")
