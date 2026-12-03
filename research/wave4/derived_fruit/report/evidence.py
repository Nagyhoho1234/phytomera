"""Verify Git and SHA-256 custody before opening derived-fruit report data."""

import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess


ROOT = Path(__file__).resolve().parents[4]
REFERENCE = "examples/research/derived_fruit/reference_evidence"
REPORT = "examples/research/derived_fruit/report"
REPORT_CODE = "research/wave4/derived_fruit/report"
CONTRACT = "derived-fruit/1"
REFERENCE_PAYLOADS = {"trajectories.json", "verification.json"}
REFERENCE_GROUPS = {
    "contracts": (
        "docs/science/W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md",
        "docs/science/W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md",
        "docs/science/W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md",
        "research/wave4/derived_fruit/contracts/material_contract.json",
        "research/wave4/derived_fruit/contracts/boundary_contract.json",
    ),
}


def is_link(status):
    flags = getattr(status, "st_file_attributes", 0)
    return stat.S_ISLNK(status.st_mode) or flags & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)


def inspect_path(path, file_required=True):
    """Inspect all ancestors lexically so Windows junctions remain visible."""
    for ancestor in reversed(path.parents):
        state = ancestor.lstat()
        if is_link(state) or not stat.S_ISDIR(state.st_mode):
            raise OSError(f"Path traverses a link, reparse point or non-directory: {ancestor}")
    try:
        state = path.lstat()
    except FileNotFoundError:
        if file_required:
            raise
    else:
        if not file_required:
            raise FileExistsError(f"Destination already exists: {path}")
        if is_link(state) or not stat.S_ISREG(state.st_mode):
            raise OSError(f"Expected a regular file without a link or reparse point: {path}")
    return path


def local_name(name):
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_./-]+", name):
        raise ValueError(f"Invalid evidence path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != name or name == ".":
        raise ValueError(f"Expected a canonical repository-relative path: {name}")
    return ROOT / name


def read(name):
    return inspect_path(local_name(name)).read_bytes()


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def parse_json(payload):
    def object_pairs(entries):
        output = {}
        for key, value in entries:
            if key in output:
                raise ValueError(f"Duplicate evidence key: {key}")
            output[key] = value
        return output

    def reject_constant(value):
        raise ValueError(f"Nonfinite evidence token: {value}")

    def finite_float(token):
        value = float(token)
        if not math.isfinite(value):
            reject_constant(token)
        return value

    return json.loads(payload, object_pairs_hook=object_pairs, parse_constant=reject_constant,
                      parse_float=finite_float)


def git(*args):
    result = subprocess.run(("git", *args), cwd=ROOT, capture_output=True, check=False)
    if result.returncode:
        reason = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"Git custody check failed for {' '.join(args)}: {reason}")
    return result.stdout


def tracked(revision, *directories):
    return set(git("ls-tree", "-r", "--name-only", revision, "--", *directories).decode().splitlines())


def verify_group(group, required=(), historical=()):
    revision = group["revision"]
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Evidence revisions require full Git commit SHAs")
    git("rev-parse", "--verify", revision + "^{commit}")
    git("merge-base", "--is-ancestor", revision, "HEAD")
    files = group["sha256"]
    if not isinstance(files, dict) or not files or not set(required) <= files.keys():
        raise ValueError(f"Incomplete evidence path pins for {revision}")
    for path, expected in sorted(files.items()):
        local_name(path)
        blob = git("show", f"{revision}:{path}")
        if digest(blob) != expected or (path not in historical and read(path) != blob):
            raise ValueError(f"Evidence bytes differ from the frozen pin: {revision}:{path}")


def load_outputs(directory, manifest):
    if set(manifest["outputs"]) != REFERENCE_PAYLOADS:
        raise ValueError(f"Expected trajectories and verification outputs in {directory}")
    data = {}
    for name, expected in manifest["outputs"].items():
        payload = read(f"{directory}/{name}")
        if digest(payload) != expected:
            raise ValueError(f"Evidence payload SHA-256 mismatch: {directory}/{name}")
        data[name] = parse_json(payload)
    return data["trajectories.json"], data["verification.json"]


def load_reference():
    manifest = parse_json(read(f"{REFERENCE}/manifest.json"))
    if manifest["contract"] != CONTRACT or manifest["schema"] != "derived-fruit-verification/1":
        raise ValueError("Unsupported W4-82 evidence manifest")
    for role, group in manifest["input_pins"].items():
        verify_group(group, REFERENCE_GROUPS.get(role, ()))
    if set(manifest["input_pins"]) != {"contracts", "reference", "verification"}:
        raise ValueError("W4-82 evidence requires contract, reference, verification and fixture pins")
    for role, directories in (
        ("reference", ("research/wave4/derived_fruit/reference",)),
        ("verification", ("research/wave4/derived_fruit/verification", "examples/research/derived_fruit/fixtures")),
    ):
        group = manifest["input_pins"][role]
        if tracked(group["revision"], *directories) != set(group["sha256"]):
            raise ValueError(f"Incomplete W4-82 source or fixture coverage: {role}")
    trajectories, verification = load_outputs(REFERENCE, manifest)
    if set(trajectories) - {"sealed_oxidation_enlarged_boundary"} != set(verification["cases"]):
        raise ValueError("W4-82 trajectory and verification case IDs differ")
    if not trajectories["sealed_oxidation_enlarged_boundary"] or not verification["cases"]:
        raise ValueError("W4-82 trajectories and gas reservoir audit are required")
    return manifest, trajectories, verification
