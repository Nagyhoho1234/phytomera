"""Build the bounded W4-77–80 evidence package from pinned inputs."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
import tempfile


LANE = "research/wave4/a2_012_full_fruit"
BASELINE = "167f613967c06b4df087bd5f10f008f77acd404e"
CONTRACT_REVISION = "f4340fa40c25f95612d2b60e77a3c8e69607b4f5"
RECOVERY_SHA256 = "806c14422af9143ee98b0bb616e3526aa2d06078bc00ed1d5a7b2e4c1a2db55b"
ARTICLE_DOI = "10.1093/jxb/erag331"
DIGEST = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
LOCATOR = re.compile(r"(S|M1):([0-9]+):([0-9]+)(?:-([0-9]+))?")


class EvidenceError(ValueError):
    """The evidence cannot be attributed or interpreted as specified."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def fingerprint(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load_json(data, name):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    def finite_number(token):
        value = float(token)
        require(math.isfinite(value), f"nonfinite JSON value {token!r}")
        return value

    try:
        value = json.loads(
            data.decode("utf-8-sig"),
            object_pairs_hook=pairs,
            parse_float=finite_number,
            parse_constant=finite_number,
        )
        require(isinstance(value, dict), "expected a JSON object")
    except (UnicodeError, ValueError) as error:
        raise EvidenceError(f"{name}: {error}") from error
    return value


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def git_blob(repo_root, revision, path):
    require(REVISION.fullmatch(revision), "input revision must be a full lowercase Git SHA")
    result = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "blob", f"{revision}:{path}"],
        check=False,
        capture_output=True,
    )
    if result.returncode:
        raise EvidenceError(f"unreadable Git blob {revision}:{path}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def retained_file(source_root, entry, *, allow_workspace_pdf=False):
    name = entry.get("path")
    require(isinstance(name, str) and "\\" not in name, "retained path must be a workspace-relative POSIX path")
    path = PurePosixPath(name)
    is_workspace_pdf = allow_workspace_pdf and len(path.parts) == 1 and path.suffix == ".pdf"
    is_literature = path.parts and path.parts[0] == "literature" and ".." not in path.parts
    require(is_literature or is_workspace_pdf, f"outside retained source inventory: {path}")
    root = source_root.resolve()
    target = root.joinpath(*path.parts).resolve()
    expected_root = root if is_workspace_pdf else root / "literature"
    require(target.is_relative_to(expected_root), f"retained path escapes source tree: {path}")
    expected_bytes = entry.get("bytes")
    expected_hash = entry.get("sha256")
    require(type(expected_bytes) is int and expected_bytes > 0, f"invalid byte count for {path}")
    require(isinstance(expected_hash, str) and DIGEST.fullmatch(expected_hash), f"invalid SHA-256 for {path}")
    data = target.read_bytes()
    require(fingerprint(data) == {"bytes": expected_bytes, "sha256": expected_hash}, f"hash or byte count mismatch: {path}")
    return data


def matches_publication(entry, retained, code, *, doi=ARTICLE_DOI):
    path = entry.get("local_path")
    expected_path = PurePosixPath(retained["path"]).parts
    matching_path = isinstance(path, str) and PureWindowsPath(path).parts[-len(expected_path):] == expected_path
    doi_key = "parent_doi" if code == "S" else "doi"
    return (
        matching_path
        and entry.get(doi_key) == doi
        and entry.get("sha256") == retained["sha256"]
        and entry.get("bytes") == retained["bytes"]
        and entry.get("physical_pages") == retained["pages"]
        and entry.get("format") == "PDF"
    )


def publication_evidence(source_root, artifacts):
    require(set(artifacts) == {"S", "M1", "recovery_manifest"}, "unexpected source custody inventory")
    recovery = artifacts["recovery_manifest"]
    require(recovery.get("sha256") == RECOVERY_SHA256, "unrecognized recovery manifest revision")
    manifest = load_json(retained_file(source_root, recovery), recovery["path"])
    records = manifest.get("artifacts")
    require(isinstance(records, list) and all(isinstance(item, dict) for item in records), "invalid recovery manifest records")

    payloads = {"recovery_manifest": recovery}
    layouts = {}
    for code, page_count in (("S", 39), ("M1", 16)):
        entry = artifacts[code]
        require(entry.get("pages") == page_count, f"{code} page count differs from the publication record")
        matching = [item for item in records if matches_publication(item, entry, code)]
        require(len(matching) == 1, f"{code}: expected one matching recovery manifest entry")
        retained_file(source_root, entry)
        layout = entry["layout"]
        pages = retained_file(source_root, layout).decode("utf-8").split("\f")
        if pages[-1] == "":
            pages.pop()
        require(len(pages) == page_count, f"{code} layout page count differs from recovery manifest")
        layouts[code] = [page.splitlines() for page in pages]
        payloads[code] = {**entry, "source_url": matching[0]["source_url"]}
    return payloads, layouts, records


def check_locator(value, layouts):
    require(isinstance(value, str), f"source locator must be text: {value!r}")
    match = LOCATOR.fullmatch(value)
    require(match is not None, f"invalid source locator: {value!r}")
    code, page, first, last = match.groups()
    page, first, last = int(page), int(first), int(last or first)
    require(1 <= page <= len(layouts[code]), f"source page outside layout: {value}")
    require(1 <= first <= last <= len(layouts[code][page - 1]), f"source lines outside layout: {value}")


def unique_coverage(rows, key, required, label):
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), f"invalid {label} rows")
    values = [row.get(key) for row in rows]
    expected_type = type(next(iter(required)))
    require(all(type(value) is expected_type for value in values), f"invalid {label} identifier")
    actual = set(values)
    missing = sorted(required - actual)
    unknown = sorted(actual - required)
    require(
        actual == required and len(values) == len(actual),
        f"{label} coverage invalid: missing={missing}, unknown={unknown}, duplicate={len(values) != len(actual)}",
    )
    return {row[key]: row for row in rows}


