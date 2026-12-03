#!/usr/bin/env python3
"""Serial W4 experiment planner, launcher and raw evidence custodian."""

import argparse
import ctypes
import errno
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import uuid
import zlib
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath

BASE_SHA = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"
CASE_ID = re.compile(r"CTRLPLANT-(REF|SHA|LOD)-D([01])S([01])")
SHA = re.compile(r"[a-f0-9]{64}")
REVISION = re.compile(r"[a-f0-9]{40}")
ARRAYS = {"days", "snapshots", "daily_hashes"}
CONTROLLED_RUN = "cropsim-w4-controlled-run-1"
CONTROLLED_INPUT = "cropsim-w4-controlled-scenario-1"
PLANT_RUN = "cropsim-w4-plant-run-1"
HORIZON = 80
REPORT_SCOPE = "process, identity, committed evidence, and named runner checks"
MAX_RECORD = 256 * 1024 * 1024
MAX_COMPACT_FIXTURE = 16 * 1024 * 1024
BLOCK_BYTES = 1024 * 1024
GIB = 1024 ** 3
DEFAULT_DISK_BUDGET_GB = 10
DISK_METADATA_MARGIN = 2 * BLOCK_BYTES
NATIVE_WRITE_MARGIN = 32 * BLOCK_BYTES
FULL_RAW_ESTIMATE = {1: 64_000_000, 4: 600_000_000, 5: 2_000_000_000}
ARCHIVE_FRACTION_ESTIMATE = 0.05
PILOT_CASE = "CTRLPLANT-REF-D1S1"
CANONICAL_CASE_IDS = {
    f"CTRLPLANT-{treatment}-D{demand}S{source}"
    for treatment in ("REF", "SHA", "LOD") for demand in range(2) for source in range(2)
}
DAY_EXTRAS = {
    "source_rule", "incident_par_mj_m2", "beer_intercepted_par_mj_per_plant",
    "beer_model_gross_ch2o_mg", "leaf_model_gross_ch2o_mg", "beer_opening_lamina_area_m2",
}


class EvidenceError(ValueError):
    """Malformed, mismatched or unsafe evidence."""


