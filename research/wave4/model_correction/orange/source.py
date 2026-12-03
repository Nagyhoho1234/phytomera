"""Read the seven pinned archived Orange production CSVs using the frozen parser."""

import hashlib
import json
import subprocess
import tempfile
from collections import defaultdict
from datetime import date
from decimal import InvalidOperation
from pathlib import Path
from statistics import median

from ...public_validation.dwarf import extract as historical


ROOT = Path(__file__).resolve().parents[4]
ENDPOINT = "dwarf_orange_ripe_fruit_dmc"
CULTIVAR = "F13469B Orange"
ASSAY = "fully_ripe_harvest_dmc"
CODE_DIR = "research/wave4/model_correction/orange"
PARSER_PATH = "research/wave4/public_validation/dwarf/extract.py"
CONTRACT_PATH = "research/wave4/model_correction/contracts/endpoints-v1.json"
EXPOSURE_PATH = "research/wave4/model_correction/contracts/exposure-v1.json"
MANIFEST_PATH = "examples/research/public_validation/dwarf/source_manifest.json"
HISTORICAL_DETAILS_PATH = "examples/research/public_validation/dwarf/details.json"
CONTRACT_REVISION = "8278e9da4caadf89fe118a058cbb890250c021ef"
EXPOSURE_REVISION = "6ebe4f21470c215f928dbd5b2b2b70553876df88"
REVIEW_REVISIONS = (
    "8a1b09142e440faba029737ace24309932587722",
    "7b2cfb3bc2074aca351a7d991fa9aa5d97741b92",
)
CONTRACT_HASH = "487bb747a3e784ca3e5d8d52d0cee218df951b0b6d7b17842d29b1b1f6ef2711"
EXPOSURE_HASH = "87ad0e8e6dff0389d55b470ac754783fbea21be22b3fca9c03502b6bb13b7068"
FRUIT_COUNT = "Number of fruits (#/m2)"
WEEKDAYS = {"Monday": 0, "Thursday": 3}


