"""Check the native prescribed-architecture CLI against frozen W4-86 evidence."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
FIXTURE_REL = Path("examples/research/development_topology")
RESULT_REL = FIXTURE_REL / "results" / "native"
SOURCE_CHECKER = Path("research/wave4/development_topology/check_inventory.py")
TEST_REL = Path("tests/capi/prescribed_architecture_cli.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(items):
    output = dict(items)
    require(len(items) == len(output), "output JSON contains duplicate object keys")
    return output


def read_json(data):
    return json.loads(data, object_pairs_hook=unique_object)


def serialized(data):
    return (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def reorder_document(value):
    if isinstance(value, dict):
        return {key: reorder_document(item) for key, item in reversed(value.items())}
    if isinstance(value, list):
        return [reorder_document(item) for item in reversed(value)]
    return value


def check_frozen_artifacts(fixtures, reference):
    for relative, expected in reference["artifact_sha256"].items():
        path = Path(relative)
        if path.is_relative_to(FIXTURE_REL):
            artifact = fixtures / path.relative_to(FIXTURE_REL)
        else:
            artifact = ROOT / path
        require(digest(artifact.read_bytes()) == expected, f"frozen artifact changed: {relative}")


def invoke(binary, directory, source, output=None):
    command = [str(binary), "prescribed-architecture", str(source)]
    if output is not None:
        command.extend(("--out", str(output)))
    return subprocess.run(command, cwd=directory, capture_output=True, timeout=60, check=False,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def require_success(process, label, file_output=True):
    require(process.returncode == 0 and not process.stderr,
            f"{label}: native exit {process.returncode}, stderr={process.stderr!r}")
    if file_output:
        require(not process.stdout, f"{label}: file invocation emitted unexpected stdout")


def require_rejection(process, label, expected):
    require(process.returncode == 2 and not process.stdout,
            f"{label}: expected validation exit 2 with no stdout, got exit={process.returncode}, "
            f"stderr={process.stderr!r}, stdout={process.stdout[:200]!r}")
    diagnostic = process.stderr.decode("utf-8").strip()
    contexts = {
        "envelope": ("envelope", "parse"),
        "bounds": ("bounds", "envelope", "parse", "topology", "event"),
        "opening": ("opening",),
        "event": ("event",),
        "topology": ("topology",),
        "parse": ("parse",),
    }
    require(any(context in diagnostic.lower() for context in contexts[expected]),
            f"{label}: expected a {expected} diagnostic, got {diagnostic!r}")
    return diagnostic


def check_valid_cases(binary, fixtures, reference, checker, scratch):
    receipts = {}
    outputs = {}
    for case, frozen in reference["valid_cases"].items():
        directory = scratch / case
        directory.mkdir()
        scenario_path = fixtures / f"{case}.scenario.json"
        scenario_bytes = scenario_path.read_bytes()
        scenario = read_json(scenario_bytes)
        oracle_file = fixtures / f"{case}.oracle.json"
        expected_file = fixtures / "results" / "reference" / f"{case}.result.json"
        expected = read_json(expected_file.read_bytes())
        output = directory / "eredm\u00e9ny \u6d4b\u8bd5.json"
        label = f"{case} native result"
        require_success(invoke(binary, directory, scenario_path, output), label)
        contents = output.read_bytes()
        output_json = read_json(contents)
        checker["check_result"](scenario, read_json(oracle_file.read_bytes()), output_json)
        checker["require_equal"](f"{case} reference parity", output_json, expected)
        require_success(invoke(binary, directory, scenario_path, output), f"{case} repeated native result")
        require(output.read_bytes() == contents, f"{case}: repeated invocation changed result bytes")

        shuffled = directory / "k\u00e9r\u00e9s with spaces.json"
        # Preserve equivalent inputs while reversing all object members and array entries.
        shuffled.write_bytes(json.dumps(reorder_document(scenario), ensure_ascii=True).encode("ascii"))
        require_success(invoke(binary, directory, shuffled, output), f"{case} reordered input")
        checker["require_equal"](f"{case} reordered parity", read_json(output.read_bytes()), output_json)
        stdout = invoke(binary, directory, scenario_path)
        require_success(stdout, f"{case} stdout result", file_output=False)
        checker["require_equal"](f"{case} stdout parity", read_json(stdout.stdout), output_json)
        require(set(directory.iterdir()) == {output, shuffled}, f"{case}: unexpected files after success")
        outputs[case] = contents
        receipts[case] = {
            "scenario": frozen["scenario"],
            "oracle": frozen["oracle"],
            "result": (RESULT_REL / f"{case}.result.json").as_posix(),
            "input_sha256": digest(scenario_bytes),
            "output_sha256": digest(contents),
            "reference_output_sha256": frozen["output_sha256"],
            "independent_check": "pass",
            "reference_parity": "parsed-equal",
            "replay": "byte-identical",
            "shuffled_replay": "parsed-equal",
            "stdout_parity": "parsed-equal",
        }
    return receipts, outputs


def check_invalid_cases(binary, fixtures, reference, baseline, scratch):
    materializer = runpy.run_path(str(fixtures / "materialize_invalid.py"))
    directory = scratch / "invalid"
    directory.mkdir()
    source = directory / "invalid.json"
    existing = directory / "last-good.json"
    absent = directory / "must-remain-absent.json"
    existing.write_bytes(baseline)
    receipts = {}
    for case, data in materializer["materialize_cases"](fixtures):
        label = case["id"]
        expected = case["expected"]
        frozen = reference["invalid_cases"][label]
        input_hash = digest(data)
        require(input_hash == frozen["input_sha256"], f"{label}: invalid input changed from reference")
        source.write_bytes(data)
        process = invoke(binary, directory, source, existing)
        diagnostic = require_rejection(process, label, expected)
        require(existing.read_bytes() == baseline, f"{label}: changed the last-good native bytes")
        require_rejection(invoke(binary, directory, source, absent), f"{label} absent target", expected)
        require_rejection(invoke(binary, directory, source), f"{label} stdout mode", expected)
        require(set(directory.iterdir()) == {source, existing}, f"{label}: leaked a file or temporary result")
        receipts[label] = {
            "expected_context": expected,
            "exit_code": process.returncode,
            "last_good_preserved": True,
            "absent_target_preserved": True,
            "stdout_empty": True,
            "temporary_files_absent": True,
            "diagnostic": diagnostic,
            "input_sha256": input_hash,
        }
    require(receipts.keys() == reference["invalid_cases"].keys(), "incomplete invalid fixture matrix")
    return receipts


def source_hashes(revision, sources):
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "receipt needs a full lowercase Git commit SHA")
    subprocess.run(["git", "cat-file", "-e", f"{revision}^{{commit}}"], cwd=ROOT, timeout=30, check=True)
    hashes = {}
    for path in sources:
        relative = PurePosixPath(path)
        require(relative.parts and not relative.is_absolute() and ".." not in relative.parts and "\\" not in path,
                f"receipt source must be a repository-relative POSIX path: {path!r}")
        blob = subprocess.check_output(["git", "cat-file", "blob", f"{revision}:{relative}"], cwd=ROOT, timeout=30)
        hashes[relative.as_posix()] = digest(blob)
    return hashes


def write_receipt(args, binary_hash, sources, reference, valid, invalid, outputs):
    manifest = {
        "schema": "cropsim.prescribed_architecture.native_receipt.v1",
        "implementation_revision": args.implementation_revision,
        "reference_revision": reference["implementation_revision"],
        "contract_revision": reference["contract_revision"],
        "fixture_revision": reference["fixture_revision"],
        "compiler": args.compiler,
        "binary_sha256": binary_hash,
        "source_sha256": sources,
        "harness_sha256": digest((ROOT / TEST_REL).read_bytes()),
        "build_scope": args.build_scope,
        "commands": {
            "build": args.build_command,
            "run": "cropsim prescribed-architecture SCENARIO --out RESULT",
            "verify": f"python -I {TEST_REL.as_posix()} CROPSIM {FIXTURE_REL.as_posix()}",
        },
        "valid_cases": valid,
        "invalid_cases": invalid,
    }
    destination = args.receipt_dir
    destination.mkdir(parents=True, exist_ok=False)
    for case, data in outputs.items():
        (destination / f"{case}.result.json").write_bytes(data)
    (destination / "manifest.json").write_bytes(serialized(manifest))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("--receipt-dir", type=Path, help="write evidence to a new directory after all checks pass")
    parser.add_argument("--implementation-revision")
    parser.add_argument("--compiler")
    parser.add_argument("--source", action="append", default=[])
    parser.add_argument("--build-command")
    parser.add_argument("--build-scope", choices=("private-harness", "registered-cli"))
    args = parser.parse_args()
    try:
        binary = args.binary.resolve(strict=True)
        fixtures = args.fixtures.resolve(strict=True)
        initial_binary_hash = digest(binary.read_bytes())
        reference = read_json((fixtures / "results" / "reference" / "manifest.json").read_bytes())
        check_frozen_artifacts(fixtures, reference)
        checker = runpy.run_path(str(ROOT / SOURCE_CHECKER))
        sources = {}
        if args.receipt_dir is not None:
            require(not args.receipt_dir.exists(), "receipt directory must be new")
            require(args.implementation_revision and args.compiler and args.source and args.build_command and args.build_scope,
                    "receipt requires implementation revision, compiler, sources, build command and build scope")
            sources = source_hashes(args.implementation_revision, args.source)
        with tempfile.TemporaryDirectory(prefix="cropsim-prescribed-parity-") as directory:
            scratch = Path(directory)
            valid, outputs = check_valid_cases(binary, fixtures, reference, checker, scratch)
            invalid = check_invalid_cases(binary, fixtures, reference, outputs["one-set"], scratch)
        require(digest(binary.read_bytes()) == initial_binary_hash, "native binary changed during the parity run")
        if args.receipt_dir is not None:
            write_receipt(args, initial_binary_hash, sources, reference, valid, invalid, outputs)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Prescribed architecture parity failed: {error}\n")
    print(f"Native prescribed architecture parity passed: {len(valid)} valid, {len(invalid)} rejected cases")


if __name__ == "__main__":
    main()
