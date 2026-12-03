"""Verify and extract the F12414 Red production assay."""

import re
import subprocess
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from ...public_validation import custody
from ...public_validation.dwarf import extract as historical
from ...public_validation.native_witness import git_blob, quiet_child_creation


REPO = Path(__file__).resolve().parents[4]
ENDPOINT = "dwarf_red_ripe_fruit_dmc"
CULTIVAR = "F12414 Red"
STUDY = "Righini 4TU dwarf tomato v1"
CONTRACT_ROOT = "research/wave4/model_correction/contracts"
PUBLIC_PARSER = "research/wave4/public_validation/dwarf/extract.py"
PUBLIC_ROOT = "research/wave4/public_validation"
FROZEN = {
    "contract": (
        "8278e9da4caadf89fe118a058cbb890250c021ef",
        f"{CONTRACT_ROOT}/endpoints-v1.json",
        "487bb747a3e784ca3e5d8d52d0cee218df951b0b6d7b17842d29b1b1f6ef2711",
    ),
    "exposure": (
        "6ebe4f21470c215f928dbd5b2b2b70553876df88",
        f"{CONTRACT_ROOT}/exposure-v1.json",
        "87ad0e8e6dff0389d55b470ac754783fbea21be22b3fca9c03502b6bb13b7068",
    ),
    "independent_review": (
        "8a1b09142e440faba029737ace24309932587722",
        "docs/science/W4_MODEL_CORRECTION_HIGH_REVIEW.md",
        "97d684bda6bd416a85e296fe049e8d558ad3654b387418724a79276d93242a7e",
    ),
    "source_manifest": (
        "167f613967c06b4df087bd5f10f008f77acd404e",
        "examples/research/public_validation/dwarf/source_manifest.json",
        "9d2051671785352684f3a11029418ed90954751cf9a3ad7b35f7a0bb3aac93e5",
    ),
}
WEEKDAYS = {"Monday": 0, "Thursday": 3}
FRUIT_COUNT = "Number of fruits (#/m2)"
RAW_COLUMNS = ("Date", "Cultivar", "Dataset ref number", historical.FRESH_YIELD,
               FRUIT_COUNT, historical.DRY_MATTER)


def check_git_pin(repo, revision, path, sha256=None):
    data = git_blob(repo, revision, path)
    identity = custody.file_identity(repo / path)
    if sha256 is not None and identity["sha256"] != sha256:
        raise ValueError(f"unapproved working file: {path}")
    custody.verify_bytes(data, **identity, label=f"{revision}:{path}")
    return data, {"path": path, "revision": revision, **identity}


def frozen_inputs(repo=REPO):
    payloads, identities = {}, {}
    for key, (revision, path, sha) in FROZEN.items():
        data, identities[key] = check_git_pin(repo, revision, path, sha)
        if key != "independent_review":
            payloads[key] = custody.decode_json(data)
    expected = payloads["exposure"]["frozen_study"]["verified_git_blobs"]
    manifest = identities["source_manifest"]
    if {key: manifest[key] for key in ("sha256", "size_bytes")} != expected[manifest["path"]]:
        raise ValueError("historical manifest and exposure register disagree")
    return payloads, identities


def code_identity(revision, repo=REPO):
    if not custody.REVISION.fullmatch(revision):
        raise ValueError("code revision must be a full lowercase Git commit")
    subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{revision}^{{commit}}"],
                   check=True, capture_output=True, timeout=15)
    package = "research/wave4/model_correction/red"
    paths = [f"{package}/{filename}" for filename in
             ("__main__.py", "source.py", "protocol.py", "test_red.py")]
    paths.extend([PUBLIC_PARSER, f"{PUBLIC_ROOT}/custody.py",
                  f"{PUBLIC_ROOT}/native_witness.py", f"{PUBLIC_ROOT}/manifests.py"])
    return [check_git_pin(repo, revision, path)[1] for path in paths]