def publish_bundle(destination, payloads):
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"destination already exists: {destination}")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"create the output parent first: {destination.parent}")
    with tempfile.TemporaryDirectory(prefix=".full-fruit-", dir=destination.parent) as temp:
        staging = Path(temp) / "bundle"
        staging.mkdir()
        for filename, payload in payloads.items():
            (staging / filename).write_bytes(payload)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"destination already exists: {destination}")
        os.rename(staging, destination)

INPUT_DOCS = (
    "W4_FULL_FRUIT_SOURCE_MAP.md",
    "W4_FULL_FRUIT_MATERIAL_CONTRACT.md",
    "W4_FULL_FRUIT_FORCING.md",
    "W4_FULL_FRUIT_CLAIMS.md",
    "W4_FULL_FRUIT_REFERENCE_DESIGN.md",
)
INPUT_CONTRACTS = ("source_map.json", "material_contract.json", "forcing_manifest.json")
STATE_ROLES = {
    "feedback_metabolite_concentration",
    "diagnostic_no_feedback",
    "feedback_polymer_concentration",
    "feedback_whole_fruit_state",
    "feedback_prescribed_concentration_trend",
    "feedback_potential_cell_state",
}
FLUX_KINDS = {
    "external_import",
    "reaction",
    "reversible_reaction",
    "reversible_transport",
    "normalization",
    "unpaired_reaction_outflow",
    "polymer_exchange",
    "unresolved",
}
CONFLICT_STATUS = {
    "essential_unresolved",
    "conflicting_formulations",
    "reconstruction_choice_required",
    "example_only",
}
CONFLICT_IDS = {
    "ungauged_fbp_outlet",
    "organic_dry_mass_and_water",
    "sugar_boundary",
    "hydraulics_and_pressure",
    "respiratory_accounting",
    "growth_and_cells",
    "kinetic_bases",
    "forcing_and_calibration_identity",
    "time_grid_and_domains",
}
BUDGET_REASON = "Full material closure and initial conditions are not independently admitted. No dynamic run was executed."


def ref_list(items, layouts, label, *, allow_empty=False):
    require(isinstance(items, list) and (items or allow_empty), f"missing source references: {label}")
    for value in items:
        check_locator(value, layouts)


