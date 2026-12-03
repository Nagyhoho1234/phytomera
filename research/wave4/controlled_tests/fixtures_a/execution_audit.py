"""Read-only independent evidence audit for the verified depth-1 or depth-4 execution."""

import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import re
import stat
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path, PureWindowsPath

REVISION = "93eee1d7aa49cd5258d836703181a02275f51895"
BASE_SHA = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"
BASE_REVISION = "b8fa660"
COMPILERS = {
    "msvc 19.51.36263.0": (
        "E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe",
        "7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508",
        "msvc",
    ),
    "clang-cl 23.1.7": (
        "E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release/cropsim.exe",
        "de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88",
        "clang",
    ),
}
PRIMARY, SECONDARY = COMPILERS
CONTROLLED = "cropsim-w4-controlled"
PLANT = "cropsim-w4-plant"
TREATMENTS = ("REF", "SHA", "LOD")
DEMAND = ("absolute-headroom", "daily-increment")
SOURCE = ("linear-beer-quantum-slope", "patch-leaf-response")
POINTERS = ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days")
DAY_EXTRAS = frozenset({
    "source_rule", "incident_par_mj_m2", "beer_intercepted_par_mj_per_plant",
    "beer_model_gross_ch2o_mg", "leaf_model_gross_ch2o_mg", "beer_opening_lamina_area_m2",
})
PREFIX_FIELDS = ("daily_hashes", "days", "snapshots")
CASE_IDS = {
    f"CTRLPLANT-{treatment}-D{d}S{s}": (treatment, demand, source)
    for treatment in TREATMENTS for d, demand in enumerate(DEMAND) for s, source in enumerate(SOURCE)
}
CASE_HASH_POLICY = "sha256-nlohmann-json-compact-utf8-v1"
BIOLOGY_HASH_POLICY = "xxh3-128-nlohmann-json-compact-le-bytes-v1"
CHUNK = 1024**2
MAX_RECORD = 256 * CHUNK
_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[ \n\r\t]+')
_HEX_SHA256 = re.compile(r"[a-f0-9]{64}")
_SOURCE_SCALAR = re.compile(rb'^  "(?:' + b"|".join(key.encode("ascii") for key in sorted(DAY_EXTRAS))
                            + rb')": [^\n]+\n', re.MULTILINE)
_FRUIT_LIGHT_ROW = re.compile(rb'"leaf_id": 34(?:,|\n)')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    values = dict(pairs)
    check(len(values) == len(pairs), "duplicate JSON key")
    return values


def invalid_constant(token):
    raise ValueError(f"invalid JSON number {token}")


def document(data):
    return json.loads(data, object_pairs_hook=unique_keys, parse_constant=invalid_constant)


def encoded(value):
    # Canonical-for-Python equality only. Native case hashes use original tokens.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def fingerprint(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_path(root, relative):
    check(isinstance(relative, str) and "\\" not in relative, "invalid artifact path")
    parts = relative.split("/")
    check(all(part not in ("", ".", "..") and not part.endswith((".", " "))
              and ":" not in part and not PureWindowsPath(part).is_reserved() for part in parts),
          f"unsafe artifact path: {relative}")
    path = root.joinpath(*parts)
    check(path.resolve(strict=True) == path and path.is_file() and path.stat().st_nlink == 1,
          f"unexpected linked or missing artifact: {relative}")
    return path