class DiskBudgetError(EvidenceError):
    """The configured budget or available volume space cannot cover a write."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def _pairs(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON object key")
    return result


def _bad_constant(value):
    raise EvidenceError(f"nonfinite JSON constant {value}")


def _decode(raw):
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_bad_constant)


def _read_small(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_COMPACT_FIXTURE + 1)
    require(len(raw) <= MAX_COMPACT_FIXTURE, f"oversized metadata or compact fixture: {path}")
    return _decode(raw)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_path(root, relative):
    """Resolve a portable experiment-relative path, rejecting in-root aliases."""
    require(isinstance(relative, str) and relative and "\\" not in relative, "invalid relative path")
    parts = relative.split("/")
    require(all(
        part not in {"", ".", ".."} and not part.endswith((".", " "))
        and ":" not in part and not PureWindowsPath(part).is_reserved() for part in parts
    ), f"unsafe relative path: {relative}")
    candidate = root.joinpath(*parts)
    require(candidate.resolve() == candidate, f"path alias or escape: {relative}")
    return candidate


def _emit_field(field, index, raw, raw_fields):
    return field, index, raw if field in raw_fields else _decode(raw)


def _line(stream):
    line = stream.readline(MAX_RECORD + 1)
    require(len(line) <= MAX_RECORD, "oversized JSON line")
    return line


def _pretty_bundle(stream, raw_fields, seen):
    """Split indent-2 native JSON at the root and root-array record boundaries."""
    line = _line(stream)
    while line.rstrip() != b"}":
        match = re.fullmatch(rb'  "([a-z0-9_]+)": (.+?)(\r?\n)?', line)
        require(match is not None, "malformed native root field or truncated bundle")
        key = match[1].decode("ascii")
        require(key not in seen, f"duplicate bundle field {key}")
        seen.add(key)
        first = match[2]
        if key in ARRAYS:
            if first.rstrip(b",") == b"[]":
                line = _line(stream)
                require(first.endswith(b",") == (line.rstrip() != b"}"), f"bad root delimiter after {key}")
                continue
            require(first == b"[", f"{key} must be a native record array")
            index = 0
            line = _line(stream)
            while line.rstrip(b"\r\n") not in {b"  ]", b"  ],"}:
                require(line.startswith(b"    ") and not line.startswith(b"     "),
                        f"malformed or truncated {key} record")
                record = bytearray(line[4:].rstrip(b"\r\n"))
                if record in (b"{", b"["):
                    end = b"    }" if record == b"{" else b"    ]"
                    while True:
                        chunk = _line(stream)
                        require(chunk.startswith(b"    "), f"unterminated {key} record")
                        record.extend(b"\n")
                        record.extend(chunk[4:].rstrip(b"\r\n"))
                        require(len(record) <= MAX_RECORD, f"oversized {key} record")
                        if chunk.rstrip(b"\r\n") in {end, end + b","}:
                            break
                had_comma = record.endswith(b",")
                if had_comma:
                    del record[-1:]
                yield _emit_field(key, index, bytes(record), raw_fields)
                del record
                index += 1
                line = _line(stream)
                require(had_comma == (line.rstrip(b"\r\n") not in {b"  ]", b"  ],"}),
                        f"bad record delimiter in {key}")
            had_comma = line.rstrip(b"\r\n").endswith(b",")
        else:
            record = bytearray(first)
            if record in (b"{", b"["):
                end = b"  }" if record == b"{" else b"  ]"
                while True:
                    chunk = _line(stream)
                    require(chunk.startswith(b"  "), f"unterminated bundle field {key}")
                    record.extend(b"\n")
                    record.extend(chunk[2:].rstrip(b"\r\n"))
                    require(len(record) <= MAX_RECORD, f"oversized bundle field {key}")
                    if chunk.rstrip(b"\r\n") in {end, end + b","}:
                        break
            had_comma = record.endswith(b",")
            if had_comma:
                del record[-1:]
            yield _emit_field(key, None, bytes(record), raw_fields)
        line = _line(stream)
        require(had_comma == (line.rstrip() != b"}"), f"bad root delimiter after {key}")
    require(not stream.read(1024).strip() and not stream.read(1), "unexpected bytes after root object")


def iter_bundle(path, raw_fields=(), *, _fields=None):
    """Yield (top-level field, zero-based array index or None, record).

    The native dump(2) path holds a bounded single record in memory, even for
    multi-GB bundles. Raw fields preserve native JSON number and string tokens.
    Compact fixtures have a separate small-input limit.
    """
    path = Path(path)
    seen = set() if _fields is None else _fields
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    with opener(path, "rb") as stream:
        if stream.read(2) == b"{\n":
            yield from _pretty_bundle(stream, frozenset(raw_fields), seen)
            return
        stream.seek(0)
        if stream.read(3) == b"{\r\n":
            yield from _pretty_bundle(stream, frozenset(raw_fields), seen)
            return
        stream.seek(0)
        raw = stream.read(MAX_COMPACT_FIXTURE + 1)
    require(len(raw) <= MAX_COMPACT_FIXTURE, "large bundle is not in the native indent-2 format")
    # raw_decode provides original token spans for small non-native encodings.
    decoder = json.JSONDecoder(object_pairs_hook=_pairs, parse_constant=_bad_constant)
    source = raw.decode("utf-8")
    root = re.match(r"[ \t\r\n]*\{[ \t\r\n]*", source)
    require(root is not None, "bundle must be a JSON object")
    index = root.end()
    if source[index:index + 1] == "}":
        require(not source[index + 1:].strip(), "unexpected bytes after root object")
        return
    colon = re.compile(r"[ \t\r\n]*:[ \t\r\n]*")
    delimiter = re.compile(r"[ \t\r\n]*([,}\]])[ \t\r\n]*")
    array_start = re.compile(r"\[[ \t\r\n]*")
    while True:
        field, value_start = decoder.raw_decode(source, index)
        require(isinstance(field, str) and field not in seen, "invalid or duplicate bundle field")
        seen.add(field)
        separator = colon.match(source, value_start)
        require(separator is not None, f"missing separator after {field}")
        value_start = separator.end()
        if field in ARRAYS:
            start = array_start.match(source, value_start)
            require(start is not None, f"{field} must be a record array")
            index = start.end()
            if source[index:index + 1] == "]":
                index += 1
            else:
                item_index = 0
                while True:
                    item, item_end = decoder.raw_decode(source, index)
                    yield field, item_index, (source[index:item_end].encode("utf-8") if field in raw_fields else item)
                    stop = delimiter.match(source, item_end)
                    require(stop is not None and stop[1] in ",]", f"bad record delimiter in {field}")
                    index = stop.end()
                    if stop[1] == "]":
                        break
                    item_index += 1
        else:
            value, index = decoder.raw_decode(source, value_start)
            yield field, None, source[value_start:index].encode("utf-8") if field in raw_fields else value
        stop = delimiter.match(source, index)
        require(stop is not None and stop[1] in ",}", f"invalid delimiter after {field}")
        index = stop.end()
        if stop[1] == "}":
            require(index == len(source), "unexpected bytes after root object")
            return


def _same_value(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(_same_value(actual[k], expected[k]) for k in actual)
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(_same_value(a, b) for a, b in zip(actual, expected, strict=True))
    if isinstance(actual, float):
        return math.isfinite(actual) and actual.hex() == expected.hex()
    return actual == expected


def _native_digest(raw):
    lexemes = re.compile(rb'"(?:[^"\\]|\\.)*"|[ \t\r\n]+')
    compact = lexemes.sub(lambda match: match[0] if match[0].startswith(b'"') else b"", raw)
    return hashlib.sha256(compact).hexdigest()


def _case_key(case_id, depth):
    return f"{case_id}-depth-{depth}"


def _reference(case_id):
    return case_id.replace("-LOD-", "-REF-")


def _run_id(case_id, depth, label):
    return f"{_case_key(case_id, depth)}--{label}"


def _case_root(input_root, cases, depths):
    root = Path(input_root).resolve(strict=True)
    manifest = _read_small(safe_path(root, "manifest.json"))
    require(manifest["schema_version"] == "controlled-cases-1", "unknown case manifest version")
    require(manifest["base_file_sha256"] == BASE_SHA and manifest["base_revision"] == "b8fa660",
            "wrong case-manifest ancestry")
    require(manifest.get("synthetic") is False, "case manifests must declare canonical input")
    requested_cases = set(cases) if cases is not None else set()
    requested_depths = set(depths) if depths is not None else set()
    require(cases is None or requested_cases and all(CASE_ID.fullmatch(c) for c in requested_cases),
            "unknown case IDs")
    require(depths is None or requested_depths and all(type(depth) is int for depth in requested_depths)
            and requested_depths <= {1, 4, 5}, "unknown optical depths")
    index = {}
    source_paths = set()
    for item in manifest["cases"]:
        case_id, depth = item["case_id"], item["depth"]
        match = CASE_ID.fullmatch(case_id)
        require(match and type(depth) is int and depth in {1, 4, 5}, "invalid case identity")
        require((case_id, depth) not in index, f"duplicate case and depth: {case_id}/{depth}")
        require(item["demand_rule"] == ("absolute-headroom", "daily-increment")[int(match[2])]
                and item["source_rule"] == ("linear-beer-quantum-slope", "patch-leaf-response")[int(match[3])],
                f"manifest selector mismatch: {case_id}")
        source = safe_path(root, item["input_path"])
        require(source not in source_paths, f"input path shared by multiple cases: {source}")
        source_paths.add(source)
        require(SHA.fullmatch(item["input_raw_sha256"]), f"invalid input SHA-256: {case_id}")
        index[case_id, depth] = item
    if requested_cases and requested_depths:
        require(all((case_id, depth) in index for case_id in requested_cases for depth in requested_depths),
                "selected case/depth combination absent from the input manifest")
    selected = [(case_id, depth) for case_id, depth in index
                if (not requested_cases or case_id in requested_cases)
                and (not requested_depths or depth in requested_depths)]
    require(selected and (not requested_cases or {case_id for case_id, _ in selected} == requested_cases)
            and (not requested_depths or {depth for _, depth in selected} == requested_depths),
            "selected case or depth absent from the input manifest")
    ordered = sorted(selected, key=lambda value: (value[1], value[0]))
    preflights = {(_reference(case_id), depth) for case_id, depth in selected if "-LOD-" in case_id}
    preflights.update((case_id, depth) for case_id, depth in selected if "-REF-" in case_id)
    require(preflights <= index.keys(), "matched REF descriptor is missing; generate matching REF and LOD inputs")
    used = sorted(set(selected) | preflights, key=lambda value: (value[1], value[0]))
    for key in used:
        item = index[key]
        path = safe_path(root, item["input_path"])
        require(digest(path) == item["input_raw_sha256"], f"raw input hash mismatch: {path}")
        scenario = _read_small(path)
        expected = {"case_id": key[0], "format": CONTROLLED_INPUT,
                    "demand_rule": item["demand_rule"], "source_rule": item["source_rule"]}
        require(all(scenario[k] == v for k, v in expected.items())
                and _same_value(scenario["initial"]["subdivision_depth"], key[1])
                and len(scenario["days"]) == HORIZON, f"manifest and scenario differ: {path}")
    return root, manifest, [index[key] for key in used], ordered, sorted(preflights, key=lambda value: (value[1], value[0]))


def _recipe(selected, preflights, cross):
    runs = []

    def add(case_id, depth, label, mode, target, deps=(), checkpoint=None, boundary=None, from_day=None):
        run_id = _run_id(case_id, depth, label)
        runs.append({
            "run_id": run_id, "case_id": case_id, "depth": depth,
            "mode": mode, "target_day": target, "depends_on": list(deps),
            "checkpoint_run_id": checkpoint, "boundary": boundary, "from_day": from_day,
            "optional": mode == "cross-compiler", "status": "planned",
        })
        return run_id

    for case_id, depth in preflights:
        add(case_id, depth, "preflight", "preflight", 27)
    for case_id, depth in selected:
        preflight = _run_id(_reference(case_id), depth, "preflight")
        deps = [preflight] if "-LOD-" in case_id or "-REF-" in case_id else []
        direct = add(case_id, depth, "direct", "direct", HORIZON, deps)
        add(case_id, depth, "repeat", "repeat", HORIZON, [direct])
        for day, boundary in ((0, "day-0"), (25, "fruit-set"), (27, "before-removal"),
                              (28, "after-removal"), (None, "ripening"), (80, "horizon")):
            label = f"{boundary}-checkpoint"
            prefix = direct if day == HORIZON else add(case_id, depth, label, "checkpoint", day, [direct],
                                                       boundary=boundary)
            add(case_id, depth, f"{boundary}-noop", "noop", day, [direct, prefix] if prefix != direct else [direct],
                prefix, boundary, day)
            if day != HORIZON:
                target = HORIZON if day == 27 else (day + 1 if day is not None else None)
                add(case_id, depth, f"{boundary}-continuation", "continuation", target, [direct, prefix],
                    prefix, boundary, day)
        if case_id.endswith("D1S1"):
            add(case_id, depth, "plant-v1", "plant-v1", HORIZON, [direct])
        if cross:
            add(case_id, depth, "cross-compiler", "cross-compiler", HORIZON, [direct])
    return runs


def _raw_estimate(depth, day):
    # Historical prefixes were smaller than final bundles. Linear growth is a
    # planning estimate, not a byte limit on the next native trajectory.
    return max(2_000_000, FULL_RAW_ESTIMATE[depth] * day // HORIZON)


def _storage_estimate(runs):
    distinct = set()
    scratch = 0
    raw_without_dedup = 0
    for run in runs:
        day = run["target_day"]
        if day is None:
            day = 70 + (run["mode"] == "continuation")
        depth = run["depth"]
        output = _raw_estimate(depth, day)
        raw_without_dedup += output
        checkpoint = run["from_day"]
        if checkpoint is None and run["checkpoint_run_id"] is not None:
            checkpoint = 70
        scratch = max(scratch, output + (_raw_estimate(depth, checkpoint) if checkpoint is not None else 0))
        if run["mode"] not in {"repeat", "noop"}:
            variant = run["mode"] if run["mode"] in {"plant-v1", "cross-compiler"} else "controlled"
            distinct.add((run["case_id"], depth, day, variant))
    distinct_raw = sum(_raw_estimate(depth, day) for _, depth, day, _ in distinct)
    estimated_archived = math.ceil(distinct_raw * ARCHIVE_FRACTION_ESTIMATE)
    return {"distinct_bundle_count_estimate": len(distinct),
            "uncompressed_without_dedup_estimate_bytes": raw_without_dedup,
            "distinct_uncompressed_estimate_bytes": distinct_raw,
            "retained_archive_estimate_bytes": estimated_archived,
            "archive_fraction_estimate": ARCHIVE_FRACTION_ESTIMATE,
            "temporary_scratch_estimate_bytes": scratch,
            "working_peak_estimate_bytes": estimated_archived + scratch}


def plan_experiment(input_root, cases=None, depths=None, *, cross=False, synthetic=False, pilot_first=False):
    """Plan selected cells plus matching REF preflights, with no executable."""
    _, source, descriptors, selected, preflights = _case_root(input_root, cases, (1,) if depths is None else depths)
    recipe = _recipe(selected, preflights, cross)
    pilot = None
    if pilot_first:
        selected_depths = {depth for _, depth in selected}
        require(len(selected_depths) == 1 and {case_id for case_id, _ in selected} == CANONICAL_CASE_IDS,
                "--pilot-first requires all twelve canonical cases at a single depth")
        pilot_depth = next(iter(selected_depths))
        pilot_runs = [run for run in recipe if (run["case_id"], run["depth"]) == (PILOT_CASE, pilot_depth)]
        pilot_ids = [run["run_id"] for run in pilot_runs]
        recipe = pilot_runs + [run for run in recipe if run["run_id"] not in pilot_ids]
        pilot = {"case_id": PILOT_CASE, "depth": pilot_depth, "run_ids": pilot_ids}
    return {
        "schema_version": "controlled-experiment-1", "synthetic": synthetic,
        "build": None, "cross_build": None,
        "base_file_sha256": source["base_file_sha256"], "base_revision": source["base_revision"],
        "cases": descriptors, "selected_cases": [{"case_id": cid, "depth": depth} for cid, depth in selected],
        "plan": recipe, "runs": recipe.copy(), "case_artifacts": {}, "pilot": pilot,
        "receipt_sha256": {}, "history": [], "storage_plan": _storage_estimate(recipe),
        "cross_compiler_requested": cross,
    }


def _close(actual, expected):
    return (type(actual) in {int, float} and type(expected) in {int, float}
            and math.isfinite(actual) and math.isfinite(expected)
            and abs(actual - expected) <= 1e-10 + 1e-10 * max(abs(actual), abs(expected)))


def _organs(snapshot):
    organs = {organ["id"]: organ for organ in snapshot["organs"]}
    require(len(organs) == len(snapshot["organs"]), "duplicate organ ID")
    return organs


def _preflight(snapshot, set_days):
    organs = _organs(snapshot)
    fruit, truss = organs[34], organs[18]
    required = {"id": 34, "kind": "fruit", "parent_id": 18, "axis_id": 0, "rank": 6,
                "slot": 1, "birth_day": 25, "attached": True, "ripe": False, "removal_day": None}
    require(all(_same_value(fruit[k], v) for k, v in required.items())
            and set_days == [25], "fruit 34 is not the expected green day-25 set at day 27")
    require(truss["kind"] == "truss_support" and truss["rank"] == 6 and truss["axis_id"] == 0
            and truss["attached"] is True, "missing attached first main truss")
    lineage = []
    ancestor = fruit
    while ancestor["parent_id"] != 0:
        parent = organs[ancestor["parent_id"]]
        require(parent["id"] < ancestor["id"] and parent["attached"] is True
                and parent["axis_id"] == 0, "invalid fruit 34 lineage")
        lineage.append(parent["id"])
        ancestor = parent
    stem = organs[truss["parent_id"]]
    require(stem["kind"] == "internode" and stem["rank"] == 6 and ancestor["kind"] == "internode",
            "first truss is not attached to the expected main internode lineage")
    require(all(o["id"] == 34 for o in organs.values() if o["parent_id"] == 18 and o["slot"] == 1),
            "fruit 34 slot has duplicate occupants")
    cursor = [row for row in snapshot["trusses"] if row["truss_id"] == 18]
    require(len(cursor) == 1 and cursor[0]["issued_fruit_slots"] >= 1, "missing issued-fruit slot")
    mass = fruit["structural_dm_mg"]
    reserve = snapshot["reserve_ch2o_mg"]
    require(type(mass) in {int, float} and math.isfinite(mass) and mass > 0
            and type(reserve) in {int, float} and math.isfinite(reserve) and reserve >= 0,
            "fruit 34 opening mass or reserve is invalid")
    return {"day": 27, "fruit": required, "lineage": lineage, "fruit_dm_mg": mass,
            "reserve_ch2o_mg": reserve, "issued_fruit_slots": cursor[0]["issued_fruit_slots"]}


def _lod_export(day, opening, preflight):
    events = [event for event in day["events"] if event["kind"] in
              {"thin_fruit", "prune_leaf", "harvest_ripe_fruit"}]
    require(len(events) == 1 and events[0]["kind"] == "thin_fruit" and events[0]["organ_id"] == 34,
            "LOD did not thin fruit 34 exactly once on day 28")
    fruit = preflight["fruit_dm_mg"]
    reserve = preflight["reserve_ch2o_mg"]
    standing = [organ for organ in opening["organs"] if organ["attached"]]
    total = math.fsum(organ["structural_dm_mg"] for organ in standing)
    share = reserve * fruit / total
    event = events[0]
    exported = day["ledger"]["management"]
    require(_close(event["exported_structural_dm_mg"], fruit)
            and event["exported_structural_dm_mg"] > 0
            and _close(event["exported_reserve_ch2o_mg"], share)
            and (event["exported_reserve_ch2o_mg"] > 0 if share else event["exported_reserve_ch2o_mg"] == 0)
            and _close(exported["structure"]["fruit_dm_mg"], fruit)
            and _close(exported["reserve_ch2o_mg"], share)
            and _close(day["opening_reserve_ch2o_mg"], reserve)
            and _close(day["post_management_reserve_ch2o_mg"], reserve - share),
            "LOD export does not equal prior stock and attributed reserve")
    rates = {"internode": .015, "truss_support": .015, "root": .01,
             "fruit": .01, "cotyledon": .03, "leaf": .03}
    history = opening["relative_growth_rates_per_day"]
    activity = -math.expm1(-33 * math.fsum(history) / 5)
    expected = math.fsum(o["structural_dm_mg"] * rates[o["kind"]] for o in standing if o["id"] != 34)
    expected *= 2 ** ((21 - 25) / 10) * activity
    require(_close(day["maintenance_requested_ch2o_mg"], expected),
            "day-28 maintenance differs from the post-thinning opening basis")
    return {"day": 28, "organ_id": 34, "fruit_dm_mg": event["exported_structural_dm_mg"],
            "reserve_ch2o_mg": event["exported_reserve_ch2o_mg"], "opening_fruit_count_debit": 1}


def _lod_tombstone(snapshot, preflight):
    organs = _organs(snapshot)
    fruit = organs[34]
    require(fruit["attached"] is False and fruit["removal_day"] == 28 and fruit["ripe"] is False
            and fruit["structural_dm_mg"] == 0 and fruit["parent_id"] == 18 and fruit["slot"] == 1
            and _close(fruit["exported_structural_dm_mg"], preflight["fruit_dm_mg"]),
            "fruit 34 tombstone differs from the day-28 export")
    require(all(o["id"] == 34 for o in organs.values() if o["parent_id"] == 18 and o["slot"] == 1),
            "fruit 34 slot was reused")
    return fruit


def _validate_build(native, build, controlled):
    git_hash = native["git_hash"]
    match = re.fullmatch(r"(?:.*-g)?([a-f0-9]{12,40})", git_hash)
    require(match and build["source_revision"].startswith(match[1])
            and type(native["git_dirty"]) in {bool, int} and native["git_dirty"] == 0,
            "bundle source revision differs or build is dirty")
    require(native["compiler"] == build["compiler"], "bundle compiler differs from the declared build")
    if controlled:
        require(isinstance(native["nlohmann_json_version"], str)
                and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", native["nlohmann_json_version"]),
                "missing native serializer version")


def _inspect_bundle(path, expected, target, build, mode):
    controlled = mode != "plant-v1"
    is_lod = target >= 28 and expected["days"][27]["events"] == [{"kind": "thin_fruit", "organ_id": 34}]
    check_preflight = mode == "preflight" or is_lod
    fields = {}
    fingerprints = {field: [] for field in ARRAYS}
    set_days = []
    first_ripe = None
    closing = None
    opening = None
    day_28 = None
    tombstone = None
    root_fields = set()
    for field, index, raw in iter_bundle(path, raw_fields=ARRAYS | {"scenario"}, _fields=root_fields):
        if index is None:
            fields[field] = raw
            continue
        fingerprints[field].append(hashlib.sha256(raw).hexdigest())
        value = _decode(raw)
        day = index + (field == "days")
        if field == "daily_hashes":
            require(isinstance(value, list) and len(value) == 16
                    and all(type(byte) is int and 0 <= byte <= 255 for byte in value),
                    f"invalid biology hash at day {day}")
        else:
            require(_same_value(value["day"], day), f"out of order {field} at day {day}")
        if field == "snapshots":
            if check_preflight and day == 27:
                opening = value
            if is_lod and day >= 28:
                require(opening is not None, "missing LOD opening snapshot")
                # The day arrays may follow the snapshots. The mass in this
                # check comes from the untouched day-27 stock.
                current = _lod_tombstone(value, {"fruit_dm_mg": _organs(opening)[34]["structural_dm_mg"]})
                if tombstone is None:
                    tombstone = current
                else:
                    require(_same_value(tombstone, current), "fruit 34 tombstone changed after removal")
            closing = value
        if field == "days":
            for event in value["events"]:
                kind = event["kind"]
                if kind == "ripe" and first_ripe is None:
                    first_ripe = day
                if kind == "fruit_set" and event["organ_id"] == 34:
                    set_days.append(day)
                if kind in {"thin_fruit", "prune_leaf", "harvest_ripe_fruit"}:
                    require(is_lod and day == 28 and kind == "thin_fruit" and event["organ_id"] == 34,
                            f"unexpected opening management event in day {day}")
                if is_lod and day >= 28 and event["organ_id"] == 34:
                    require(day == 28 and kind == "thin_fruit", "fruit 34 received a post-removal event")
            if is_lod and day >= 28:
                require(all(g["organ_id"] != 34 or all(g[k] == 0 for k in
                            ("eligible_gain_dm_mg", "demand_ch2o_mg", "allocation_ch2o_mg", "structural_gain_dm_mg"))
                            for g in value["growth"]), "fruit 34 has post-removal demand or growth")
                if day == 28:
                    day_28 = {k: v for k, v in value.items() if k not in {"opening_patches", "intervals", "growth"}}
                    require(all(row["leaf_id"] != 34 for row in value["opening_patches"])
                            and all(row["leaf_id"] != 34 for interval in value["intervals"] for row in interval["patches"]),
                            "removed fruit participates in day-28 source")
        del value, raw

    envelope = ARRAYS | {"format", "scenario", "committed_day", "closing_state", "implementation"}
    if controlled:
        envelope |= {"case_id", "case_sha256", "demand_rule", "source_rule", "forcing_horizon", "subdivision_depth"}
    require(root_fields == envelope, "unexpected or missing bundle envelope fields")
    check_sizes = {"snapshots": target + 1, "daily_hashes": target + 1, "days": target}
    require(all(len(fingerprints[field]) == count for field, count in check_sizes.items()),
            "truncated or excessive committed prefix records")
    require(fields["format"] == (CONTROLLED_RUN if controlled else PLANT_RUN), "wrong bundle format")
    require(_same_value(fields["committed_day"], target), "wrong committed horizon")
    scenario = _decode(fields["scenario"])
    require(_same_value(scenario, expected), "embedded scenario differs from archived input")
    require(_same_value(fields["closing_state"], closing), "closing state differs from last snapshot")
    native = fields["implementation"]["build"]
    _validate_build(native, build, controlled)
    case_sha = None
    if controlled:
        for key in ("case_id", "demand_rule", "source_rule"):
            require(fields[key] == expected[key], f"bundle {key} mismatch")
        require(_same_value(fields["subdivision_depth"], expected["initial"]["subdivision_depth"])
                and _same_value(fields["forcing_horizon"], HORIZON), "bundle depth or forcing horizon mismatch")
        implementation = fields["implementation"]
        require(implementation["profile_revision"] == 1 and implementation["base_file_sha256"] == BASE_SHA
                and implementation["base_revision"] == "b8fa660"
                and implementation["hash_policy"]["case"] == "sha256-nlohmann-json-compact-utf8-v1"
                and implementation["hash_policy"]["biology"] == "xxh3-128-nlohmann-json-compact-le-bytes-v1",
                "wrong bundle ancestry or hash policy")
        case_sha = fields["case_sha256"]
        require(case_sha == _native_digest(fields["scenario"]), "native parsed-case digest mismatch")
    evidence = {"fingerprints": fingerprints, "first_ripe_day": first_ripe,
                "case_sha256": case_sha, "closing": closing, "implementation": fields["implementation"]}
    if check_preflight:
        evidence["preflight"] = _preflight(opening, set_days)
    if is_lod:
        require(day_28 is not None, "missing day-28 opening export")
        evidence["lod_export"] = _lod_export(day_28, opening, evidence["preflight"])
    return evidence


def _prefix_matches(actual, wanted, through):
    for name in ARRAYS:
        count = through + (name != "days")
        require(actual[name][:count] == wanted[name][:count], f"replay or REF/LOD prefix mismatch: {name}")


def _recursive_compare(actual, expected, *, tolerant, path):
    if type(actual) is float and type(expected) is float and tolerant:
        require(_close(actual, expected), f"continuous divergence at {path}")
    elif type(actual) is dict and type(expected) is dict:
        require(actual.keys() == expected.keys(), f"field divergence at {path}")
        for key in actual:
            _recursive_compare(actual[key], expected[key], tolerant=tolerant, path=f"{path}.{key}")
    elif type(actual) is list and type(expected) is list:
        require(len(actual) == len(expected), f"record-count divergence at {path}")
        for i, (a, b) in enumerate(zip(actual, expected, strict=True)):
            _recursive_compare(a, b, tolerant=tolerant, path=f"{path}[{i}]")
    else:
        require(_same_value(actual, expected), f"discrete or exact-value divergence at {path}")


def _compare_bundles(path, reference, *, plant):
    fields = {"days", "snapshots", "daily_hashes"} if plant else {"days", "snapshots"}
    for left, right in zip(
        (row for row in iter_bundle(path) if row[0] in fields),
        (row for row in iter_bundle(reference) if row[0] in fields),
        strict=True,
    ):
        field, index, actual = left
        require(left[:2] == right[:2], "record order differs in comparison bundles")
        expected = right[2]
        if plant and field == "days":
            require(DAY_EXTRAS <= expected.keys(), "controlled diagnostics lack expected source fields")
            expected = {key: value for key, value in expected.items() if key not in DAY_EXTRAS}
        _recursive_compare(actual, expected, tolerant=not plant, path=f"{field}[{index}]")


def _plant_scenario(scenario):
    result = {key: value for key, value in scenario.items() if key not in {"case_id", "demand_rule", "source_rule"}}
    result["format"] = "cropsim-w4-plant-scenario-1"
    result["model_profile"] = {"id": "twiggy-red-determinate-inventory", "version": 1}
    result["provenance"] = {key: value for key, value in scenario["provenance"].items()
                            if key not in {"/case_id", "/demand_rule", "/source_rule"}}
    return result


def _write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _update_manifest(root, manifest):
    temp = root / f".manifest-{uuid.uuid4().hex}.tmp"
    _write_json(temp, manifest)
    os.replace(temp, safe_path(root, "manifest.json"))


def _publish_json(path, value):
    temp = path.with_name(f".{path.name}-{uuid.uuid4().hex}.tmp")
    _write_json(temp, value)
    _publish_new(temp, path)


def _publish_new(temp, path):
    if os.name == "nt":
        os.rename(temp, path)
    else:
        os.link(temp, path)
        temp.unlink()


def _create_or_update_manifest(root, manifest):
    path = safe_path(root, "manifest.json")
    if path.exists():
        _update_manifest(root, manifest)
    else:
        _publish_json(path, manifest)


@contextmanager
def _exclusive(root, wait_seconds=0):
    path = safe_path(root, ".runner.lock")
    with path.open("a+b") as lock:
        require(path.stat().st_nlink == 1, "runner lock is aliased")
        lock.seek(0)
        deadline = time.monotonic() + wait_seconds
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK) or time.monotonic() >= deadline:
                    raise EvidenceError("experiment root already locked by another runner") from exc
                time.sleep(.1)
        yield


def _artifact(root, path):
    relative = path.relative_to(root).as_posix()
    path = safe_path(root, relative)
    require(path.is_file() and path.stat().st_nlink == 1, f"missing or aliased artifact: {relative}")
    return {"path": relative, "sha256": digest(path), "size_bytes": path.stat().st_size}


def _verified_artifact(root, description):
    path = safe_path(root, description["path"])
    if "compression" in description:
        verify_bundle_archive(path, description)
    else:
        require(_artifact(root, path) == description, f"artifact digest or size mismatch: {path}")
    return path


def _read_archive(path, artifact, writer=None):
    require(artifact["compression"] == "gzip" and SHA.fullmatch(artifact["raw_sha256"])
            and type(artifact["raw_size_bytes"]) is int and artifact["raw_size_bytes"] >= 0
            and type(artifact["size_bytes"]) is int and artifact["size_bytes"] >= 0
            and SHA.fullmatch(artifact["sha256"]), "invalid gzip artifact description")
    require(path.is_file() and path.stat().st_nlink == 1
            and path.stat().st_size == artifact["size_bytes"] and digest(path) == artifact["sha256"],
            f"stored archive artifact digest or size mismatch: {path}")
    raw_hash = hashlib.sha256()
    length = 0
    try:
        with gzip.open(path, "rb") as stream:
            while block := stream.read(BLOCK_BYTES):
                length += len(block)
                require(length <= artifact["raw_size_bytes"], f"archive expands beyond declared raw size: {path}")
                raw_hash.update(block)
                if writer is not None:
                    writer.write(block)
    except (OSError, EOFError, zlib.error) as exc:
        if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
            raise
        raise EvidenceError(f"unreadable gzip bundle: {path}: {exc}") from exc
    require(length == artifact["raw_size_bytes"] and raw_hash.hexdigest() == artifact["raw_sha256"],
            f"archive raw digest or size mismatch: {path}")


def verify_bundle_archive(path, artifact):
    """Verify both the stored gzip bytes and the complete original bundle."""
    path = Path(path)
    require(path.name == f"{artifact['raw_sha256']}.csrun.gz", f"wrong content-addressed archive name: {path}")
    _read_archive(path, artifact)


class _BoundedWriter:
    def __init__(self, stream, byte_limit):
        self.stream = stream
        self.remaining = byte_limit

    def write(self, block):
        if len(block) > self.remaining:
            raise DiskBudgetError("insufficient remaining budget to store or restore the complete gzip bundle")
        count = self.stream.write(block)
        self.remaining -= count
        return count

    def flush(self):
        self.stream.flush()


def _restore_bundle(path, artifact, destination, byte_limit):
    # This file is created exclusively for the current process or explicitly
    # requested retrieval. Remove only an incomplete new copy.
    with destination.open("xb") as stream:
        try:
            _read_archive(path, artifact, _BoundedWriter(stream, byte_limit))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            destination.unlink()
            raise


def restore_bundle_archive(path, artifact, destination):
    """Retrieve original bytes to a new path after validating both identities."""
    path = Path(path)
    require(path.name == f"{artifact['raw_sha256']}.csrun.gz", f"wrong content-addressed archive name: {path}")
    _restore_bundle(path, artifact, Path(destination), artifact["raw_size_bytes"])


def _archive_bundle(root, raw, original, budget, recorded=None):
    parent = safe_path(root, "archives")
    parent.mkdir(exist_ok=True)
    stored = safe_path(root, f"archives/{original['sha256']}.csrun.gz")
    metadata = {"compression": "gzip", "raw_sha256": original["sha256"], "raw_size_bytes": original["size_bytes"]}
    if stored.exists():
        archived = {**_artifact(root, stored), **metadata}
        require(recorded is None or archived == recorded, f"existing archive differs from its receipt: {stored}")
        verify_bundle_archive(stored, archived)
    else:
        require(recorded is None, f"existing receipt archive is missing: {stored}")
        pending = raw.with_name(f".archive-{uuid.uuid4().hex}.tmp")
        limit = budget.available()
        with pending.open("xb") as stream:
            try:
                writer = _BoundedWriter(stream, limit)
                with raw.open("rb") as source, gzip.GzipFile(
                    filename="", mode="wb", fileobj=writer, compresslevel=3, mtime=0,
                ) as compressed:
                    shutil.copyfileobj(source, compressed, length=BLOCK_BYTES)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                pending.unlink()
                raise
        try:
            budget.sample()
            archived = {**_artifact(root, pending), **metadata}
            _read_archive(pending, archived)
            # A same-filesystem move publishes a verified object without clobbering.
            _publish_new(pending, stored)
        except BaseException:
            if pending.exists():
                pending.unlink()
            raise
        archived["path"] = stored.relative_to(root).as_posix()
    # Only the current attempt's newly produced raw staging file is converted.
    raw.unlink()
    return archived


def _copy_input(source, destination):
    with source.open("rb") as reader, destination.open("xb") as writer:
        shutil.copyfileobj(reader, writer, length=1024 * 1024)


def _build(executable, revision, compiler, expected_hash, synthetic):
    require(executable is not None and revision is not None and compiler is not None,
            "execution requires an explicit executable, full source revision and exact compiler string")
    require(REVISION.fullmatch(revision) and compiler.strip() == compiler and compiler,
            "expected a lowercase full git revision and nonempty compiler string")
    executable = Path(executable).resolve(strict=True)
    require(executable.is_file(), f"executable is not a file: {executable}")
    binary_hash = digest(executable)
    require(expected_hash is None or binary_hash == expected_hash, "executable hash differs from host-supplied SHA-256")
    build = {"executable_path": str(executable), "executable_sha256": binary_hash,
             "source_revision": revision, "compiler": compiler}
    if executable.suffix.lower() == ".py":
        require(synthetic, "Python fixture execution requires --synthetic")
        launcher = Path(sys.executable).resolve()
        build["launcher_path"] = str(launcher)
        build["launcher_sha256"] = digest(launcher)
    return build


@contextmanager
def _quiet_child_creation():
    if os.name != "nt":
        yield 0
        return
    kernel = ctypes.windll.kernel32
    old_error_mode = kernel.GetErrorMode()
    kernel.SetErrorMode(old_error_mode | 0x0001 | 0x0002 | 0x8000)
    try:
        yield subprocess.CREATE_NO_WINDOW
    finally:
        kernel.SetErrorMode(old_error_mode)


def _wait_child(child, command, timeout, budget):
    deadline = None if timeout is None else time.monotonic() + timeout
    while True:
        if budget.available() <= budget.native_margin:
            raise DiskBudgetError("native output reached the disk safety margin")
        wait = 0.1 if deadline is None else min(0.1, deadline - time.monotonic())
        if wait <= 0:
            raise subprocess.TimeoutExpired(command, timeout)
        try:
            code = child.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            continue
        if budget.available() <= budget.native_margin:
            raise DiskBudgetError("native output reached the disk safety margin")
        return code


def _invoke(command, stdout, stderr, timeout, cwd, budget):
    start = time.perf_counter()
    exit_code, error = None, None
    with stdout.open("xb") as out, stderr.open("xb") as err:
        try:
            with _quiet_child_creation() as flags:
                child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                         cwd=cwd, creationflags=flags)
            try:
                exit_code = _wait_child(child, command, timeout, budget)
            except (subprocess.TimeoutExpired, KeyboardInterrupt, EvidenceError, OSError) as exc:
                if child.poll() is None:
                    try:
                        child.kill()
                    except OSError:
                        if child.poll() is None:
                            raise
                exit_code = child.wait()
                if isinstance(exc, DiskBudgetError):
                    error = ("disk-budget", str(exc))
                elif isinstance(exc, subprocess.TimeoutExpired):
                    error = ("timeout", "process exceeded the time limit")
                elif isinstance(exc, KeyboardInterrupt):
                    error = ("interrupted", "runner interrupted while waiting for the child")
                else:
                    error = ("disk-monitor", f"could not measure live storage: {exc}")
        except OSError as exc:
            error = ("launch-error", str(exc))
        except KeyboardInterrupt:
            error = ("interrupted", "runner interrupted during child launch")
    return exit_code, time.perf_counter() - start, error


def _base_receipt(run, build, descriptor, synthetic):
    return {
        **run, "schema_version": "controlled-run-receipt-1", "synthetic": synthetic,
        "input_raw_sha256": descriptor["input_raw_sha256"], "case_sha256": None,
        "build": build.copy(), "committed_day": None, "status": "running",
        "validation": {"status": "pending", "scope": REPORT_SCOPE, "checks": []},
        "process": None, "errors": [], "artifacts": {}, "telemetry": _telemetry(),
    }


def _checked(receipt, name, details=None):
    receipt["validation"]["checks"].append({"name": name, "status": "valid", "details": details})


def _failed(receipt, code, message, *, status="failed", validation="invalid"):
    receipt["status"] = status
    receipt["validation"]["status"] = validation
    receipt["errors"].append({"code": code, "message": message})


def _attempt(root, run_id):
    runs = safe_path(root, "runs")
    runs.mkdir(exist_ok=True)
    container = safe_path(root, f"runs/{run_id}")
    container.mkdir(exist_ok=True)
    new = safe_path(root, f"runs/{run_id}/attempt-{uuid.uuid4().hex}")
    new.mkdir()
    return new


def _available(run, completed):
    dependencies = [completed.get(run_id) for run_id in run["depends_on"]]
    invalid = [item["run_id"] for item in dependencies if item and item["validation"]["status"] == "invalid"]
    missing = [run_id for run_id, item in zip(run["depends_on"], dependencies, strict=True)
               if item is None or item["validation"]["status"] == "inconclusive"]
    if invalid:
        return None, ("dependency-failed", f"invalid dependency: {', '.join(invalid)}", "invalid")
    if missing:
        return None, ("dependency-missing", f"missing dependency: {', '.join(missing)}", "inconclusive")
    if run["target_day"] is not None:
        return run["target_day"], None
    direct_id = _run_id(run["case_id"], run["depth"], "direct")
    ripe = completed[direct_id]["first_ripe_day"]
    if ripe is None or (ripe == HORIZON and run["mode"] == "continuation"):
        return None, ("boundary-unavailable", "no eligible observed ripening boundary", "inconclusive")
    return ripe + (run["mode"] == "continuation"), None


def _replay_checks(root, receipt, evidence, output, completed, synthetic):
    case_id, depth, mode, target = (receipt[key] for key in ("case_id", "depth", "mode", "target_day"))
    check_ids = receipt["depends_on"]
    if mode == "direct" and check_ids:
        preflight = completed[check_ids[0]]
        if "-LOD-" in case_id:
            require(preflight["build"].get("native_metadata") == receipt["build"].get("native_metadata"),
                    "REF and LOD use different native build metadata")
            _prefix_matches(evidence["fingerprints"], preflight["record_sha256"], 27)
            require(_same_value(preflight["preflight"], evidence["preflight"]), "REF and LOD opening stock differs")
            _checked(receipt, "matched-ref-prefix-and-exactly-once-opening-export",
                     {"reference_run_id": preflight["run_id"], **evidence["lod_export"]})
        elif "-REF-" in case_id:
            _prefix_matches(evidence["fingerprints"], preflight["record_sha256"], 27)
            _checked(receipt, "ref-preflight-prefix-reproduction", {"reference_run_id": preflight["run_id"]})
    elif mode == "preflight":
        _checked(receipt, "fruit-34-preflight", evidence["preflight"])
    elif mode in {"repeat", "checkpoint", "continuation", "noop", "plant-v1", "cross-compiler"}:
        direct = completed[check_ids[0]]
        if mode in {"repeat", "checkpoint", "continuation", "noop"}:
            require(direct["build"].get("native_metadata") == receipt["build"].get("native_metadata"),
                    "same-build comparison returned different build metadata")
            _prefix_matches(evidence["fingerprints"], direct["record_sha256"], target)
            if mode in {"repeat", "noop"} or target == HORIZON:
                reference = completed[receipt["checkpoint_run_id"]] if mode == "noop" else direct
                actual_raw = receipt["artifacts"]["bundle"]
                reference_raw = reference["artifacts"]["bundle"]
                require(actual_raw["raw_sha256"] == reference_raw["raw_sha256"]
                        and actual_raw["raw_size_bytes"] == reference_raw["raw_size_bytes"],
                        "same-build complete bundle bytes differ")
            _checked(receipt, "same-build-exact-replay",
                     {"reference_run_id": direct["run_id"], "through_day": target})
        else:
            reference = safe_path(root, direct["artifacts"]["bundle"]["path"])
            if mode == "plant-v1":
                native = direct["build"]["native_metadata"]
                projected = {k: v for k, v in native.items() if k != "nlohmann_json_version"}
                require(_same_value(projected, receipt["build"]["native_metadata"]),
                        "plant-v1 and controlled build metadata differ")
                require(_same_value(evidence["implementation"]["resolved_parameters"],
                                    direct["resolved_plant_parameters"]), "plant-v1 resolved vector differs")
            elif not synthetic:
                require(direct["build"]["native_metadata"]["toolchain"] != receipt["build"]["native_metadata"]["toolchain"],
                        "cross-compiler run reports the same toolchain")
                require(_same_value(evidence["implementation"]["resolved_parameters"],
                                    direct["resolved_plant_parameters"])
                        and _same_value(evidence["implementation"]["resolved_source_parameters"],
                                        direct["resolved_source_parameters"]),
                        "cross-compiler resolved parameter vectors differ")
            _compare_bundles(output, reference, plant=mode == "plant-v1")
            _checked(receipt, "plant-v1-exact-projection" if mode == "plant-v1" else "cross-compiler-numeric-discrete",
                     {"reference_run_id": direct["run_id"], "through_day": target})


def _execute_one(root, run, manifest, completed, descriptors, timeout, disk_limit, archives):
    key = _case_key(run["case_id"], run["depth"])
    build = manifest["cross_build"] if run["mode"] == "cross-compiler" else manifest["build"]
    receipt = _base_receipt(run, build, descriptors[key], manifest["synthetic"])
    attempt = _attempt(root, run["run_id"])
    target, blocked = _available(run, completed)
    source = _verified_artifact(root, manifest["case_artifacts"][key])
    receipt["artifacts"]["scenario"] = manifest["case_artifacts"][key]
    if target is not None:
        receipt["target_day"] = target
    if blocked:
        code, message, validation = blocked
        _failed(receipt, code, message, validation=validation)
        return attempt, receipt

    mode = run["mode"]
    scenario = _read_small(source)
    if mode == "plant-v1":
        scenario = _plant_scenario(scenario)
        source = attempt / "plant-v1.json"
        _write_json(source, scenario)
        receipt["artifacts"]["plant_v1_scenario"] = _artifact(root, source)
    checkpoint_id = run["checkpoint_run_id"]
    scratch = None
    if checkpoint_id:
        checkpoint_receipt = completed[checkpoint_id]
        checkpoint = checkpoint_receipt["artifacts"]["bundle"]
        source = safe_path(root, checkpoint["path"])
        receipt["artifacts"]["checkpoint"] = checkpoint
        receipt["from_day"] = checkpoint_receipt["committed_day"]
    executable = Path(build["executable_path"])
    require(digest(executable) == build["executable_sha256"], "executable changed before launch")
    if "launcher_path" in build:
        require(digest(Path(build["launcher_path"])) == build["launcher_sha256"], "fixture launcher changed before launch")
    output = attempt / "result.csrun"
    stdout = attempt / "stdout.txt"
    stderr = attempt / "stderr.txt"
    budget = _DiskBudget(root, attempt, disk_limit, manifest["synthetic"], receipt["telemetry"])
    size = 0 if manifest["synthetic"] else _raw_estimate(run["depth"], target)
    if checkpoint_id:
        size += checkpoint["raw_size_bytes"]
    try:
        budget.reserve(size + budget.native_margin)
        if checkpoint_id:
            scratch = attempt / "checkpoint.input.csrun"
            _restore_bundle(source, checkpoint, scratch, budget.available())
            source = scratch
    except DiskBudgetError as exc:
        _failed(receipt, "disk-budget", str(exc), validation="inconclusive")
        return attempt, receipt
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            _failed(receipt, "disk-budget", str(exc), validation="inconclusive")
        else:
            _failed(receipt, "checkpoint-restore", str(exc))
        return attempt, receipt
    except (ValueError, KeyError, TypeError) as exc:
        _failed(receipt, "checkpoint-restore", str(exc))
        return attempt, receipt
    command = [build["launcher_path"]] if "launcher_path" in build else []
    command.extend([str(executable), "run", str(source), "--days", str(target), "--hash-every-day", "--out", str(output)])
    try:
        code, elapsed, error = _invoke(command, stdout, stderr, timeout, attempt, budget)
    finally:
        if scratch is not None:
            # The verified compressed checkpoint remains the evidence copy.
            scratch.unlink()
    receipt["process"] = {"command": command, "exit_code": code, "elapsed_seconds": elapsed,
                          "stdout": "stdout", "stderr": "stderr"}
    for role, path in (("stdout", stdout), ("stderr", stderr), ("bundle", output)):
        if path.exists():
            receipt["artifacts"][role] = _artifact(root, path)
    for i, partial in enumerate(sorted(attempt.glob("*"))):
        if partial.is_file() and partial.name not in {source.name, output.name, stdout.name, stderr.name}:
            receipt["artifacts"][f"extra-{i}"] = _artifact(root, partial)
    bundle = receipt["artifacts"].get("bundle")
    if bundle and not (error and error[0] in {"disk-budget", "disk-monitor"}):
        try:
            bundle = _archive_bundle(root, output, bundle, budget, archives.get(bundle["sha256"]))
            receipt["artifacts"]["bundle"] = bundle
            output = safe_path(root, bundle["path"])
        except DiskBudgetError as exc:
            error = ("disk-budget", str(exc))
        except OSError as exc:
            error = ("disk-budget" if exc.errno == errno.ENOSPC else "archive-validation", str(exc))
        except ValueError as exc:
            error = ("archive-validation", str(exc))
    if error or code != 0:
        kind, message = error or ("nonzero-exit", f"process exited with code {code}")
        _failed(receipt, kind, message, status="interrupted" if kind == "interrupted" else "failed",
                validation="inconclusive" if kind in {"timeout", "interrupted", "disk-budget", "disk-monitor"} else "invalid")
        return attempt, receipt
    receipt["status"] = "completed"
    try:
        require(digest(executable) == build["executable_sha256"], "executable changed during launch")
        require("bundle" in receipt["artifacts"] and output.stat().st_size, "missing or empty output bundle")
        # A failed verification can still report a separately observed horizon.
        snapshot = _read_small(stdout)
        if isinstance(snapshot, dict) and type(snapshot.get("day")) is int:
            receipt["committed_day"] = snapshot["day"]
        evidence = _inspect_bundle(output, scenario, target, build, mode)
        receipt["committed_day"] = evidence["closing"]["day"]
        require(_same_value(snapshot, evidence["closing"]), "stdout differs from committed closing snapshot")
        receipt["case_sha256"] = evidence["case_sha256"]
        receipt["build"]["native_metadata"] = evidence["implementation"]["build"]
        receipt["record_sha256"] = evidence["fingerprints"]
        receipt["first_ripe_day"] = evidence["first_ripe_day"]
        receipt["resolved_plant_parameters"] = evidence["implementation"]["resolved_parameters"]
        if "resolved_source_parameters" in evidence["implementation"]:
            receipt["resolved_source_parameters"] = evidence["implementation"]["resolved_source_parameters"]
        for field in ("preflight", "lod_export"):
            if field in evidence:
                receipt[field] = evidence[field]
        _checked(receipt, "archive-output-identity-and-committed-horizon", {"target_day": target})
        _replay_checks(root, receipt, evidence, output, completed, manifest["synthetic"])
        receipt["validation"]["status"] = "valid"
    except KeyboardInterrupt:
        _failed(receipt, "interrupted", "interrupted while inspecting archived evidence",
                status="interrupted", validation="inconclusive")
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError, EOFError, zlib.error) as exc:
        _failed(receipt, "bundle-validation", str(exc), status="completed")
    return attempt, receipt


def _archive_cases(root, input_root, manifest):
    source = Path(input_root).resolve(strict=True)
    folder = safe_path(root, "inputs")
    folder.mkdir()
    _copy_input(safe_path(source, "manifest.json"), folder / "manifest.json")
    manifest["case_manifest_artifact"] = _artifact(root, folder / "manifest.json")
    _copy_input(Path(__file__), folder / "controlled_runner.py")
    manifest["validator_source"] = _artifact(root, folder / "controlled_runner.py")
    require(manifest["validator_source"]["sha256"] == manifest["validator_sha256"],
            "runner source changed while archiving")
    for descriptor in manifest["cases"]:
        key = _case_key(descriptor["case_id"], descriptor["depth"])
        original = safe_path(source, descriptor["input_path"])
        archive = folder / f"{key}.json"
        _copy_input(original, archive)
        artifact = _artifact(root, archive)
        require(artifact["sha256"] == descriptor["input_raw_sha256"], f"input changed while archiving {key}")
        manifest["case_artifacts"][key] = artifact


def _keyed_cases(manifest):
    return {_case_key(item["case_id"], item["depth"]): item for item in manifest["cases"]}


def _resume_manifest(root, expected):
    path = safe_path(root, "manifest.json")
    require(path.is_file() and path.stat().st_nlink == 1, "missing or aliased experiment manifest")
    manifest = _read_small(path)
    require("storage_plan" in manifest, "existing raw-evidence experiment requires its original runner revision")
    for key in ("schema_version", "synthetic", "base_file_sha256", "base_revision", "cases", "selected_cases",
        "plan", "cross_compiler_requested", "storage_plan", "validator_sha256", "pilot"):
        require(_same_value(manifest[key], expected[key]), f"resume {key} identity differs")
    _verified_artifact(root, manifest["case_manifest_artifact"])
    require(manifest["validator_source"]["sha256"] == expected["validator_sha256"],
            "archived validator source differs")
    _verified_artifact(root, manifest["validator_source"])
    descriptors = _keyed_cases(manifest)
    require(manifest["case_artifacts"].keys() == descriptors.keys(), "resume case artifact coverage differs")
    verified = {}
    for key, artifact in manifest["case_artifacts"].items():
        require(artifact["sha256"] == descriptors[key]["input_raw_sha256"], f"resume scenario identity differs: {key}")
        _verified_artifact(root, artifact)
        verified[artifact["path"]] = artifact
    require(len(manifest["runs"]) == len(manifest["plan"]), "resume run coverage differs")
    plan_by_id = {run["run_id"]: run for run in manifest["plan"]}
    completed = {}

    def read_receipt(relative, planned=None):
        require(relative in manifest["receipt_sha256"], f"receipt is missing its manifest SHA-256: {relative}")
        receipt_path = safe_path(root, relative)
        require(receipt_path.stat().st_nlink == 1 and digest(receipt_path) == manifest["receipt_sha256"][relative],
                f"receipt digest mismatch or alias: {relative}")
        data = _read_small(receipt_path)
        run = planned or plan_by_id[data["run_id"]]
        require(data["schema_version"] == "controlled-run-receipt-1"
                and data["synthetic"] is expected["synthetic"], f"receipt schema or synthetic state differs: {relative}")
        for field in ("run_id", "case_id", "depth", "mode", "depends_on", "checkpoint_run_id", "boundary", "optional"):
            require(_same_value(data[field], run[field]), f"receipt {field} identity differs: {relative}")
        recorded_build = data["build"]
        build = expected["cross_build"] if run["mode"] == "cross-compiler" else expected["build"]
        require(build is not None
                and _same_value({k: v for k, v in recorded_build.items() if k != "native_metadata"}, build),
                f"receipt build identity differs: {relative}")
        key = _case_key(run["case_id"], run["depth"])
        require(data["input_raw_sha256"] == descriptors[key]["input_raw_sha256"]
                and data["artifacts"]["scenario"] == manifest["case_artifacts"][key],
                f"receipt scenario identity differs: {relative}")
        for artifact in data["artifacts"].values():
            path = artifact["path"]
            if path in verified:
                require(verified[path] == artifact, f"conflicting artifact metadata: {path}")
            else:
                _verified_artifact(root, artifact)
                verified[path] = artifact
        if data["validation"]["status"] == "valid":
            require(data["status"] == "completed" and data["process"]["exit_code"] == 0
                    and data["target_day"] == data["committed_day"] and data["target_day"] is not None
                    and (run["target_day"] is None or run["target_day"] == data["target_day"])
                    and {"bundle", "stdout", "stderr"} <= data["artifacts"].keys()
                    and "native_metadata" in recorded_build
                    and (run["mode"] == "plant-v1" or SHA.fullmatch(data["case_sha256"])),
                    f"valid receipt lacks complete process and committed evidence: {relative}")
        return data

    paths = [entry for entry in manifest["runs"] if isinstance(entry, str)] + manifest["history"]
    require(len(paths) == len(set(paths)) and set(paths) == manifest["receipt_sha256"].keys(),
            "resume receipt index and archived receipt set differ")
    require((manifest["build"] is None and not paths and manifest["cross_build"] is None)
            or (_same_value(manifest["build"], expected["build"])
                and _same_value(manifest["cross_build"], expected["cross_build"])),
            "resume experiment build identity differs")
    for relative in manifest["history"]:
        read_receipt(relative)
    for entry, planned in zip(manifest["runs"], manifest["plan"], strict=True):
        if isinstance(entry, str):
            receipt = read_receipt(entry, planned)
            if receipt["validation"]["status"] == "valid":
                target, blocked = _available({**planned, "target_day": planned["target_day"]}, completed)
                require(blocked is None and target == receipt["target_day"],
                        f"resume dependencies or dynamic horizon differ: {entry}")
                completed[planned["run_id"]] = receipt
        else:
            require(_same_value(entry, planned), "resume pending run descriptor differs")
    manifest["build"] = expected["build"]
    manifest["cross_build"] = expected["cross_build"]
    return manifest, completed


def _tree_bytes(path, excluded=None, *, live=False):
    total = 0
    with os.scandir(path) as entries:
        for entry in entries:
            child = Path(entry.path)
            if child == excluded:
                continue
            # Windows directory enumeration can report stale sizes for open
            # files, so query a fresh stat for the live native attempt.
            info = child.stat(follow_symlinks=False) if live else entry.stat(follow_symlinks=False)
            reparse = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            require(not (reparse or stat.S_ISLNK(info.st_mode)), f"unexpected alias in experiment storage: {child}")
            total += _tree_bytes(child, excluded, live=live) if stat.S_ISDIR(info.st_mode) else info.st_size
    return total


def _telemetry():
    return {"sampled_peak_scratch_bytes": 0, "sampled_peak_total_bytes": 0,
            "sample_count": 0, "elapsed_seconds": 0.0}


def _sample_telemetry(telemetry, scratch, total):
    telemetry["sampled_peak_scratch_bytes"] = max(telemetry["sampled_peak_scratch_bytes"], scratch)
    telemetry["sampled_peak_total_bytes"] = max(telemetry["sampled_peak_total_bytes"], total)
    telemetry["sample_count"] += 1


def _add_attempt_telemetry(total, attempt):
    for key in ("sampled_peak_scratch_bytes", "sampled_peak_total_bytes"):
        total[key] = max(total[key], attempt[key])
    total["sample_count"] += attempt["sample_count"]


def _update_elapsed(telemetry, prior, invocation_start):
    elapsed = time.perf_counter() - invocation_start
    telemetry["last_invocation_elapsed_seconds"] = elapsed
    telemetry["elapsed_seconds"] = prior + elapsed


class _DiskBudget:
    def __init__(self, root, attempt, limit, synthetic, telemetry):
        self.root = root
        self.attempt = attempt
        self.limit = limit
        self.retained = _tree_bytes(root, excluded=attempt)
        self.native_margin = 0 if synthetic else NATIVE_WRITE_MARGIN
        self.telemetry = telemetry

    def sample(self):
        try:
            used = _tree_bytes(self.attempt, live=True)
        except FileNotFoundError:
            # Native output creates and atomically renames a staging file.
            used = _tree_bytes(self.attempt, live=True)
        _sample_telemetry(self.telemetry, used, self.retained + used)
        return used

    def available(self):
        used = self.sample()
        budget_free = self.limit - self.retained - used
        volume_free = shutil.disk_usage(self.root).free
        return max(0, min(budget_free, volume_free) - DISK_METADATA_MARGIN)

    def reserve(self, size):
        available = self.available()
        if available < size or not available:
            raise DiskBudgetError(f"next command needs {size:,} bytes of scratch with {available:,} bytes available")


def _storage_start(root, manifest, disk_limit, resume):
    retained = _tree_bytes(root)
    free = shutil.disk_usage(root).free
    storage = {"budget_bytes": disk_limit, "retained_bytes_before_execution": retained, "free_bytes_before_execution": free}
    if retained + DISK_METADATA_MARGIN >= disk_limit:
        storage["blocked_reason"] = "existing evidence and metadata reserve fill the disk budget"
    elif not (resume or manifest["synthetic"]):
        estimated = manifest["storage_plan"]["working_peak_estimate_bytes"] + DISK_METADATA_MARGIN + NATIVE_WRITE_MARGIN
        if estimated > min(disk_limit - retained, free):
            storage["blocked_reason"] = (f"planned archive and scratch estimate {estimated:,} bytes exceeds "
                                         f"the available budget or volume space")
    return storage


def _receipt_status(completed, run_ids):
    statuses = [completed[run_id]["validation"]["status"] if run_id in completed else "pending"
                for run_id in run_ids]
    return "valid" if all(status == "valid" for status in statuses) else (
        "invalid" if "invalid" in statuses else "inconclusive")


def _measure_retained(root, manifest, telemetry):
    retained = _tree_bytes(root)
    archive_root = safe_path(root, "archives")
    archive_bytes = _tree_bytes(archive_root) if archive_root.exists() else 0
    control_bytes = sum(safe_path(root, name).stat().st_size for name in ("manifest.json", ".runner.lock"))
    telemetry["retained_evidence_bytes"] = retained - control_bytes
    telemetry["retained_archive_bytes"] = archive_bytes
    manifest["storage"]["retained_bytes_after_execution"] = retained
    manifest["storage"]["retained_archive_bytes"] = archive_bytes
    _sample_telemetry(telemetry, 0, retained)


def _safe_root(input_root, out, resume, builds):
    source = Path(input_root).resolve(strict=True)
    out = Path(out)
    # Resolve the parent and candidate independently so an existing output
    # junction is rejected even when its destination would also be writable.
    parent = out.parent.resolve(strict=True)
    path = parent / out.name
    require(path.resolve() == path, f"output root is an alias: {out}")
    require(not path.is_relative_to(source) and not source.is_relative_to(path),
            "input and output roots must be disjoint")
    for build in builds:
        if build is not None:
            require(not Path(build["executable_path"]).is_relative_to(path), "executable lies in output root")
    if resume:
        require(path.is_dir(), f"existing experiment root is missing: {path}")
    else:
        path.mkdir()
    return path


def run_experiment(input_root, output_root, *, cases=None, depths=None, executable=None, source_revision=None,
                   compiler=None, executable_sha256=None, cross_executable=None, cross_source_revision=None,
                   cross_compiler=None, cross_executable_sha256=None, dry_run=False, resume=False,
                   synthetic=False, timeout=None, plan_cross=False, max_disk_gb=DEFAULT_DISK_BUDGET_GB,
                   pilot_first=False, stop_after_pilot=False):
    """Write a dry run or run a verified explicit executable serially."""
    invocation_start = time.perf_counter()
    require(timeout is None or math.isfinite(timeout) and timeout > 0, "timeout must be positive and finite")
    budget_bytes = max_disk_gb * GIB
    require(math.isfinite(budget_bytes) and budget_bytes > DISK_METADATA_MARGIN,
            "disk budget must be finite and exceed the metadata reserve")
    disk_limit = int(budget_bytes)
    require(not (dry_run and resume), "--dry-run and --resume are mutually exclusive")
    require(dry_run or not plan_cross, "--plan-cross is for dry-run plans")
    require(not stop_after_pilot or (pilot_first and not dry_run),
            "--stop-after-pilot requires --pilot-first execution")
    cross = plan_cross or any(value is not None for value in (
        cross_executable, cross_source_revision, cross_compiler, cross_executable_sha256))
    expected = plan_experiment(input_root, cases, depths, cross=cross, synthetic=synthetic, pilot_first=pilot_first)
    expected["validator_sha256"] = digest(Path(__file__))
    if not dry_run:
        expected["build"] = _build(executable, source_revision, compiler, executable_sha256, synthetic)
        if cross:
            expected["cross_build"] = _build(cross_executable, cross_source_revision, cross_compiler,
                                              cross_executable_sha256, synthetic)
            require(expected["cross_build"]["source_revision"] == expected["build"]["source_revision"]
                    and expected["cross_build"]["compiler"] != expected["build"]["compiler"]
                    and expected["cross_build"]["executable_sha256"] != expected["build"]["executable_sha256"],
                    "cross comparison requires distinct toolchains/executables at the same source revision")
    root = _safe_root(input_root, output_root, resume, (expected["build"], expected["cross_build"]))
    with _exclusive(root, wait_seconds=3600 if resume else 0):
        if resume:
            manifest, completed = _resume_manifest(root, expected)
            if manifest.get("execution_status") == "valid" and len(completed) == len(manifest["plan"]):
                # An observer resuming a finished case must not rewrite its
                # completed manifest while evidence is being copied or audited.
                return manifest
        else:
            manifest, completed = expected, {}
            _archive_cases(root, input_root, manifest)
            _create_or_update_manifest(root, manifest)
        manifest["storage"] = _storage_start(root, manifest, disk_limit, resume)
        if dry_run:
            _update_manifest(root, manifest)
            return manifest
        telemetry = manifest.setdefault("telemetry", _telemetry())
        elapsed_prior = telemetry["elapsed_seconds"]
        _sample_telemetry(telemetry, 0, manifest["storage"]["retained_bytes_before_execution"])
        manifest.pop("stop_reason", None)
        pilot_ids = manifest["pilot"]["run_ids"] if manifest["pilot"] else []
        if "blocked_reason" in manifest["storage"]:
            manifest["execution_status"] = "inconclusive"
            if pilot_ids:
                manifest["pilot_status"] = _receipt_status(completed, pilot_ids)
            _measure_retained(root, manifest, telemetry)
            _update_elapsed(telemetry, elapsed_prior, invocation_start)
            _update_manifest(root, manifest)
            return manifest
        _create_or_update_manifest(root, manifest)
        descriptors = _keyed_cases(manifest)
        archives = {artifact["raw_sha256"]: artifact for receipt in completed.values()
                    for artifact in receipt["artifacts"].values() if artifact.get("compression") == "gzip"}
        for index, run in enumerate(manifest["plan"]):
            if pilot_ids and index == len(pilot_ids):
                manifest["pilot_status"] = _receipt_status(completed, pilot_ids)
                if manifest["pilot_status"] != "valid" or stop_after_pilot:
                    manifest["stop_reason"] = ("pilot-complete" if manifest["pilot_status"] == "valid"
                                               else "pilot-incomplete")
                    break
            if run["run_id"] in completed:
                continue
            attempt_start = time.perf_counter()
            attempt, receipt = _execute_one(root, run, manifest, completed, descriptors, timeout, disk_limit, archives)
            receipt["telemetry"]["elapsed_seconds"] = time.perf_counter() - attempt_start
            receipt_path = attempt / "receipt.json"
            _publish_json(receipt_path, receipt)
            relative = receipt_path.relative_to(root).as_posix()
            old = manifest["runs"][index]
            if isinstance(old, str):
                manifest["history"].append(old)
            manifest["runs"][index] = relative
            manifest["receipt_sha256"][relative] = digest(receipt_path)
            _add_attempt_telemetry(telemetry, receipt["telemetry"])
            _update_elapsed(telemetry, elapsed_prior, invocation_start)
            _update_manifest(root, manifest)
            completed[run["run_id"]] = receipt
            bundle = receipt["artifacts"].get("bundle", {})
            if bundle.get("compression") == "gzip":
                archives[bundle["raw_sha256"]] = bundle
            if receipt["errors"] and receipt["errors"][0]["code"] in {"disk-budget", "disk-monitor"}:
                manifest["storage"]["blocked_reason"] = receipt["errors"][0]["message"]
                break
            if receipt["status"] == "interrupted":
                break
        if pilot_ids:
            manifest["pilot_status"] = _receipt_status(completed, pilot_ids)
        manifest["execution_status"] = _receipt_status(completed, [run["run_id"] for run in manifest["plan"]])
        _measure_retained(root, manifest, telemetry)
        _update_elapsed(telemetry, elapsed_prior, invocation_start)
        _update_manifest(root, manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--depths", nargs="+", type=int, help="optical depths, default: 1 for regression")
    parser.add_argument("--exe", dest="executable", type=Path)
    parser.add_argument("--source-revision")
    parser.add_argument("--compiler")
    parser.add_argument("--exe-sha256", dest="executable_sha256")
    parser.add_argument("--cross-exe", dest="cross_executable", type=Path)
    parser.add_argument("--cross-source-revision")
    parser.add_argument("--cross-compiler")
    parser.add_argument("--cross-exe-sha256", dest="cross_executable_sha256")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--plan-cross", action="store_true", help="include the optional cross-compiler recipe in a dry run")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pilot-first", action="store_true", help="schedule the REF-D1S1 pilot on a full single-depth matrix")
    parser.add_argument("--stop-after-pilot", action="store_true", help="pause after the pilot and retain the full plan")
    parser.add_argument("--synthetic", action="store_true", help="permanently label all receipts as test evidence")
    parser.add_argument("--timeout", type=float, help="per-process timeout in seconds")
    parser.add_argument("--max-disk-gb", type=float, default=DEFAULT_DISK_BUDGET_GB,
                        help="experiment disk budget in GiB (default 10)")
    options = vars(parser.parse_args(argv))
    output = options.pop("out")
    try:
        manifest = run_experiment(options.pop("input_root"), output, **options)
    except KeyboardInterrupt:
        return 130
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"controlled runner: {exc}", file=sys.stderr)
        return 2
    storage = manifest["storage_plan"]
    print(f"{len(manifest['runs'])} planned runs")
    print(f"Provisional retained gzip estimate {storage['retained_archive_estimate_bytes'] / GIB:.2f} GiB")
    print(f"Temporary scratch estimate {storage['temporary_scratch_estimate_bytes'] / GIB:.2f} GiB")
    print(f"Configured disk budget {options['max_disk_gb']:g} GiB")
    if reason := manifest["storage"].get("blocked_reason"):
        print(f"Storage: {reason}", file=sys.stderr)
    if manifest.get("pilot_status"):
        print(f"Pilot receipt validation {manifest['pilot_status']}")
    print(output.resolve() / "manifest.json")
    successful_pilot_stop = options["stop_after_pilot"] and manifest.get("stop_reason") == "pilot-complete"
    return 0 if options["dry_run"] or manifest["execution_status"] == "valid" or successful_pilot_stop else 1


if __name__ == "__main__":
    raise SystemExit(main())