def identity(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def load_frozen(path, revision, expected):
    data = git("show", f"{revision}:{path}")
    if identity(data)["sha256"] != expected:
        raise ValueError(f"Unexpected frozen JSON digest for {path}")
    return json.loads(data), {"path": path, "revision": revision, **identity(data)}


def pins():
    contract, contract_pin = load_frozen(CONTRACT_PATH, CONTRACT_REVISION, CONTRACT_HASH)
    exposure, exposure_pin = load_frozen(EXPOSURE_PATH, EXPOSURE_REVISION, EXPOSURE_HASH)
    historical_revision = exposure["input_baseline_revision"]
    historical_identities = exposure["frozen_study"]["verified_git_blobs"]
    manifest, manifest_pin = load_frozen(
        MANIFEST_PATH, historical_revision, historical_identities[MANIFEST_PATH]["sha256"]
    )
    old_details, details_pin = load_frozen(
        HISTORICAL_DETAILS_PATH, historical_revision,
        historical_identities[HISTORICAL_DETAILS_PATH]["sha256"],
    )
    parser_blob = git("show", f"{historical_revision}:{PARSER_PATH}")
    historical.checked((ROOT / PARSER_PATH).read_bytes(), identity(parser_blob), PARSER_PATH)
    provenance = {
        "contract": contract_pin,
        "exposure": exposure_pin,
        "review_revisions": REVIEW_REVISIONS,
        "source_manifest": manifest_pin,
        "historical_details": details_pin,
        "historical_parser": {
            "path": PARSER_PATH, "revision": historical_revision, **identity(parser_blob),
        },
    }
    return contract, exposure, manifest, old_details, provenance


def trial_folders(protocol):
    return tuple(
        [
            (family[role], family, role)
            for role in ("calibration", "challenge")
            for family in protocol["families"]
            if family[role] is not None
        ]
    )


def production_rows(member, spec, data, trial, family, role, archive_identity):
    rows = historical.csv_rows(member, spec, data)
    try:
        meta = historical.normalize(member, "production", rows)
        if (
            meta["trial"] != trial or meta["cultivar"] != "F13469B"
            or meta["chamber_year"] != f"{family['year']}-chamber-{family['chamber']}"
            or meta["source_model_role"] != (
                "calibration_adaptation" if role == "calibration" else "validation"
            )
        ):
            raise ValueError(f"Unexpected Orange cohort identity: {member}")
        result = []
        dates = set()
        for row in rows:
            loc = historical.locator(row)
            if row["date"] in dates:
                raise ValueError(f"Duplicate harvest date key in Orange production member: {loc}")
            dates.add(row["date"])
            raw = row["raw"]
            values = {
                "fresh_yield_kg_m2": historical.number(raw[historical.FRESH_YIELD]),
                "fruit_count_per_m2": historical.number(raw[FRUIT_COUNT]),
                "dry_matter_fraction": historical.fraction(raw[historical.DRY_MATTER]),
            }
            exclusions = []
            for field, value in values.items():
                if value is None:
                    exclusions.append(f"{field}_missing")
                elif value <= 0:
                    exclusions.append(f"{field}_nonpositive")
            result.append({
                "source_ref": loc,
                "member": member,
                "line": row["source_line"],
                "member_sha256": spec["sha256"],
                "archive_sha256": archive_identity["sha256"],
                "group": row["folder"],
                "cultivar": CULTIVAR,
                "trial": trial,
                "family": family["id"],
                "chamber_year": meta["chamber_year"],
                "role": role,
                "source_role": meta["source_model_role"],
                "nominal_dli_mol_par_m2_d": meta["nominal_dli_mol_m2_d"],
                "date": row["date"],
                "raw": {field: raw[field] for field in (
                    "Date", "Cultivar", "Dataset ref number", historical.FRESH_YIELD,
                    FRUIT_COUNT, historical.DRY_MATTER,
                )},
                "dmc_percent_exact": str(values["dry_matter_fraction"] * 100)
                if values["dry_matter_fraction"] is not None else None,
                "eligible": not exclusions,
                "exclusion_reasons": exclusions,
            })
        return result
    except (InvalidOperation, ArithmeticError, IndexError, KeyError) as error:
        raise ValueError(f"Invalid Orange production schema or unit at {member}: {error}") from error


def extract(project_root, archive_tool, contract, exposure, manifest):
    source = exposure["custody"]["sources"]["dwarf"]
    protocol = contract["dwarf_dmc_protocol"]
    archive_path = project_root / source["archive"]
    archive_identity = exposure["custody"]["verified_files"][source["archive"]]
    if (
        source["doi"] != manifest["dataset_doi"] or source["doi"] != contract["sources"]["dwarf"]["doi"]
        or archive_identity != manifest["retained_files"][archive_path.name]
        or archive_identity["sha256"] != contract["sources"]["dwarf"]["sha256"]
    ):
        raise ValueError("Frozen 4TU custody sources disagree on archive identity")
    archive_data = historical.checked(archive_path.read_bytes(), archive_identity, source["archive"])
    all_members = manifest["members"]
    rows, production_members = [], {}
    # Use one verified snapshot for directory listing and decompression.
    with tempfile.TemporaryDirectory(prefix="w4-orange-") as temp:
        (Path(temp) / archive_path.name).write_bytes(archive_data)

        def tar(*args):
            return subprocess.run(
                [archive_tool, *args], cwd=temp, check=True, capture_output=True
            ).stdout

        files = [member for member in tar("-tf", archive_path.name).decode("ascii").splitlines()
                 if not member.endswith("/")]
        if len(set(files)) != len(files) or set(files) != all_members.keys():
            raise ValueError("4TU archive listing differs from the frozen source manifest")
        for trial, family, role in trial_folders(protocol):
            folder = f"Dataset{trial}_Orange/"
            matches = [
                member for member, spec in all_members.items()
                if member.startswith(folder) and spec["kind"] == "production"
            ]
            if len(matches) != 1:
                raise ValueError(f"Expected one production member for {folder}")
            member = matches[0]
            spec = all_members[member]
            expected = source["verified_members"][member]
            if expected != {field: spec[field] for field in ("size_bytes", "sha256")}:
                raise ValueError(f"Frozen 4TU custody sources disagree on {member}")
            data = historical.checked(tar("-xOf", archive_path.name, member), expected, member)
            rows.extend(production_rows(member, spec, data, trial, family, role, archive_identity))
            production_members[member] = {"trial": trial, "family": family["id"], "role": role, **expected}
    return rows, {
        "doi": source["doi"],
        "paper_doi": source["paper_doi"],
        "dataset_license": source["dataset_license"],
        "archive": {"path": source["archive"], **archive_identity},
        "production_members": production_members,
        "verified_archive_listing_members": len(files),
    }


def weekly_rows(rows, calendar):
    weekday = WEEKDAYS[calendar]
    bins = defaultdict(list)
    for row in rows:
        if row["eligible"]:
            day = date.fromisoformat(row["date"])
            week_start = day - historical.DAY * ((day.weekday() - weekday) % 7)
            bins[row["trial"], week_start].append(row)
    result = []
    for (trial, start), records in sorted(bins.items()):
        group = records[0]["group"]
        # The historical evaluator takes the median of distinct decimal ratios.
        values = sorted({historical.number(row["dmc_percent_exact"]) for row in records})
        result.append({
            "sample": f"{group}/week-start-{start.isoformat()}",
            "calendar": calendar,
            "week_start": start.isoformat(),
            "trial": trial,
            "group": group,
            "family": records[0]["family"],
            "role": records[0]["role"],
            "observed_percent_exact": str(median(values)),
            "distinct_dmc_percent_exact": [str(value) for value in values],
            "source_rows": [row["source_ref"] for row in records],
            "duplicate_fraction_rows": len(records) - len(values),
            "multivalue_week": len(values) > 1,
        })
    return result