def archive_members(project_root, source_manifest, contract, exposure, archive_tool):
    registry = exposure["custody"]
    source = registry["sources"]["dwarf"]
    archive = source["archive"]
    archive_name = Path(archive).name
    if (archive_name != historical.ARCHIVE or archive_name != contract["sources"]["dwarf"]["archive"]
            or source["doi"] != source_manifest["dataset_doi"]
            or source["doi"] != contract["sources"]["dwarf"]["doi"]):
        raise ValueError("4TU archive or DOI pins disagree")

    selected = {}
    manifest_members = source_manifest["members"]
    if set(manifest_members) != source["verified_members"].keys():
        raise ValueError("4TU manifest and exposure member sets disagree")
    for name, spec in manifest_members.items():
        identity = {key: spec[key] for key in ("sha256", "size_bytes")}
        if identity != source["verified_members"][name]:
            raise ValueError(f"4TU archive member pins disagree: {name}")
        if spec["kind"] == "production" and re.fullmatch(r"Dataset[1-4]a?_Red", name.split("/")[0]):
            selected[name] = spec

    snapshots = {}
    for filename, identity in source_manifest["retained_files"].items():
        relative = f"{archive.rsplit('/', 1)[0]}/{filename}"
        if identity != registry["verified_files"][relative]:
            raise ValueError(f"4TU retained file pins disagree: {relative}")
        if filename == archive_name:
            if identity["sha256"] != contract["sources"]["dwarf"]["sha256"]:
                raise ValueError("4TU archive hashes disagree")
            snapshots[filename] = custody.verified_bytes(
                custody.evidence_path(project_root, relative), **identity)
        else:
            custody.verify_file(custody.evidence_path(project_root, relative), **identity)

    def tar(*args):
        with quiet_child_creation() as flags:
            child = subprocess.Popen([archive_tool, *args], cwd=work, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, creationflags=flags)
        with child:
            try:
                output, error = child.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()
                raise
            if child.returncode:
                raise ValueError(f"4TU archive reader failed: {error.decode('utf-8', errors='replace').strip()}")
        return output

    with TemporaryDirectory(prefix="w4-red-dmc-") as directory:
        work = Path(directory)
        (work / archive_name).write_bytes(snapshots[archive_name])
        listing = tar("-tf", archive_name).decode("ascii").splitlines()
        files = [name for name in listing if not name.endswith("/")]
        if len(files) != len(set(files)) or set(files) != manifest_members.keys():
            raise ValueError("4TU archive listing differs from the frozen source manifest")
        for name, spec in sorted(selected.items()):
            data = tar("-xOf", archive_name, name)
            identity = {key: spec[key] for key in ("sha256", "size_bytes")}
            yield name, spec, custody.verify_bytes(data, **identity, label=name)


def read_production(name, spec, data, archive_sha256):
    rows = historical.csv_rows(name, spec, data)
    metadata = historical.normalize(name, "production", rows)
    if metadata["cultivar"] != "F12414":
        raise ValueError(f"production member is outside the F12414 Red scope: {name}")
    seen_dates = set()
    for row in rows:
        day = row["date"]
        if day in seen_dates:
            raise ValueError(f"duplicate Red harvest date: {name}:{row['source_line']}: {day}")
        seen_dates.add(day)
        raw = {column: row["raw"][column] for column in RAW_COLUMNS}
        values = {column: historical.number(raw[column]) for column in (historical.FRESH_YIELD, FRUIT_COUNT)}
        value = row["fruit_dm_fraction"]
        values[historical.DRY_MATTER] = historical.number(value) if value is not None else None
        reasons = {column: "missing" if cell is None else "not_positive"
                   for column, cell in values.items() if cell is None or cell <= 0}
        yield {
            "row": historical.locator(row), "member": name, "line": row["source_line"],
            "date": day, "folder": row["trial"], "cohort": row["folder"],
            "chamber_year": row["chamber_year"], "published_role": row["source_model_role"],
            "archive_sha256": archive_sha256, "member_sha256": spec["sha256"],
            "raw": raw, "dmc_fraction": value, "eligible": not reasons, "exclusion_reasons": reasons,
        }


def extract(project_root, payloads, archive_tool):
    contract, source, exposure = (payloads[key] for key in ("contract", "source_manifest", "exposure"))
    archive_sha = source["retained_files"][historical.ARCHIVE]["sha256"]
    records, members = [], {}
    for name, spec, data in archive_members(project_root, source, contract, exposure, archive_tool):
        rows = list(read_production(name, spec, data, archive_sha))
        folder = rows[0]["folder"]
        if folder in members:
            raise ValueError(f"multiple Red production tables in folder {folder}")
        members[folder] = {
            "member": name, "sha256": spec["sha256"], "size_bytes": spec["size_bytes"],
            "cohort": rows[0]["cohort"], "archive_rows": len(rows),
            "eligible_rows": sum(row["eligible"] for row in rows),
            "header_row_lines": spec["header_row_lines"], "blank_rows": spec["blank_rows"],
        }
        records.extend(rows)
    return records, members


def weekly_groups(records, folders, weekday):
    grouped = defaultdict(list)
    for row in records:
        if row["folder"] not in folders:
            raise ValueError(f"unexpected Red production folder: {row['folder']}")
        if row["eligible"]:
            day = date.fromisoformat(row["date"])
            start = day - timedelta(days=(day.weekday() - weekday) % 7)
            grouped[row["folder"], start].append(row)
    result = {folder: [] for folder in folders}
    for (folder, start), rows in sorted(grouped.items()):
        ratios = sorted({100 * Fraction(row["dmc_fraction"]) for row in rows})
        result[folder].append({
            "sample": f"{rows[0]['cohort']}/week-start-{start}", "week_start": start.isoformat(),
            "observed": median(ratios), "distinct_dmc_pct": ratios,
            "duplicate_fraction_rows": len(rows) - len(ratios), "source_rows": [row["row"] for row in rows],
        })
    missing = [folder for folder, weeks in result.items() if not weeks]
    if missing:
        raise ValueError(f"missing eligible Red weekly groups: {', '.join(missing)}")
    return result