def read_source_map(source, layouts):
    require(
        source.get("schema_version") == 1
        and source.get("map_id") == "A2-012/W4-77/source-map/1"
        and source.get("input_revision") == BASELINE
        and source.get("status") == "source_addressed_full_listing_with_unresolved_material_closure",
        "unsupported source map revision or status",
    )
    require(set(source["provenance"]) == {"M", "D", "E", "unknown"}, "source map provenance legend incomplete")
    require(len(source["sections"]) == 14, "source section inventory incomplete")
    for label, refs in source["sections"].items():
        ref_list(refs, layouts, label)

    states = unique_coverage(source["states"], "index", set(range(1, 26)), "printed state")
    require(len({row.get("key") for row in states.values()}) == 25, "missing or duplicate printed state key")
    for index, row in states.items():
        require(row.get("role") in STATE_ROLES, f"unknown role for printed slot {index}")
        require(all(row.get(field) for field in ("key", "unit", "rhs")), f"missing printed slot descriptor: {index}")
        require(type(row.get("opening")) in (int, float), f"invalid printed opening for slot {index}")
        check_locator(row.get("opening_ref"), layouts)
        check_locator(row.get("pack_ref"), layouts)
        ref_list(row.get("derivative_refs"), layouts, f"slot {index} derivative")
        for field in ("read_refs", "table_refs"):
            ref_list(row.get(field, []), layouts, f"slot {index} {field}", allow_empty=True)

    fluxes = unique_coverage(source["fluxes"], "id", {f"V{x}" for x in range(28)}, "printed flux")
    for key, row in fluxes.items():
        require(row.get("kind") in FLUX_KINDS, f"unknown flux kind for {key}")
        require(row.get("label") and row.get("source_effect"), f"missing printed flux descriptor: {key}")
        for field in ("rate_refs", "context_refs", "listing_refs"):
            ref_list(row.get(field), layouts, f"{key} {field}", allow_empty=True)
        require(
            any(row[field] for field in ("rate_refs", "context_refs", "listing_refs")),
            f"missing source references for {key}",
        )
    unknown_fbp = fluxes["V27"]
    require(
        unknown_fbp["kind"] == "unresolved" and not unknown_fbp["rate_refs"]
        and not unknown_fbp["listing_refs"] and unknown_fbp.get("conflict")
        and unknown_fbp["unresolved"]["rate_law"] is None and unknown_fbp["unresolved"]["destination"] is None
        and unknown_fbp["unresolved"].get("can_set_zero_from_source") is False,
        "V27 must preserve the unresolved FBP equation term",
    )
    for key in ("V25", "V26"):
        branches = unique_coverage(fluxes[key]["branches"], "id", {f"{key}s", f"{key}d"}, f"{key} branches")
        for branch, row in branches.items():
            for field in ("table_rate_refs", "table_balance_refs", "listing_rate_refs"):
                ref_list(row.get(field), layouts, f"{branch} {field}")

    conflicts = unique_coverage(source["conflicts"], "id", CONFLICT_IDS, "source conflict")
    for key, row in conflicts.items():
        require(row.get("status") in CONFLICT_STATUS, f"unrecognized source conflict status: {key}")
        require(all(row.get(field) for field in ("published", "listing", "disposition")), f"incomplete conflict: {key}")
        ref_list(row.get("refs"), layouts, key)
    return states, fluxes, conflicts


def escaped(value):
    return html.escape(str(value), quote=True)


def table(headers, rows):
    columns = "".join(f'<th scope="col">{escaped(value)}</th>' for value in headers)
    entries = []
    for row in rows:
        cells = "".join(f"<td>{escaped(value)}</td>" for value in row)
        entries.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{columns}</tr></thead><tbody>{''.join(entries)}</tbody></table>"