def scoped_size(path):
    total = 0
    for child in path.iterdir():
        data = child.lstat()
        reparse = getattr(data, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        check(not reparse and not stat.S_ISLNK(data.st_mode), f"unexpected linked path: {child}")
        total += scoped_size(child) if stat.S_ISDIR(data.st_mode) else data.st_size
    return total


def native_case_digest(raw_scenario):
    text = raw_scenario.decode("utf-8")
    tokens = _JSON_TOKEN.sub(lambda match: match[0] if match[0].startswith('"') else "", text)
    return hashlib.sha256(tokens.encode("utf-8")).hexdigest()


def canonical_case(base, case_id, depth):
    treatment, demand, source = CASE_IDS[case_id]
    carried = {key: base["provenance"][key] for key in ("/initial", "/parameter_set")}
    changes = {key: {
        "confidence": "D", "origin": "W4_CONTROLLED_COMPARISON_CONTRACT.md v1",
        "units": "see resolved parameters", "description": key,
    } for key in POINTERS}
    beam = {"toward_light": [0.0, 0.0, 1.0], "normal_par_umol_photons_m2_s": 115.0 if treatment == "SHA" else 230.0}
    interval = {"start_hour": 0.0, "end_hour": 16.0, "beams": [beam]}
    return {
        "format": CONTROLLED + "-scenario-1",
        "model_profile": {"id": "twiggy-red-controlled-comparison", "version": 1},
        "parameter_set": "twiggy35-inventory-v1",
        "case_id": case_id, "demand_rule": demand, "source_rule": source,
        "initial": {"subdivision_depth": depth, "light_mode": "geometry-resolved-direct",
                    "reserve_ch2o_mg": 0.0, "par_absorptance": 1.0, "relative_growth_rates_per_day": [0.0] * 5},
        "days": [{"day": day, "mean_temperature_c": 21.0, "intervals": [interval],
                  "events": [{"kind": "thin_fruit", "organ_id": 34}] if treatment == "LOD" and day == 28 else []}
                 for day in range(1, 81)],
        "provenance": carried | changes,
    }


def legacy_case(scenario):
    return {
        "format": PLANT + "-scenario-1",
        "model_profile": {"id": "twiggy-red-determinate-inventory", "version": 1},
        "parameter_set": scenario["parameter_set"], "initial": scenario["initial"], "days": scenario["days"],
        "provenance": {key: value for key, value in scenario["provenance"].items()
                       if key not in ("/case_id", "/demand_rule", "/source_rule")},
    }


def verify_build(build, compiler):
    path, digest, toolchain = COMPILERS[compiler]
    check(build["source_revision"] == REVISION and build["compiler"] == compiler,
          f"wrong source revision or compiler: {build}")
    check(Path(path).resolve(strict=True) == Path(build["executable_path"]).resolve(strict=True)
          and build["executable_sha256"] == digest, f"wrong executable identity: {build}")
    if "native_metadata" in build:
        native = build["native_metadata"]
        check(native["git_hash"] == REVISION[:12] and native["git_dirty"] is False
              and native["compiler"] == compiler and native["toolchain"] == toolchain
              and native["build_type"] == "Release", f"wrong embedded compiler metadata: {native}")


class Custody:
    def __init__(self, root, wire_reader):
        self.root = root
        self.wire_reader = wire_reader
        self.artifacts = {}
        self.bundles = {}

    def verify(self, artifact):
        relative = artifact["path"]
        path = safe_path(self.root, relative)
        if relative in self.artifacts:
            check(self.artifacts[relative] == artifact, f"conflicting retained metadata: {relative}")
            return path
        check(type(artifact["size_bytes"]) is int and artifact["size_bytes"] == path.stat().st_size
              and file_hash(path) == artifact["sha256"], f"stored size or SHA-256 mismatch: {relative}")
        if "compression" in artifact:
            check(artifact["compression"] == "gzip" and _HEX_SHA256.fullmatch(artifact["raw_sha256"])
                  and relative == f"archives/{artifact['raw_sha256']}.csrun.gz", f"invalid archive path: {relative}")
            check(type(artifact["raw_size_bytes"]) is int and artifact["raw_size_bytes"] > 0,
                  f"invalid raw archive size: {relative}")
            digest = hashlib.sha256()
            length = 0
            with gzip.open(path, "rb") as stream:
                while block := stream.read(CHUNK):
                    length += len(block)
                    check(length <= artifact["raw_size_bytes"], f"gzip expands beyond declared size: {relative}")
                    digest.update(block)
            check(length == artifact["raw_size_bytes"] and digest.hexdigest() == artifact["raw_sha256"],
                  f"expanded size or SHA-256 mismatch: {relative}")
        self.artifacts[relative] = artifact
        return path

    def inspect(self, artifact, case_id, depth):
        relative = artifact["path"]
        path = self.verify(artifact)
        if relative not in self.bundles:
            self.bundles[relative] = inspect_bundle(path, case_id, depth)
        return self.bundles[relative]


def load_wire_reader(path):
    spec = importlib.util.spec_from_file_location("w4_runner_wire_reader", path.resolve(strict=True))
    check(spec is not None and spec.loader is not None, f"could not import the trusted wire reader: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.iter_bundle


class ChunkReader:
    """Delimit indent-2 native records across compressed input chunks."""

    def __init__(self, stream):
        self.stream = stream
        self.pending = b""

    def before(self, marker, *, allow_eof=False):
        chunks = []
        size = 0
        while True:
            found = self.pending.find(marker)
            if found >= 0:
                check(size + found <= MAX_RECORD, "oversized native wire record")
                chunks.append(self.pending[:found])
                self.pending = self.pending[found + len(marker):]
                return b"".join(chunks)
            copied = max(0, len(self.pending) - len(marker) + 1)
            chunks.append(self.pending[:copied])
            self.pending = self.pending[copied:]
            size += copied
            check(size <= MAX_RECORD, "oversized native wire record")
            block = self.stream.read(CHUNK)
            if not block:
                check(allow_eof, "truncated native wire record")
                chunks.append(self.pending)
                self.pending = b""
                return b"".join(chunks)
            self.pending += block

    def line(self):
        return self.before(b"\n", allow_eof=True)

    def record(self, opener, indent):
        closer = b"}" if opener == b"{" else b"]"
        marker = b"\n" + indent
        contents = self.before(marker + closer)
        raw = opener + (b"\n" + contents).replace(marker, b"\n") + b"\n" + closer
        delimiter = self.line()
        check(delimiter in (b"", b","), "bad native record delimiter")
        return raw, delimiter == b","


def framed_native_bundle(path, fields):
    with gzip.open(path, "rb") as stream:
        reader = ChunkReader(stream)
        check(reader.line() == b"{", "expected indent-2 native bundle")
        line = reader.line()
        while line != b"}":
            header = re.fullmatch(rb'  "([a-z0-9_]+)": (.+)', line)
            check(header is not None, "malformed native root field")
            key = header[1].decode("ascii")
            value = header[2]
            check(key not in fields, f"duplicate native root field: {key}")
            fields.add(key)
            if key in PREFIX_FIELDS and value == b"[":
                index = 0
                line = reader.line()
                while line not in (b"  ]", b"  ],"):
                    check(line in (b"    {", b"    ["), f"unexpected native array entry: {key}")
                    record, comma = reader.record(line[4:], b"    ")
                    yield key, index, record
                    del record
                    line = reader.line()
                    check(comma == (line not in (b"  ]", b"  ],")), f"missing or extra record delimiter: {key}")
                    index += 1
                comma = line.endswith(b",")
            else:
                if value in (b"{", b"["):
                    raw, comma = reader.record(value, b"  ")
                else:
                    comma = value.endswith(b",")
                    raw = value[:-1] if comma else value
                if key in PREFIX_FIELDS:
                    check(raw == b"[]", f"expected native record array: {key}")
                else:
                    yield key, None, raw if key == "scenario" else document(raw)
            line = reader.line()
            check(comma == (line != b"}"), f"bad native root delimiter: {key}")
        check(not reader.pending.strip() and not stream.read(1), "unexpected bytes after native root object")


def daily_metadata(raw, removed):
    """Read the small diagnostics without materializing either optical array."""
    data = bytearray()
    cursor = 0
    for key in (b"intervals", b"opening_patches"):
        marker = b'\n  "' + key + b'": ['
        start = raw.find(marker, cursor)
        check(start >= 0, f"missing native optical array: {key!r}")
        values = start + len(marker)
        if raw[values:values + 1] == b"]":
            end = raw.find(b"\n", values)
        else:
            end_bracket = raw.find(b"\n  ]", values)
            end = raw.find(b"\n", end_bracket + 4) if end_bracket >= 0 else -1
        check(end > start, f"unterminated native optical array: {key!r}")
        if removed:
            check(_FRUIT_LIGHT_ROW.search(raw, values, end) is None, "removed fruit participated in the optical source")
        data.extend(raw[cursor:start])
        cursor = end
    data.extend(raw[cursor:])
    return document(data)


def projected_day(raw):
    """Hash the unchanged native diagnostics after dropping controlled source scalars."""
    digest = hashlib.sha256()
    view = memoryview(raw)
    position = 0
    for match in _SOURCE_SCALAR.finditer(raw):
        digest.update(view[position:match.start()])
        position = match.end()
    digest.update(view[position:])
    return digest.hexdigest()


def inspect_bundle(path, case_id, depth):
    envelope, fields = {}, set()
    records = {field: [] for field in PREFIX_FIELDS}
    legacy_diagnostics, events = [], []
    opening_27 = day_28 = last_snapshot = None
    expected_lod = "-LOD-" in case_id
    for field, index, raw in framed_native_bundle(path, fields):
        if index is None:
            envelope[field] = raw
            continue
        records[field].append(hashlib.sha256(raw).hexdigest())
        if field == "daily_hashes":
            value = document(raw)
            check(isinstance(value, list) and len(value) == 16
                  and all(type(byte) is int and 0 <= byte <= 255 for byte in value), "invalid biology hash array")
        elif field == "snapshots":
            value = document(raw)
            check(value["day"] == index, "out-of-order native snapshot")
            last_snapshot = value
            if index == 27:
                opening_27 = value
            if expected_lod and index >= 28:
                verify_tombstone(value, opening_27)
        else:
            day = index + 1
            removed = expected_lod and day >= 28
            value = daily_metadata(raw, removed)
            check(value["day"] == day, "out-of-order native daily record")
            events.extend((day, event["kind"], event["organ_id"]) for event in value["events"])
            if case_id.endswith("D1S1"):
                legacy_diagnostics.append(projected_day(raw))
            if removed:
                verify_removed_daily(value)
                if day == 28:
                    day_28 = {key: value[key] for key in ("events", "ledger", "post_management_reserve_ch2o_mg",
                                                         "maintenance_requested_ch2o_mg")}
    target = envelope["committed_day"]
    check(type(target) is int and 0 <= target <= 80 and all(key in fields for key in PREFIX_FIELDS),
          "invalid or incomplete committed bundle")
    check(len(records["days"]) == target and len(records["snapshots"]) == len(records["daily_hashes"]) == target + 1,
          "incomplete native daily records")
    closing = fingerprint(envelope["closing_state"])
    check(closing == fingerprint(last_snapshot), "native closing state differs from last snapshot")
    implementation = envelope["implementation"]
    tag = envelope["format"]
    check(tag in (CONTROLLED + "-run-1", PLANT + "-run-1"), f"unexpected native format {tag}")
    controlled = tag == CONTROLLED + "-run-1"
    scenario = document(envelope["scenario"])
    case_digest = None
    if controlled:
        case_digest = native_case_digest(envelope["scenario"])
        check(case_digest == envelope["case_sha256"] and envelope["forcing_horizon"] == 80
              and envelope["subdivision_depth"] == depth, "controlled bundle digest, forcing horizon or depth mismatch")
        for key in ("case_id", "demand_rule", "source_rule"):
            check(envelope[key] == scenario[key], f"mismatched embedded {key}")
        check(implementation["base_revision"] == BASE_REVISION and implementation["base_file_sha256"] == BASE_SHA
              and implementation["hash_policy"] == {"case": CASE_HASH_POLICY, "biology": BIOLOGY_HASH_POLICY}
              and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", implementation["build"]["nlohmann_json_version"]),
              "mismatched native base/hash policy or missing serializer pin")
    management_events = [row for row in events if row[1] in {"thin_fruit", "prune_leaf", "harvest_ripe_fruit"}]
    check(management_events == ([(28, "thin_fruit", 34)] if expected_lod and target >= 28 else []),
          "native management delivery differs from the canonical schedule")
    lod = verify_removal(opening_27, day_28) if expected_lod and target >= 28 else None
    final = envelope["closing_state"]
    return {
        "tag": tag, "day": target, "case_sha256": case_digest, "scenario": fingerprint(scenario),
        "native_build": implementation["build"], "closing": closing,
        "parameters": fingerprint(implementation["resolved_parameters"]),
        "source_parameters": fingerprint(implementation.get("resolved_source_parameters")),
        "records": records, "legacy_diagnostics": legacy_diagnostics, "opening_27": opening_27, "lod": lod,
        "set_34_days": [day for day, kind, organ in events if kind == "fruit_set" and organ == 34],
        "first_ripe_day": next((day for day, kind, _ in events if kind == "ripe"), None),
        "events": events, "endpoints": endpoints(final) if target == 80 else None,
    }


def close(actual, expected):
    return (math.isfinite(actual) and math.isfinite(expected)
            and abs(actual - expected) <= 1e-10 + 1e-10 * max(abs(actual), abs(expected)))


def verify_removal(opening, day_28):
    attached = {organ["id"]: organ for organ in opening["organs"] if organ["attached"]}
    fruit = attached[34]["structural_dm_mg"]
    reserve = opening["reserve_ch2o_mg"]
    attributed = reserve * fruit / math.fsum(organ["structural_dm_mg"] for organ in attached.values())
    exported = next(event for event in day_28["events"] if event["kind"] == "thin_fruit")
    management = day_28["ledger"]["management"]
    check(fruit > 0 and reserve >= 0 and close(exported["exported_structural_dm_mg"], fruit)
          and close(exported["exported_reserve_ch2o_mg"], attributed)
          and close(management["structure"]["fruit_dm_mg"], fruit)
          and close(management["reserve_ch2o_mg"], attributed)
          and close(day_28["post_management_reserve_ch2o_mg"], reserve - attributed),
          "day-28 export differs from the opening fruit stock or reserve share")
    rates = {"leaf": .03, "cotyledon": .03, "internode": .015, "truss_support": .015, "root": .01, "fruit": .01}
    daily_rate = math.fsum(opening["relative_growth_rates_per_day"]) / 5
    opening_basis = math.fsum(organ["structural_dm_mg"] * rates[organ["kind"]]
                             for organ_id, organ in attached.items() if organ_id != 34)
    check(close(day_28["maintenance_requested_ch2o_mg"],
                opening_basis * (2 ** (-.4)) * (-math.expm1(-33 * daily_rate))),
          "day-28 maintenance differs from the post-thinning opening basis")
    return {"day": 28, "organ_id": 34, "fruit_dm_mg": fruit, "reserve_ch2o_mg": attributed}


def verify_tombstone(snapshot, opening):
    fruit = next(organ for organ in opening["organs"] if organ["id"] == 34)["structural_dm_mg"]
    fruit_slot = [organ for organ in snapshot["organs"] if organ["parent_id"] == 18 and organ["slot"] == 1]
    check(len(fruit_slot) == 1 and fruit_slot[0]["id"] == 34, "removed fruit slot was recycled")
    tombstone = fruit_slot[0]
    check(tombstone["attached"] is False and tombstone["ripe"] is False and tombstone["removal_day"] == 28
          and tombstone["structural_dm_mg"] == 0 and close(tombstone["exported_structural_dm_mg"], fruit),
          "removed fruit tombstone differs from the completed export")


def verify_removed_daily(day):
    for row in day["growth"]:
        if row["organ_id"] == 34:
            check(all(row[field] == 0 for field in ("eligible_gain_dm_mg", "demand_ch2o_mg",
                      "allocation_ch2o_mg", "structural_gain_dm_mg")), "removed fruit received growth or demand")


def endpoints(state):
    attached = [organ for organ in state["organs"] if organ["attached"]]
    fruit = [organ for organ in attached if organ["kind"] == "fruit"]
    cumulative = state["cumulative"]
    attached_fruit_mass = math.fsum(organ["structural_dm_mg"] for organ in fruit)
    removed_fruit_mass = math.fsum(cumulative[reason]["structure"]["fruit_dm_mg"]
                                 for reason in ("management", "harvest", "shedding"))
    return {
        "attached_structure_dm_mg": math.fsum(organ["structural_dm_mg"] for organ in attached),
        "attached_fruit_dm_mg": attached_fruit_mass,
        "removed_fruit_dm_mg": removed_fruit_mass,
        "attached_plus_removed_fruit_dm_mg": attached_fruit_mass + removed_fruit_mass,
        "attached_fruit_count": len(fruit),
        "ripe_attached_fruit_count": sum(organ["ripe"] for organ in fruit),
        "reserve_ch2o_mg": state["reserve_ch2o_mg"],
        "cumulative_selected_gross_ch2o_mg": cumulative["gross_ch2o_mg"],
        "cumulative_maintenance_paid_ch2o_mg": cumulative["maintenance_paid_ch2o_mg"],
        "cumulative_maintenance_unpaid_ch2o_mg": cumulative["maintenance_unpaid_ch2o_mg"],
        "cumulative_allocation_ch2o_mg": cumulative["allocation_ch2o_mg"],
    }


def verify_preflight(summary):
    opening = summary["opening_27"]
    check(summary["day"] == 27 and summary["set_34_days"] == [25], "fruit 34 not set on DAT 25")
    organs = {organ["id"]: organ for organ in opening["organs"]}
    fruit, truss = organs[34], organs[18]
    check(fruit["kind"] == "fruit" and (fruit["parent_id"], fruit["slot"], fruit["axis_id"], fruit["rank"]) == (18, 1, 0, 6)
          and fruit["attached"] is True and fruit["ripe"] is False and fruit["birth_day"] == 25
          and fruit["structural_dm_mg"] > 0 and opening["reserve_ch2o_mg"] >= 0,
          "fruit 34 failed lineage or positive green stock checks")
    check(truss["kind"] == "truss_support" and truss["rank"] == 6 and truss["axis_id"] == 0
          and organs[truss["parent_id"]]["kind"] == "internode" and organs[truss["parent_id"]]["rank"] == 6,
          "fruit 34 failed its attached first main truss check")
    lineage = []
    current = fruit
    while current["parent_id"]:
        parent = organs[current["parent_id"]]
        check(parent["id"] < current["id"] and parent["attached"] is True and parent["axis_id"] == 0,
              "invalid lineage to basal stem")
        lineage.append(parent["id"])
        current = parent
    return {"fruit_dm_mg": fruit["structural_dm_mg"], "reserve_ch2o_mg": opening["reserve_ch2o_mg"],
            "lineage": lineage}


def verify_case_inputs(manifest, custody, base, expected_depth):
    check(manifest["base_revision"] == BASE_REVISION and manifest["base_file_sha256"] == BASE_SHA,
          "experiment manifest ancestry differs from the frozen contract")
    original = document(custody.verify(manifest["case_manifest_artifact"]).read_bytes())
    check(original["schema_version"] == "controlled-cases-1" and original["synthetic"] is False
          and original["base_revision"] == BASE_REVISION and original["base_file_sha256"] == BASE_SHA,
          "original case manifest has the wrong identity")
    source_cases = {(row["case_id"], row["depth"]): row for row in original["cases"]}
    check(len(source_cases) == len(original["cases"]), "original case manifest has duplicate case/depth")
    cases = {}
    for row in manifest["cases"]:
        case_id, depth = row["case_id"], row["depth"]
        check(case_id in CASE_IDS and type(depth) is int and depth == expected_depth and case_id not in cases,
              f"unexpected case descriptor: {case_id}/{depth}")
        check(source_cases[(case_id, depth)] == row, f"original and experiment case descriptors differ: {case_id}")
        scenario_artifact = manifest["case_artifacts"][f"{case_id}-depth-{depth}"]
        scenario = document(custody.verify(scenario_artifact).read_bytes())
        expected = canonical_case(base, case_id, depth)
        check(encoded(scenario) == encoded(expected)
              and (row["demand_rule"], row["source_rule"]) == (expected["demand_rule"], expected["source_rule"])
              and row["input_raw_sha256"] == scenario_artifact["sha256"],
              f"archived canonical scenario, selector or input hash mismatch: {case_id}")
        cases[case_id] = (scenario_artifact, scenario)
    return cases


def read_receipt(relative, manifest, custody, plan):
    receipt_path = safe_path(custody.root, relative)
    check(file_hash(receipt_path) == manifest["receipt_sha256"][relative], f"receipt SHA-256 mismatch: {relative}")
    receipt = document(receipt_path.read_bytes())
    check(receipt["schema_version"] == "controlled-run-receipt-1" and receipt["synthetic"] is False,
          f"unexpected receipt version or synthetic state: {relative}")
    for key in ("run_id", "case_id", "depth", "mode", "depends_on", "checkpoint_run_id", "boundary", "optional"):
        check(encoded(receipt[key]) == encoded(plan[key]), f"receipt {key} mismatch: {relative}")
    for artifact in receipt["artifacts"].values():
        custody.verify(artifact)
    return receipt


def verify_valid_receipt(receipt, custody, cases):
    case = receipt["case_id"]
    mode = receipt["mode"]
    compiler = SECONDARY if mode == "cross-compiler" else PRIMARY
    verify_build(receipt["build"], compiler)
    target = receipt["target_day"]
    process = receipt["process"]
    check(receipt["status"] == "completed" and not receipt["errors"] and process["exit_code"] == 0
          and type(target) is int and target == receipt["committed_day"] and math.isfinite(process["elapsed_seconds"])
          and process["elapsed_seconds"] >= 0, f"process or committed horizon mismatch: {receipt['run_id']}")
    command = process["command"]
    check(Path(command[0]).resolve(strict=True) == Path(COMPILERS[compiler][0]).resolve(strict=True)
          and command[1] == "run" and command[3:7] == ["--days", str(target), "--hash-every-day", "--out"],
          f"non-canonical native process command: {receipt['run_id']}")
    check(process["stdout"] == "stdout" and process["stderr"] == "stderr", "invalid process stream role mapping")
    artifacts = receipt["artifacts"]
    scenario_artifact, scenario = cases[case]
    check(scenario_artifact == artifacts["scenario"] and receipt["input_raw_sha256"] == scenario_artifact["sha256"],
          f"receipt archived input mismatch: {receipt['run_id']}")
    check(artifacts["bundle"].get("compression") == "gzip", f"missing lossless bundle: {receipt['run_id']}")
    summary = custody.inspect(artifacts["bundle"], case, receipt["depth"])
    expected = scenario
    if mode == "plant-v1":
        expected = legacy_case(scenario)
        supplied = document(custody.verify(artifacts["plant_v1_scenario"]).read_bytes())
        check(encoded(supplied) == encoded(expected), f"plant-v1 input projection mismatch: {case}")
    closing = document(custody.verify(artifacts["stdout"]).read_bytes())
    check(summary["scenario"] == fingerprint(expected) and summary["native_build"] == receipt["build"]["native_metadata"]
          and summary["case_sha256"] == receipt["case_sha256"] and summary["day"] == target
          and summary["closing"] == fingerprint(closing) and summary["first_ripe_day"] == receipt["first_ripe_day"]
          and summary["records"] == receipt["record_sha256"],
          f"bundle, process output or receipt identity mismatch: {receipt['run_id']}")
    check(summary["tag"] == (PLANT if mode == "plant-v1" else CONTROLLED) + "-run-1", f"incorrect bundle tag: {case}")
    return summary


def prefix(run, reference):
    day = run["day"]
    check(all(run["records"][key] == reference["records"][key][:day + (key != "days")] for key in PREFIX_FIELDS),
          f"day-{day} biology or numerical prefix differs from the direct trajectory")


def compare_tolerant(left, right, location):
    check(type(left) is type(right), f"cross-compiler value type differs at {location}")
    if isinstance(left, dict):
        check(left.keys() == right.keys(), f"cross-compiler field set differs at {location}")
        for key in left:
            compare_tolerant(left[key], right[key], f"{location}.{key}")
    elif isinstance(left, list):
        check(len(left) == len(right), f"cross-compiler record count differs at {location}")
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            compare_tolerant(a, b, f"{location}[{i}]")
    else:
        check(close(left, right) if isinstance(left, float) else left == right, f"cross-compiler difference at {location}")


def compare_streams(left, right, wire_reader, case):
    fields = {"days", "snapshots"}
    pairs = zip((row for row in wire_reader(left) if row[0] in fields),
                (row for row in wire_reader(right) if row[0] in fields), strict=True)
    for (field, index, left_record), (right_field, right_index, right_record) in pairs:
        check((field, index) == (right_field, right_index), f"misaligned cross-compiler record in {case}")
        compare_tolerant(left_record, right_record, f"{case}/{field}[{index}]")


def verify_comparisons(verified, find_custody, selected):
    groups = {(record["case_id"], record["mode"], record["boundary"]): (record, summary)
              for record, summary in verified.values()}
    check(len(groups) == len(verified), "duplicate case/mode/boundary receipt")
    preflights, exports = {}, {}
    evidence = {"repeat": 0, "noop": 0, "continuation": 0, "checkpoint": 0, "split_at_27": 0,
                "plant_v1": 0, "cross": 0, "cross_exact_records": 0, "cross_equal_biology_hashes": 0}
    for receipt, summary in verified.values():
        case, mode, boundary = (receipt[key] for key in ("case_id", "mode", "boundary"))
        check(all(dependency in verified for dependency in receipt["depends_on"]), f"missing valid dependency for {receipt['run_id']}")
        if mode == "preflight":
            preflights[case] = verify_preflight(summary)
            continue
        direct, direct_summary = groups[(case, "direct", None)]
        if mode == "direct":
            check(summary["day"] == 80, f"incomplete direct trajectory: {case}")
            if "-REF-" in case or "-LOD-" in case:
                reference = case.replace("-LOD-", "-REF-")
                _, reference_summary = groups[(reference, "preflight", None)]
                prefix(reference_summary, summary)
                if "-LOD-" in case:
                    check(summary["lod"] is not None, f"missing LOD delivery for {case}")
                    exports[case] = summary["lod"]
        elif mode in ("repeat", "noop", "continuation", "checkpoint"):
            evidence[mode] += 1
            prefix(summary, direct_summary)
            checkpoint_id = receipt["checkpoint_run_id"]
            original = None
            if checkpoint_id:
                original, opening = verified[checkpoint_id]
                check(receipt["from_day"] == opening["day"]
                      and receipt["artifacts"]["checkpoint"] == original["artifacts"]["bundle"],
                      f"restore checkpoint is not the verified original: {receipt['run_id']}")
            if mode in ("repeat", "noop") or mode == "continuation" and summary["day"] == 80:
                expected = original if mode == "noop" else direct
                check(receipt["artifacts"]["bundle"] == expected["artifacts"]["bundle"],
                      f"identical same-build raw output did not reuse its archive: {receipt['run_id']}")
            if mode == "continuation" and boundary == "before-removal":
                check(receipt["from_day"] == 27 and summary["day"] == 80, "incorrect DAT-27 full continuation")
                evidence["split_at_27"] += 1
        elif mode == "plant-v1":
            check(summary["day"] == 80 and summary["parameters"] == direct_summary["parameters"]
                  and summary["records"]["snapshots"] == direct_summary["records"]["snapshots"]
                  and summary["records"]["daily_hashes"] == direct_summary["records"]["daily_hashes"]
                  and summary["records"]["days"] == direct_summary["legacy_diagnostics"],
                  f"plant-v1 exact numerical and biological projection mismatch: {case}")
            evidence["plant_v1"] += 1
        elif mode == "cross-compiler":
            check(summary["day"] == 80 and summary["parameters"] == direct_summary["parameters"]
                  and summary["source_parameters"] == direct_summary["source_parameters"]
                  and summary["case_sha256"] == direct_summary["case_sha256"],
                  f"cross-compiler comparison changes the scenario or parameters: {case}")
            exact = all(summary["records"][key] == direct_summary["records"][key] for key in ("days", "snapshots"))
            if not exact:
                custody = find_custody(receipt["run_id"])
                left = custody.verify(receipt["artifacts"]["bundle"])
                right = find_custody(direct["run_id"]).verify(direct["artifacts"]["bundle"])
                compare_streams(left, right, custody.wire_reader, case)
            evidence["cross"] += 1
            evidence["cross_exact_records"] += exact
            evidence["cross_equal_biology_hashes"] += summary["records"]["daily_hashes"] == direct_summary["records"]["daily_hashes"]
        else:
            raise ValueError(f"unrecognized mode: {mode}")
    complete_cases = sorted(case for case in selected if (case, "direct", None) in groups)
    return complete_cases, preflights, exports, evidence


def verify_telemetry(manifest, receipts, custody, live_manifest, budget_limit):
    telemetry = manifest["telemetry"]
    for key in ("sampled_peak_total_bytes", "sampled_peak_scratch_bytes", "sample_count"):
        check(type(telemetry[key]) is int and telemetry[key] > 0, f"invalid sampled telemetry {key}")
    check(telemetry["sampled_peak_total_bytes"] >= telemetry["sampled_peak_scratch_bytes"],
          "sampled scratch exceeds sampled total")
    for key in ("sampled_peak_total_bytes", "sampled_peak_scratch_bytes"):
        check(telemetry[key] >= max(receipt["telemetry"][key] for receipt in receipts),
              f"aggregate telemetry drops an attempt peak: {key}")
    root = custody.root
    indexed_archives = {path for path, artifact in custody.artifacts.items() if "compression" in artifact}
    if live_manifest:
        control = sum((root / name).stat().st_size for name in ("manifest.json", ".runner.lock"))
        retained = scoped_size(root) - control
        archives = scoped_size(root / "archives")
        actual_archives = {item.relative_to(root).as_posix() for item in (root / "archives").glob("*.csrun.gz")}
    else:
        evidence = custody.artifacts.keys() | manifest["receipt_sha256"].keys()
        retained = sum(safe_path(root, relative).stat().st_size for relative in evidence)
        archives = sum(custody.artifacts[path]["size_bytes"] for path in indexed_archives)
        actual_archives = indexed_archives
    check(retained == telemetry["retained_evidence_bytes"] and archives == telemetry["retained_archive_bytes"],
          "measured retained bytes differ from the actual evidence directory")
    budget = manifest["storage"]["budget_bytes"]
    check(budget == budget_limit, "the archived execution used a different disk budget")
    return telemetry | {
        "audited_unique_archive_count": len(indexed_archives),
        "unreferenced_archives": sorted(actual_archives - indexed_archives),
        "audited_expanded_archive_bytes": sum(artifact.get("raw_size_bytes", 0) for artifact in custody.artifacts.values()),
        "native_child_elapsed_seconds": math.fsum(receipt["process"]["elapsed_seconds"] for receipt in receipts
                                                 if receipt["process"] is not None),
        "budget_bytes": budget,
    }


def verify_pilot(path, final_index, plan, run_paths, receipt_hashes, depth):
    pilot = document(path.read_bytes())
    ids = pilot["pilot"]["run_ids"]
    check(pilot["pilot_status"] == "valid" and pilot["stop_reason"] == "pilot-complete"
          and pilot["pilot"] == final_index and final_index["case_id"] == "CTRLPLANT-REF-D1S1"
          and final_index["depth"] == depth
          and ids == [row["run_id"] for row in plan[:len(ids)]] and pilot["plan"] == plan,
          "pilot snapshot is not the validated stopped phase")
    old_paths = {run["run_id"]: entry for run, entry in zip(plan, pilot["runs"], strict=True) if isinstance(entry, str)}
    check(set(old_paths) == set(ids), "pilot snapshot includes completed evidence outside the pilot")
    check(all(run_paths[run_id] == entry and receipt_hashes[entry] == pilot["receipt_sha256"][entry]
              for run_id, entry in old_paths.items()), "pilot receipt paths or hashes changed")
    return len(old_paths)


def verify_recipe(plan, selected, with_cross, depth):
    boundaries = {"day-0": 0, "fruit-set": 25, "before-removal": 27, "after-removal": 28, "ripening": None, "horizon": 80}
    expected = {(case, mode, None) for case in selected for mode in ("direct", "repeat")}
    expected.update((case, mode, boundary) for case in selected for boundary in boundaries
                    for mode in ("checkpoint", "continuation", "noop") if boundary != "horizon" or mode == "noop")
    expected.update((case.replace("-LOD-", "-REF-"), "preflight", None)
                    for case in selected if "-REF-" in case or "-LOD-" in case)
    expected.update((case, "plant-v1", None) for case in selected if case.endswith("D1S1"))
    if with_cross:
        expected.update((case, "cross-compiler", None) for case in selected)
    actual = {(row["case_id"], row["mode"], row["boundary"]) for row in plan}
    check(actual == expected and len(plan) == len(expected), "planned recipe does not contain every required comparison")
    for row in plan:
        mode, boundary = row["mode"], row["boundary"]
        target = boundaries[boundary] if boundary else 27 if mode == "preflight" else 80
        if mode == "continuation" and target is not None:
            target = 80 if target == 27 else target + 1
        check(encoded(row["depth"]) == encoded(depth) and encoded(row["target_day"]) == encoded(target),
              f"incorrect target or depth for {row['run_id']}")


def compare_prior(manifest_path, evidence_root, newer, base, wire_reader):
    prior = document(manifest_path.read_bytes())
    check(prior["schema_version"] == "controlled-experiment-1" and prior["synthetic"] is False
          and prior["execution_status"] == "valid", "reference is not the completed actual depth-1 experiment")
    verify_build(prior["build"], PRIMARY)
    custody = Custody(evidence_root, wire_reader)
    reference_cases = verify_case_inputs(prior, custody, base, 1)
    descriptions = {}
    for plan, entry in zip(prior["plan"], prior["runs"], strict=True):
        case = plan["case_id"]
        if plan["mode"] != "direct" or case not in newer:
            continue
        receipt = read_receipt(entry, prior, custody, plan)
        check(receipt["validation"]["status"] == "valid", f"missing valid depth-1 direct reference for {case}")
        reference = verify_valid_receipt(receipt, custody, reference_cases)
        active = newer[case]
        check(reference["day"] == active["day"] == 80, f"reference horizon differs for {case}")
        differences = {}
        for metric, before in reference["endpoints"].items():
            after = active["endpoints"][metric]
            differences[metric] = {"depth1": before, "depth4": after, "depth4_minus_depth1": after - before}
        prior_events = Counter(reference["events"])
        current_events = Counter(active["events"])
        descriptions[case] = {
            "endpoints": differences,
            "exact_event_sequence": reference["events"] == active["events"],
            "events_depth1_only": sorted((prior_events - current_events).elements()),
            "events_depth4_only": sorted((current_events - prior_events).elements()),
        }
    check(descriptions.keys() == newer.keys(), "depth-1 reference lacks matching verified direct cases")
    return {
        "reference_manifest_sha256": file_hash(manifest_path), "comparison": "descriptive depth 1 to 4",
        "case_comparisons": descriptions,
    }


def verify_experiment_header(manifest):
    check(manifest["schema_version"] == "controlled-experiment-1" and manifest["synthetic"] is False,
          "expected actual controlled-experiment-1 evidence")
    verify_build(manifest["build"], PRIMARY)
    if manifest.get("cross_compiler_requested", manifest.get("cross_build") is not None):
        verify_build(manifest["cross_build"], SECONDARY)


def scan_source(manifest, custody, base, depth):
    verify_experiment_header(manifest)
    check(file_hash(custody.verify(manifest["validator_source"])) == manifest["validator_sha256"],
          "archived validator source differs from the manifest identity")
    cases = verify_case_inputs(manifest, custody, base, depth)
    seen_paths, run_paths, records, verified, attempts = set(), {}, {}, {}, []
    coverage, exclusions = Counter(), []
    plan = manifest["plan"]
    plan_by_id = {row["run_id"]: row for row in plan}
    check(len(plan_by_id) == len(plan), "duplicate planned run ID")
    selected = {row["case_id"] for row in manifest["selected_cases"]}
    check(selected and all(type(row["depth"]) is int and row["depth"] == depth for row in manifest["selected_cases"])
          and selected <= cases.keys(), "unexpected selected case or depth")
    verify_recipe(plan, selected, manifest["cross_compiler_requested"], depth)
    for planned, entry in zip(plan, manifest["runs"], strict=True):
        if isinstance(entry, dict):
            check(encoded(entry) == encoded(planned), "pending descriptor differs from the plan")
            exclusions.append({"run_id": planned["run_id"], "validation": "pending", "errors": []})
            continue
        check(entry not in seen_paths, f"duplicate receipt path: {entry}")
        seen_paths.add(entry)
        run_paths[planned["run_id"]] = entry
        receipt = read_receipt(entry, manifest, custody, planned)
        attempts.append(receipt)
        records[entry] = receipt
        if receipt["validation"]["status"] == "valid":
            summary = verify_valid_receipt(receipt, custody, cases)
            if planned["target_day"] is not None:
                check(receipt["target_day"] == planned["target_day"], f"receipt changed fixed target: {planned['run_id']}")
            else:
                check(planned["boundary"] == "ripening", f"unexpected dynamic boundary: {planned['run_id']}")
            coverage[receipt["mode"]] += 1
            verified[receipt["run_id"]] = (receipt, summary)
        else:
            exclusions.append({"run_id": receipt["run_id"], "validation": receipt["validation"]["status"],
                               "errors": receipt["errors"]})
    for entry in manifest["history"]:
        check(entry not in seen_paths, f"duplicate history path: {entry}")
        seen_paths.add(entry)
        row = document(safe_path(custody.root, entry).read_bytes())
        attempts.append(read_receipt(entry, manifest, custody, plan_by_id[row["run_id"]]))
    check(seen_paths == manifest["receipt_sha256"].keys(), "receipt digest index coverage differs")
    for receipt, _ in verified.values():
        if receipt["boundary"] == "ripening":
            reference = verified[receipt["depends_on"][0]][1]
            check(receipt["target_day"] == reference["first_ripe_day"] + (receipt["mode"] == "continuation"),
                  f"ripening checkpoint not tied to observed biology: {receipt['run_id']}")
    return {
        "cases": cases, "selected": selected, "run_paths": run_paths, "records": records, "verified": verified,
        "attempts": attempts, "coverage": coverage, "exclusions": exclusions,
    }


def scan_campaign_source(campaign, source, base):
    relative = source["path"]
    path = safe_path(campaign, relative)
    check(file_hash(path) == source["sha256"], f"changed original manifest: {relative}")
    local_manifest = document(path.read_bytes())
    custody = Custody(path.parent, None)
    local = scan_source(local_manifest, custody, base, 4)
    local["manifest"] = local_manifest
    local["root"] = path.parent
    local["relative_root"] = path.parent.relative_to(campaign).as_posix()
    local["relative_manifest"] = relative
    is_pilot = local_manifest.get("stop_reason") == "pilot-complete"
    if not is_pilot:
        check(local_manifest["execution_status"] == "valid" and len(local["selected"]) == 1,
              f"worker source is not a complete single-case recipe: {relative}")
    budget = 10 * 1024**3 if is_pilot else 3 * 1024**3 // 2
    local["storage"] = verify_telemetry(local_manifest, local["attempts"], custody, True, budget)
    local["archive_checks"] = custody.artifacts
    observed_counts = Counter(row["validation"]["status"] for row in local["records"].values())
    observed_counts["planned"] = sum(isinstance(entry, dict) for entry in local_manifest["runs"])
    check(all(value == observed_counts[key] for key, value in source["counts"].items())
          and all(value == source["counts"].get(key, 0) for key, value in observed_counts.items()),
          f"original receipt counts differ from the merge index: {relative}")
    check(file_hash(path) == source["sha256"], f"original manifest changed during audit: {relative}")
    return local


def campaign_sources(campaign, manifest, base, wire_reader, workers):
    sources, physical = {}, {}
    pilot_source = None
    canonical_cases = {case["case_id"]: case for case in manifest["cases"]}
    metadata = manifest["aggregate"]
    if workers == 1:
        scanned = [scan_campaign_source(campaign, source, base) for source in metadata["sources"]]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            scanned = list(pool.map(scan_campaign_source, repeat(campaign), metadata["sources"], repeat(base)))
    for local in scanned:
        relative, local_manifest = local["relative_manifest"], local["manifest"]
        check(relative not in sources, f"duplicate original manifest: {relative}")
        custody = Custody(local.pop("root"), wire_reader)
        custody.artifacts = local.pop("archive_checks")
        local["custody"] = custody
        if local_manifest.get("stop_reason") == "pilot-complete":
            check(pilot_source is None, "more than one original pilot source")
            pilot_source = local
        check(all(canonical_cases[row["case_id"]] == row for row in local_manifest["cases"]),
              f"canonical case descriptor was altered in {relative}")
        check(local_manifest["build"] == manifest["build"] and local_manifest["cross_build"] == manifest["cross_build"],
              f"original build identity differs from the campaign: {relative}")
        for latest, receipt in local["records"].items():
            path = f"{local['relative_root']}/{latest}"
            check(path not in physical, f"physical receipt is indexed twice: {path}")
            physical[path] = (local, latest, receipt)
        sources[relative] = local
    check(pilot_source is not None, "missing original stopped pilot")
    check(len(physical) == metadata["active_source_receipts"], "physical active-receipt count differs")
    return sources, physical, pilot_source


def verify_duplicate_preflights(manifest, physical, retained_paths):
    extras = []
    for pair in manifest["aggregate"]["extra_preflights"]:
        entries = [pair[key] for key in ("retained", "duplicate")]
        retained, duplicate = (entry["path"] for entry in entries)
        check(retained in retained_paths and duplicate not in retained_paths and retained != duplicate,
              "extra preflight points to the wrong original receipt")
        observed = []
        for entry in entries:
            source, local_path, receipt = physical[entry["path"]]
            check(receipt["mode"] == "preflight" and receipt["run_id"] == pair["run_id"]
                  and receipt["validation"]["status"] == entry["status"] == "valid"
                  and entry["sha256"] == source["manifest"]["receipt_sha256"][local_path]
                  and entry["artifact_root"] == source["relative_root"]
                  and entry["source_manifest"] == source["relative_manifest"],
                  "extra preflight provenance differs from its original receipt")
            archive = receipt["artifacts"]["bundle"]
            check(archive["raw_sha256"] == pair["raw_sha256"] and archive["raw_size_bytes"] == pair["raw_size_bytes"],
                  "duplicate preflight does not have identical raw native bytes")
            observed.append(source["verified"][receipt["run_id"]][1]["records"])
        check(observed[0] == observed[1], "duplicate REF preflights have different biological trajectories")
        extras.append(duplicate)
    check(len(extras) == len(set(extras)) and set(extras) == physical.keys() - retained_paths,
          "physical active receipts were omitted without an exact duplicate-preflight proof")
    return len(extras)


def campaign_receipts(manifest, physical):
    active, custody_for, exclusions = {}, {}, []
    plan = manifest["plan"]
    selected = {row["case_id"] for row in plan if row["mode"] == "direct"}
    check(selected == set(CASE_IDS), "aggregate direct recipe does not contain all canonical cases")
    verify_recipe(plan, selected, True, 4)
    paths = set()
    for planned, entry in zip(plan, manifest["runs"], strict=True):
        run_id = planned["run_id"]
        if isinstance(entry, dict):
            check(entry == planned, "aggregate pending descriptor differs from the plan")
            exclusions.append({"run_id": run_id, "validation": "pending", "errors": []})
            continue
        check(entry not in paths, f"aggregate selected a physical receipt twice: {entry}")
        paths.add(entry)
        source, local_path, receipt = physical[entry]
        check(source["relative_root"] == manifest["receipt_artifact_roots"][entry]
              and source["manifest"]["receipt_sha256"][local_path] == manifest["receipt_sha256"][entry],
              f"aggregate changed original path or receipt SHA-256: {entry}")
        for key in ("run_id", "case_id", "depth", "mode", "depends_on", "checkpoint_run_id", "boundary", "optional"):
            check(receipt[key] == planned[key], f"aggregate chose a receipt with wrong {key}: {entry}")
        if receipt["validation"]["status"] == "valid":
            active[run_id] = source["verified"][run_id]
            custody_for[run_id] = source["custody"]
        else:
            exclusions.append({"run_id": run_id, "validation": receipt["validation"]["status"],
                               "errors": receipt["errors"]})
    check(paths == manifest["receipt_artifact_roots"].keys() == manifest["receipt_sha256"].keys()
          and len(paths) == manifest["aggregate"]["unique_active_receipts"],
          "aggregate active receipt indexes do not describe the same paths")
    duplicate_count = verify_duplicate_preflights(manifest, physical, paths)
    return active, custody_for, exclusions, selected, duplicate_count


def supervisor_evidence(campaign, sources, pilot):
    relative = "parallel-cases/supervisor.json"
    path = safe_path(campaign, relative)
    record = document(path.read_bytes())
    pilot_case = pilot["manifest"]["pilot"]["case_id"]
    check(record["schema_version"] == "controlled-parallel-cases-1" and record["status"] == "completed"
          and record["depth"] == 4 and record["pilot_excluded"] == pilot_case and record["stop_reason"] is None,
          "parallel supervisor did not record a completed campaign")
    check(record["global_budget_bytes"] == 10 * 1024**3 and record["per_case_budget_bytes"] == 3 * 1024**3 // 2,
          "parallel supervisor used a different global or worker budget")
    check(0 < record["peak_active_workers"] <= record["max_parallel"] <= 10
          and record["storage_samples"] > 0 and record["elapsed_seconds"] > 0,
          "unexpected concurrency or missing supervisor telemetry")
    check(record["peak_sampled_global_bytes"] >= record["retained_global_bytes_before_supervisor_publish"] > 0,
          "global disk peak is missing the final supervisor sample")
    worker_cases = set(CASE_IDS) - {pilot_case}
    check(record["cases"].keys() == worker_cases, "supervisor worker coverage differs from campaign")
    for case, worker in record["cases"].items():
        source = sources[f"parallel-cases/{worker['manifest']}"]
        check(worker["status"] == "completed" and worker["exit_code"] == 0 and source["selected"] == {case},
              f"supervisor did not complete the matching worker for {case}")
    return {
        "sha256": file_hash(path), "completed_workers": len(worker_cases),
        "configured_max_parallel": record["max_parallel"], "peak_active_workers": record["peak_active_workers"],
        "global_budget_bytes": record["global_budget_bytes"], "per_case_budget_bytes": record["per_case_budget_bytes"],
        "sampled_peak_global_bytes": record["peak_sampled_global_bytes"],
        "sampled_global_overage_bytes": max(0, record["peak_sampled_global_bytes"] - record["global_budget_bytes"]),
        "retained_before_supervisor_publish_bytes": record["retained_global_bytes_before_supervisor_publish"],
        "storage_samples": record["storage_samples"], "elapsed_seconds": record["elapsed_seconds"],
        "host_cpu_samples": record["host_cpu_samples"], "mean_host_cpu_percent": record["mean_host_cpu_percent"],
        "peak_host_cpu_percent": record["peak_host_cpu_percent"],
    }


def audit_aggregate(path, manifest, base, wire_reader, pilot_path, reference_path, reference_root, workers):
    verify_experiment_header(manifest)
    check(manifest["cross_build"] is not None, "required clang comparisons absent from campaign design")
    check(manifest["base_revision"] == BASE_REVISION and manifest["base_file_sha256"] == BASE_SHA,
          "aggregate base ancestry differs from original sources")
    campaign = path.parent
    sources, physical, pilot = campaign_sources(campaign, manifest, base, wire_reader, workers)
    check(pilot["manifest"]["plan"] == manifest["plan"], "aggregate changed the original pilot campaign plan")
    supervisor = supervisor_evidence(campaign, sources, pilot)
    active, custody_for, exclusions, selected, duplicate_count = campaign_receipts(manifest, physical)
    direct, preflights, exports, comparisons = verify_comparisons(active, custody_for.__getitem__, selected)
    reused = None
    if pilot_path is not None:
        original = pilot["manifest"]
        reused = verify_pilot(pilot_path, original["pilot"], original["plan"], pilot["run_paths"],
                             original["receipt_sha256"], 4)
        check(all(custody_for[run_id].root == pilot["custody"].root for run_id in original["pilot"]["run_ids"]),
              "aggregate substituted a different origin for a pilot receipt")
    comparison = None
    if reference_path is not None:
        newer = {receipt["case_id"]: summary for receipt, summary in active.values() if receipt["mode"] == "direct"}
        comparison = compare_prior(reference_path, reference_root or reference_path.resolve(strict=True).parent,
                                   newer, base, wire_reader)
    source_storage = {relative: source["storage"] for relative, source in sources.items()}
    storage = {key: sum(record[key] for record in source_storage.values()) for key in (
        "audited_unique_archive_count", "audited_expanded_archive_bytes", "retained_archive_bytes",
        "retained_evidence_bytes", "native_child_elapsed_seconds",
    )}
    storage["unreferenced_archives"] = [
        f"{source['relative_root']}/{archive}" for source in sources.values()
        for archive in source["storage"]["unreferenced_archives"]
    ]
    storage["campaign_observed_retained_bytes"] = scoped_size(campaign)
    check(supervisor["retained_before_supervisor_publish_bytes"] >= storage["retained_evidence_bytes"],
          "global retained sample does not cover the verified physical evidence")
    check(storage["campaign_observed_retained_bytes"] <= 10 * 1024**3, "campaign retained more than its 10 GiB budget")
    return {
        "manifest_sha256": file_hash(path), "base_file_sha256": BASE_SHA, "tested_build_revision": REVISION,
        "depth": 4, "archive_scan_workers": workers,
        "executables": {compiler: {"path": executable, "sha256": digest}
                        for compiler, (executable, digest, _) in COMPILERS.items()},
        "canonical_cases": sorted(case["case_id"] for case in manifest["cases"]),
        "selected_cases": sorted(selected), "valid_direct_cases": direct,
        "valid_receipts_by_mode": dict(Counter(receipt["mode"] for receipt, _ in active.values())),
        "receipt_exclusions": exclusions, "run_count_planned": len(manifest["plan"]), "valid_receipt_count": len(active),
        "active_physical_receipts": len(physical), "extra_exact_preflights": duplicate_count,
        "physical_attempt_receipts": sum(len(source["attempts"]) for source in sources.values()),
        "reused_pilot_receipt_count": reused, "pilot_manifest_sha256": None if pilot_path is None else file_hash(pilot_path),
        "preflights": preflights, "lod_exports": exports, "comparisons": comparisons, "storage": storage,
        "supervisor": supervisor, "source_storage": source_storage, "descriptive_refinement": comparison,
    }


def audit(manifest_path, base_path, wire_reader, depth, pilot_path=None, evidence_root=None,
          reference_path=None, reference_root=None, workers=1, budget_gib=10):
    manifest_path = manifest_path.resolve(strict=True)
    manifest = document(manifest_path.read_bytes())
    check(file_hash(base_path) == BASE_SHA, "reference base SHA-256 differs from frozen contract")
    base = document(base_path.read_bytes())
    for path, digest, _ in COMPILERS.values():
        check(file_hash(Path(path)) == digest, f"verified runtime binary has changed: {path}")
    if "receipt_artifact_roots" in manifest:
        check(evidence_root is None and depth == 4, "aggregate source audit requires depth 4 and its campaign root")
        return audit_aggregate(manifest_path, manifest, base, wire_reader, pilot_path, reference_path, reference_root, workers)
    if evidence_root is not None:
        check(manifest["pilot_status"] == "valid" and manifest["stop_reason"] == "pilot-complete",
              "explicit evidence root is only for a saved stopped-pilot manifest")
    custody = Custody(evidence_root or manifest_path.parent, wire_reader)
    source = scan_source(manifest, custody, base, depth)
    verified, selected = source["verified"], source["selected"]
    plan = manifest["plan"]
    direct, preflights, exports, comparisons = verify_comparisons(verified, lambda _: custody, selected)
    reused = None if pilot_path is None else verify_pilot(
        pilot_path, manifest["pilot"], plan, source["run_paths"], manifest["receipt_sha256"], depth,
    )
    check(budget_gib == 10 or depth == 5 and budget_gib == 6, "unsupported execution budget")
    storage = verify_telemetry(manifest, source["attempts"], custody, evidence_root is None, budget_gib * 1024**3)
    comparison = None
    if reference_path is not None:
        check(depth == 4, "reference-manifest comparison is for new depth-4 evidence")
        newer = {receipt["case_id"]: summary for receipt, summary in verified.values() if receipt["mode"] == "direct"}
        comparison = compare_prior(reference_path, reference_root or reference_path.resolve(strict=True).parent,
                                   newer, base, wire_reader)
    return {
        "manifest_sha256": file_hash(manifest_path), "base_file_sha256": BASE_SHA, "tested_build_revision": REVISION,
        "depth": depth,
        "executables": {compiler: {"path": path, "sha256": digest} for compiler, (path, digest, _) in COMPILERS.items()},
        "canonical_cases": sorted(source["cases"]), "selected_cases": sorted(selected), "valid_direct_cases": direct,
        "valid_receipts_by_mode": dict(source["coverage"]), "receipt_exclusions": source["exclusions"],
        "run_count_planned": len(plan), "valid_receipt_count": len(verified), "reused_pilot_receipt_count": reused,
        "pilot_manifest_sha256": None if pilot_path is None else file_hash(pilot_path),
        "preflights": preflights, "lod_exports": exports, "comparisons": comparisons, "storage": storage,
        "descriptive_refinement": comparison,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--depth", type=int, choices=(1, 4, 5), default=1)
    parser.add_argument("--budget-gib", type=int, choices=(6, 10), default=10)
    parser.add_argument("--wire-reader", type=Path, default=Path(__file__).resolve().parents[2] / "controlled_runner.py",
                        help="trusted tooling source supplying the bounded native JSON wire reader")
    parser.add_argument("--evidence-root", type=Path, help="experiment root when auditing a saved stopped pilot")
    parser.add_argument("--pilot-manifest", type=Path)
    parser.add_argument("--reference-manifest", type=Path, help="completed depth-1 manifest for descriptive comparison")
    parser.add_argument("--reference-evidence-root", type=Path, help="depth-1 evidence root if using a manifest copy")
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=1,
                        help="read-only original-source audit processes for an aggregate manifest")
    parser.add_argument("--require-matrix", action="store_true", help="require all 235 same-depth receipts including clang")
    args = parser.parse_args()
    try:
        wire_reader = load_wire_reader(args.wire_reader)
        reference_root = args.reference_evidence_root
        if reference_root is not None:
            check(args.reference_manifest is not None, "reference evidence root requires a reference manifest")
            reference_root = reference_root.resolve(strict=True)
        evidence_root = args.evidence_root.resolve(strict=True) if args.evidence_root is not None else None
        result = audit(args.manifest, args.base, wire_reader, args.depth, args.pilot_manifest, evidence_root,
                       args.reference_manifest, reference_root, args.workers, args.budget_gib)
        if args.require_matrix:
            check(set(result["valid_direct_cases"]) == set(CASE_IDS) and result["valid_receipt_count"] == 235
                  and result["run_count_planned"] == 235 and not result["receipt_exclusions"]
                  and len(result["preflights"]) == len(result["lod_exports"]) == 4
                  and result["comparisons"]["plant_v1"] == 3 and result["comparisons"]["cross"] == 12
                  and result["comparisons"]["split_at_27"] == 12 and not result["storage"]["unreferenced_archives"],
                  f"depth-{args.depth} coverage is incomplete")
            check(result["reused_pilot_receipt_count"] == 21, "complete audit requires the preserved pilot index")
            if "active_physical_receipts" in result:
                check(result["active_physical_receipts"] == 239 and result["extra_exact_preflights"] == 4,
                      "full campaign must retain all four independently executed duplicate REF preflights")
    except (ValueError, KeyError, TypeError, OSError, EOFError) as error:
        parser.exit(2, f"execution audit: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