def render_report(evidence):
    gates = table(
        ("Work package", "Status", "Basis"),
        ((item["work_package"], item["status"], item["basis"]) for item in evidence["gates"]),
    )
    conflicts = table(
        ("Conflict", "Status", "Publication", "Printed listing", "Disposition", "Source"),
        (
            (item["id"], item["status"], item["published"], item["listing"], item["disposition"], ", ".join(item["refs"]))
            for item in evidence["source_conflicts"]
        ),
    )
    holds = table(
        ("Unresolved material condition", "Needed for closure", "Source"),
        ((item["id"], item["condition"], item["evidence"]) for item in evidence["material_holds"]),
    )
    printed = table(
        ("Slot", "Printed entry", "Role", "Opening value", "Printed unit", "Source"),
        (
            (item["index"], item["key"], item["role"], item["opening"], item["unit"], item["opening_ref"])
            for item in evidence["coverage"]["printed_slots"]
        ),
    )
    fluxes = table(
        ("Label", "Meaning", "Printed role", "Effect", "Source"),
        (
            (
                item["id"], item["label"], item["kind"], item["source_effect"],
                ", ".join(dict.fromkeys(item["rate_refs"] + item["context_refs"] + item["listing_refs"])),
            )
            for item in evidence["coverage"]["printed_fluxes"]
        ),
    )
    eligibility = table(
        ("Claim", "Eligibility", "Basis"),
        ((item["claim"], item["status"], item["basis"]) for item in evidence["claims"]),
    )
    dates = table(
        ("Treatment", "Endpoint", "Eligible dates (DAA)", "Excluded dates (DAA)"),
        (
            (item["treatment"], item["endpoint"], ", ".join(map(str, item["eligible"])), ", ".join(map(str, item["excluded"])) or "—")
            for item in evidence["within_fit_support"]
        ),
    )
    budgets = table(
        ("Channel", "Unit", "Disposition", "Balance definition"),
        (
            (item["channel"], item["unit"], item["status"], item["definition"])
            for item in evidence["budget_definitions"]
        ),
    )
    sources = table(
        ("Artifact", "Bytes", "SHA-256"),
        ((item["path"], item["bytes"], item["sha256"]) for item in evidence["source_artifacts"]),
    )
    revisions = table(
        ("Path at input revision", "Bytes", "SHA-256"),
        ((item["path"], item["bytes"], item["sha256"]) for item in evidence["contract_inputs"]),
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>A2-012 fruit model evidence</title>
<style>
  body {{ margin: 0 auto; max-width: 90rem; padding: 2rem clamp(1rem, 3vw, 3rem); color: #242a26; background: #f7f8f2; font: 1rem/1.5 system-ui, sans-serif; }}
  h1, h2 {{ color: #204534; line-height: 1.15; }}
  h1 {{ font-size: clamp(2rem, 5vw, 3.75rem); margin: .4rem 0; }}
  h2 {{ margin-top: 2.5rem; }}
  p {{ max-width: 78ch; }}
  nav a {{ margin-right: 1rem; }}
  a {{ color: #1c5865; }}
  .table-scroll {{ overflow-x: auto; margin: 1rem 0; }}
  table {{ width: 100%; max-width: 100%; border-collapse: collapse; background: #fff; font-size: .9rem; }}
  th, td {{ border-bottom: 1px solid #d5ded3; padding: .6rem .75rem; text-align: left; vertical-align: top; overflow-wrap: anywhere; }}
  th {{ background: #e4ede1; }}
  code {{ overflow-wrap: anywhere; }}
</style>
</head>
<body>
<header>
<h1>A2-012 fruit model evidence</h1>
<p>Source coverage is complete for the printed listing. The W4-77 material contract is partial and executable reference and native implementation are held.</p>
<nav aria-label="Report sections"><a href="#claims">Comparison eligibility</a><a href="#budgets">Material budgets</a><a href="#conflicts">Source conflicts</a><a href="#coverage">Listing coverage</a><a href="#provenance">Provenance</a></nav>
</header>
<main>
<h2>Gate decisions</h2>
<div class="table-scroll">{gates}</div>
<h2 id="claims">Comparison eligibility</h2>
<div class="table-scroll">{eligibility}</div>
<div class="table-scroll">{dates}</div>
<p>The heated day-50 hexose value is 129 µmol/g FW in the example and lies beyond the 46-day horizon. The main article reports an observed heated endpoint of 130 µmol/g FW without a day assignment in that row.</p>
<h2 id="budgets">Material budgets</h2>
<p>{escaped(evidence["execution"]["reason"])} The state trace, flux trace and budget result arrays in the evidence payload are empty.</p>
<div class="table-scroll">{budgets}</div>
<h2 id="conflicts">Source conflicts</h2>
<div class="table-scroll">{conflicts}</div>
<h3>Material requirements</h3>
<div class="table-scroll">{holds}</div>
<h2 id="coverage">Printed listing coverage</h2>
<p>All 25 printed slots, V1–V27 and the additional V0 import are source-addressed. V27 has an unresolved FBP outlet.</p>
<div class="table-scroll">{printed}</div>
<div class="table-scroll">{fluxes}</div>
<h2 id="provenance">Provenance</h2>
<p>Frozen contract input revision <code>{escaped(evidence["input_revision"])}</code>.</p>
<p><a href="evidence.json">Machine-readable evidence</a> · <a href="manifest.json">SHA-256 manifest</a></p>
<div class="table-scroll">{sources}</div>
<div class="table-scroll">{revisions}</div>
</main>
</body>
</html>
""".encode("utf-8")



MATERIAL_SLOT_ROLES = {
    "amount", "amount_held_dynamics", "boundary_diagnostic", "development_prognostic_held",
    "diagnostic", "forced_proxy_held", "printed_material_proxy_held",
}
MATERIAL_FLUX_ROLES = {
    "external_import", "FBP_disconnected_forward", "FBP_disconnected_reversible",
    "FBP_downstream_held", "FBP_unknown_held", "internal_forward", "internal_reversible", "projection",
}
MATERIAL_HOLDS = {
    "fbp_v27", "glycolysis_partition", "respiration_and_water", "dry_mass_and_volumes",
    "realized_hydraulics_and_cells", "kinetic_and_forcing_version",
}
FITTED_DATES = {
    "control_fw": ("21 °C control", "Whole-fruit FW", "s2-sine21", 55, [11, 18, 25, 32, 39, 46, 53]),
    "heated_fw": ("25 °C heated", "Whole-fruit FW", "s2-sine25", 46, [11, 18, 25, 32, 39, 46]),
    "control_hexose": ("21 °C control", "Glucose + fructose", "s2-sine21", 55, [19, 25, 30, 40, 50]),
    "heated_hexose": ("25 °C heated", "Glucose + fructose", "s2-sine25", 46, [19, 25, 30, 40, 50]),
}


def check_asset(candidate, retained, path_key, *, require_bytes=False):
    require(
        candidate.get(path_key) == retained["path"] and candidate.get("sha256") == retained["sha256"],
        f"conflicting source provenance for {retained['path']}",
    )
    if require_bytes:
        require(candidate.get("bytes") == retained["bytes"], f"conflicting byte count for {retained['path']}")


def read_material(material, artifacts, printed_states):
    require(
        material.get("schema_version") == 1
        and material.get("contract_id") == "a2-012/reconstructed-full-fruit-material/1"
        and material.get("base_git") == BASELINE
        and material.get("status") == "bounded_partial_for_review",
        "unsupported material contract revision or status",
    )
    for material_key, source_key in (("article", "M1"), ("supplement", "S"), ("manifest", "recovery_manifest")):
        check_asset(material["evidence"][material_key], artifacts[source_key], "retained_path")
    check_asset(material["evidence"]["citation_lines"], artifacts["S"]["layout"], "file")
    for gate in ("W4_77_full_material", "W4_78_integrated_reference", "W4_79_integrated_native"):
        require(material["gates"].get(gate) == "held", f"unexpected material gate: {gate}")

    slots = unique_coverage(material["slot_ledger"], "slot", set(range(1, 26)), "material slot")
    weights = {}
    for slot, row in slots.items():
        key = row.get("key")
        require(isinstance(key, str) and key and key not in weights, f"invalid material slot key: {slot}")
        require(row.get("role") in MATERIAL_SLOT_ROLES, f"unknown material role: {slot}")
        require(row.get("printed_opening") == printed_states[slot]["opening"], f"printed opening mismatch: slot {slot}")
        require(row.get("source") and row.get("interpretation"), f"undocumented material slot {slot}")
        carbon = row.get("tracked_carbon_atoms")
        expected_weight = None
        if slot in {1, 8, 9}:
            expected_weight = 12
        elif slot <= 13 or slot in {15, 16}:
            expected_weight = 6
        require(carbon == expected_weight, f"invalid carbohydrate carbon weight: slot {slot}")
        weights[key] = carbon or 0
    extents = {f"V{x}" for x in range(25)} | {"V25s", "V25d", "V26s", "V26d", "V27"}
    fluxes = unique_coverage(material["flux_ledger"], "key", extents, "material extent")
    closed_keys = []
    for key, row in fluxes.items():
        closed = row.get("closed_fixture_enabled")
        require(type(closed) is bool and row.get("role") in MATERIAL_FLUX_ROLES, f"invalid material extent status: {key}")
        require(row.get("source") and row.get("interpretation"), f"undocumented material extent {key}")
        coefficients = row.get("stoichiometry")
        require(isinstance(coefficients, dict) and set(coefficients) <= set(weights), f"invalid pool in {key}")
        require(all(type(value) is int for value in coefficients.values()), f"invalid stoichiometric weight in {key}")
        carbon = sum(weights[pool] * coefficient for pool, coefficient in coefficients.items())
        require(carbon == row.get("tracked_carbon_delta_per_extent"), f"documentary carbon mismatch for {key}")
        if closed:
            require(carbon == 0 and coefficients, f"nonzero or empty closed reaction column: {key}")
            closed_keys.append(key)
    require(not fluxes["V27"]["closed_fixture_enabled"], "V27 is held outside the closed bookkeeping fixture")
    require(closed_keys, "material fixture has no declared closed columns")
    holds = unique_coverage(material["holds"], "id", MATERIAL_HOLDS, "material hold")
    require(all(row.get("condition") and row.get("evidence") for row in holds.values()), "incomplete material hold")
    return closed_keys


def read_fit_dates(comparisons):
    require(
        set(comparisons) == set(FITTED_DATES) | {"heated_hexose_main_table_report", "moneyberg_low_load", "moneymaker_shade"},
        "unexpected comparison inventory",
    )
    windows = []
    for key, (treatment, endpoint, driver, horizon, expected_days) in FITTED_DATES.items():
        entry = comparisons[key]
        require(
            entry.get("role") == "within_fit_example" and entry.get("driver") == driver
            and all(entry.get(field) for field in ("source", "unit", "tissue")),
            f"invalid within-fit comparison lineage: {key}",
        )
        observations = unique_coverage(entry["observations"], "day_after_anthesis", set(expected_days), key)
        eligible, excluded = [], []
        for day in expected_days:
            row = observations[day]
            in_bounds = 4 <= day <= horizon
            require(row.get("eligible") is in_bounds, f"{key} eligibility conflicts with horizon at day {day}")
            require(row.get("minute_after_anthesis") == day * 1440, f"{key} time mismatch at day {day}")
            require(type(row.get("value")) in (int, float), f"{key} missing observed value at day {day}")
            (eligible if in_bounds else excluded).append(day)
        windows.append({
            "treatment": treatment,
            "endpoint": endpoint,
            "horizon_daa": horizon,
            "eligible": eligible,
            "excluded": excluded,
            "evidence": entry,
        })
    last_example = next(row for row in comparisons["heated_hexose"]["observations"] if row["day_after_anthesis"] == 50)
    last_article = comparisons["heated_hexose_main_table_report"]
    require(
        last_example["value"] == 129 and last_article.get("observed_umol_glucose_plus_fructose_per_g_fw") == 130
        and last_article.get("eligible") is False and "assigned_day_after_anthesis" in last_article
        and last_article["assigned_day_after_anthesis"] is None and last_article.get("source"),
        "heated endpoint discrepancy or date exclusion lost",
    )
    return windows


def read_forcing(forcing, artifacts, printed_states):
    require(
        forcing.get("manifest_id") == "a2-012/full-fruit/forcing-evidence/1"
        and forcing.get("contract_base_revision") == BASELINE
        and forcing.get("status") == "documentary_w4_77_partial_contract"
        and forcing.get("execution_authorized") is False
        and forcing.get("exact_author_run_identified") is False,
        "unsupported forcing contract revision or status",
    )
    assets = forcing["source_assets"]
    for forcing_key, source_key in (("M", "M1"), ("S", "S"), ("recovery_manifest", "recovery_manifest")):
        check_asset(
            assets[forcing_key], artifacts[source_key], "relative_path", require_bytes=forcing_key in {"M", "S"},
        )
    for forcing_key, source_key in (("M", "M1"), ("S", "S")):
        check_asset(assets["layout_line_anchors"][forcing_key], artifacts[source_key]["layout"], "relative_path")

    opening = forcing["day4_opening"]
    require(
        opening.get("minute_after_anthesis") == 5760
        and opening.get("matched_measured_opening") is False
        and opening.get("opening_water_g") is None
        and opening.get("independent_opening_total_dry_mass_g") is None,
        "day-4 opening was promoted beyond the printed example",
    )
    slots = unique_coverage(opening["slots"], "slot", set(range(1, 26)), "forcing opening slot")
    for slot, row in slots.items():
        require(row.get("value") == printed_states[slot]["opening"], f"forcing opening mismatch: slot {slot}")

    comparisons = forcing["comparisons"]
    windows = read_fit_dates(comparisons)
    low_load = comparisons["moneyberg_low_load"]
    shade = comparisons["moneymaker_shade"]
    require(
        low_load.get("input_fitted_to") == "low-load final fruit fresh weight"
        and low_load.get("independent_fw_prediction_eligible") is False,
        "Moneyberg low-load FW calibration exposure lost",
    )
    require(
        shade.get("chen_cp_is_estimated") is True
        and shade.get("matched_forcing_and_opening_available") is False
        and shade.get("independent_dynamic_prediction_eligible") is False
        and shade.get("reported_cp_decrease_m_p6_fraction") == 0.25
        and shade.get("reported_cp_decrease_m_p10_fraction") == 0.23,
        "Moneymaker shade provenance or eligibility lost",
    )
    a2_014 = forcing["a2_014_hold"]
    require(
        a2_014.get("method_s1_available") is False
        and a2_014.get("missing_ode_count") == 9
        and a2_014.get("matched_reference_and_contrast_drivers_available") is False,
        "A2-014 supporting inputs must remain a separate hold",
    )
    return windows


def read_external_articles(source_root, forcing_assets, manifest_rows):
    results = []
    for code, doi, pages in (("C", "10.1111/nph.17260", 14), ("Z", "10.1016/j.agwat.2024.109222", 13)):
        record = forcing_assets[code]
        require(record.get("doi") == doi and record.get("physical_pages") == pages, f"{code} provenance mismatch")
        pdf = {"path": record["relative_path"], "sha256": record["sha256"], "bytes": record["bytes"], "pages": pages}
        entries = [item for item in manifest_rows if matches_publication(item, pdf, code, doi=doi)]
        require(len(entries) == 1, f"{code}: expected one matching recovery manifest entry")
        retained_file(source_root, pdf, allow_workspace_pdf=(code == "C"))
        results.append({"id": code, **pdf, "source_url": entries[0]["source_url"]})
    chen_layout = forcing_assets["layout_line_anchors"]["C"]
    layout_path = chen_layout["relative_path"]
    require(layout_path == "literature/work/w4_publication_inputs_20261203_040256_831/chen.txt", "unexpected Chen layout")
    layout = {"path": layout_path, "sha256": chen_layout["sha256"], "bytes": 139788}
    retained_file(source_root, layout)
    results.append({"id": "C_layout", **layout})
    return results


def create_payloads(repo_root, input_revision, source_root):
    require(input_revision == CONTRACT_REVISION, "input revision differs from the frozen documentary contract")
    contract_paths = [f"{LANE}/contracts/{filename}" for filename in INPUT_CONTRACTS]
    paths = contract_paths + [f"docs/science/{filename}" for filename in INPUT_DOCS]
    inputs = {path: git_blob(repo_root, input_revision, path) for path in paths}
    source, material, forcing = (load_json(inputs[path], path) for path in contract_paths)
    artifacts, layouts, manifest_rows = publication_evidence(source_root, source["artifacts"])
    states, fluxes, conflicts = read_source_map(source, layouts)
    closed_keys = read_material(material, artifacts, states)
    windows = read_forcing(forcing, artifacts, states)

    artifact_rows = [{"id": "recovery_manifest", **artifacts["recovery_manifest"]}]
    for key in ("M1", "S"):
        pdf = artifacts[key].copy()
        layout = pdf.pop("layout")
        artifact_rows.extend(({"id": key, **pdf}, {"id": f"{key}_layout", **layout}))
    artifact_rows.extend(read_external_articles(source_root, forcing["source_assets"], manifest_rows))
    contract_inputs = [{"path": path, **fingerprint(inputs[path])} for path in paths]
    equations = material["balance_equations"]
    budgets = [
        {
            "channel": "tracked_carbohydrate_carbon",
            "unit": "µmol C/fruit",
            "status": "bookkeeping_definition_only",
            "definition": equations["carbohydrate_subledger"],
            "scope": material["bounded_fixture"]["scope"],
        },
        {
            "channel": "whole_fruit_carbohydrate_origin_carbon",
            "unit": "µmol C/fruit",
            "status": "held",
            "definition": equations["whole_fruit_carbohydrate_origin_carbon_requirement"],
            "held_terms": ["V27 fate", "V20 downstream inventory and fates", "realized maintenance", "realized growth respiration"],
        },
        {
            "channel": "whole_fruit_water",
            "unit": "g water/fruit",
            "status": "held",
            "definition": equations["water_requirement"],
            "held_terms": ["realized vascular exchange", "respiratory and chemical water", "physical opening inventory"],
        },
        {
            "channel": "whole_fruit_fresh_and_dry_mass",
            "unit": "g/fruit",
            "status": "held",
            "definition": equations["fresh_mass_requirement"],
            "held_terms": ["physical constituent dry-mass mapping", "water and dry-mass opening inventories", "matched tissue basis"],
        },
    ]
    evidence = {
        "format": "cropsim-w4-full-fruit-evidence/1",
        "input_revision": input_revision,
        "baseline_revision": BASELINE,
        "contract_inputs": contract_inputs,
        "source_artifacts": artifact_rows,
        "gates": [
            {"work_package": "W4-77", "status": "bounded partial", "basis": "Printed coverage and material definitions with essential holds."},
            {"work_package": "W4-78", "status": "held", "basis": "Executable reference depends on independently admitted material closure."},
            {"work_package": "W4-79", "status": "held", "basis": "Native implementation depends on an independently frozen reference."},
            {"work_package": "W4-80", "status": "bounded eligibility audit", "basis": "Documentary eligibility and exclusions; no replay or prediction."},
        ],
        "coverage": {
            "printed_slots": [states[slot] for slot in range(1, 26)],
            "printed_fluxes": [fluxes[f"V{i}"] for i in range(28)],
            "material_extent_count": len(material["flux_ledger"]),
        },
        "source_conflicts": list(conflicts.values()),
        "material_holds": material["holds"],
        "budget_definitions": budgets,
        "evidence_checks": {
            "scope": "Documentary carbon-weighted column sums, with no integrated fluxes or material budget results.",
            "zero_sum_closed_columns": closed_keys,
        },
        "execution": {
            "status": "not_executed",
            "reason": BUDGET_REASON,
            "state_traces": [],
            "flux_traces": [],
            "budget_results": [],
        },
        "claims": [
            {"claim": "W4-41/44", "status": "previously accepted conditional exchange", "basis": "Prescribed-tissue water and carbohydrate-origin carbon ledger."},
            {"claim": "Cappricia", "status": "within-fit targets only", "basis": "Two calibrated temperatures at supported sample ages. Tissue mapping still required."},
            {"claim": "Moneyberg low load", "status": "calibration-exposed FW", "basis": "Cp was fitted to low-load final FW."},
            {"claim": "Moneymaker shade", "status": "reported contrast only", "basis": "Predecessor Cp estimated. The 25% and 23% descriptions differ and matched inputs are absent."},
            {"claim": "Independent dynamic prediction", "status": "none admitted", "basis": "A matched, independently admitted forcing and endpoint study is needed."},
            {"claim": "Exact original named runs", "status": "unsupported", "basis": "Published listing and example data do not establish the executed run identity."},
            {"claim": "A2-014", "status": "separate source hold", "basis": "Supporting Method S1, nine equations, and matched drivers are unavailable."},
        ],
        "within_fit_support": windows,
        "other_claim_evidence": {key: value for key, value in forcing["comparisons"].items() if key not in FITTED_DATES},
    }
    payloads = {"evidence.json": json_bytes(evidence), "index.html": render_report(evidence)}
    generator = Path(__file__).read_text(encoding="utf-8").encode("utf-8")
    payloads["manifest.json"] = json_bytes({
        "format": "cropsim-w4-full-fruit-evidence-manifest/1",
        "input_revision": input_revision,
        "contract_inputs": contract_inputs,
        "source_artifacts": artifact_rows,
        "generator": {"path": f"{LANE}/evidence_report.py", "newline": "LF", **fingerprint(generator)},
        "outputs": [{"path": name, **fingerprint(data)} for name, data in payloads.items()],
    })
    return payloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd(), help="Git tree containing the input revision")
    parser.add_argument("--input-revision", required=True, help="exact W4-77 contract input commit")
    parser.add_argument("--source-root", required=True, type=Path, help="retained workspace containing literature/")
    parser.add_argument("--output-dir", required=True, type=Path, help="new directory for the three evidence files")
    args = parser.parse_args()
    try:
        payloads = create_payloads(args.repo_root, args.input_revision, args.source_root)
        publish_bundle(args.output_dir, payloads)
    except (EvidenceError, KeyError, TypeError, AttributeError) as error:
        print(f"Evidence input error: {error}", file=sys.stderr)
        return 2
    except (OSError, UnicodeError) as error:
        print(f"Evidence file error: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
