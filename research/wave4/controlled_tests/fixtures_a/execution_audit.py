"""Read-only independent evidence audit for the verified depth-1 execution."""

import argparse
import gzip
import hashlib
import json
import math
import re
import stat
from collections import Counter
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
MAX_RAW_BUNDLE = 128 * 1024**2  # audit bound for a single depth-1 bundle
CHUNK = 1024**2
_SPACE = re.compile(r"[ \n\r\t]*")
_JSON_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[ \n\r\t]+')
_HEX_SHA256 = re.compile(r"[a-f0-9]{64}")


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


def native_case_digest(text):
    # Locate the scenario value within the already strict-parsed native bundle.
    decoder = json.JSONDecoder()
    position = _SPACE.match(text).end() + 1
    while True:
        key, end = decoder.raw_decode(text, _SPACE.match(text, position).end())
        begin = _SPACE.match(text, _SPACE.match(text, end).end() + 1).end()
        _, end = decoder.raw_decode(text, begin)
        if key == "scenario":
            tokens = _JSON_TOKEN.sub(lambda match: match[0] if match[0].startswith('"') else "", text[begin:end])
            return hashlib.sha256(tokens.encode("utf-8")).hexdigest()
        position = _SPACE.match(text, end).end() + 1


def canonical_case(base, case_id):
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
        "initial": {"subdivision_depth": 1, "light_mode": "geometry-resolved-direct",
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
    def __init__(self, root):
        self.root = root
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
            check(type(artifact["raw_size_bytes"]) is int and 0 < artifact["raw_size_bytes"] <= MAX_RAW_BUNDLE,
                  f"unexpected depth-1 raw archive size: {relative}")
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

    def inspect(self, artifact):
        relative = artifact["path"]
        path = self.verify(artifact)
        if relative not in self.bundles:
            text = load_bundle(path)
            self.bundles[relative] = inspect_bundle(text)
        return self.bundles[relative]


def load_bundle(path):
    with gzip.open(path, "rb") as stream:
        raw = stream.read(MAX_RAW_BUNDLE + 1)
    check(len(raw) <= MAX_RAW_BUNDLE, f"depth-1 bundle exceeds audit bound: {path}")
    return raw.decode("utf-8")


def inspect_bundle(text):
    bundle = document(text)
    target = bundle["committed_day"]
    check(type(target) is int and 0 <= target <= 80, "invalid committed bundle horizon")
    check([day["day"] for day in bundle["days"]] == list(range(1, target + 1))
          and [state["day"] for state in bundle["snapshots"]] == list(range(target + 1)),
          "out of order or incomplete native days/snapshots")
    check(fingerprint(bundle["closing_state"]) == fingerprint(bundle["snapshots"][-1]),
          "native closing state differs from last snapshot")
    hashes = bundle["daily_hashes"]
    check(len(hashes) == target + 1 and all(isinstance(row, list) and len(row) == 16
          and all(type(value) is int and 0 <= value <= 255 for value in row) for row in hashes), "invalid biology hash array")
    implementation = bundle["implementation"]
    tag = bundle["format"]
    check(tag in (CONTROLLED + "-run-1", PLANT + "-run-1"), f"unexpected native format {tag}")
    controlled = tag == CONTROLLED + "-run-1"
    case_digest = None
    if controlled:
        case_digest = native_case_digest(text)
        check(case_digest == bundle["case_sha256"] and bundle["forcing_horizon"] == 80
              and bundle["subdivision_depth"] == 1, "controlled bundle digest, forcing horizon or depth mismatch")
        for key in ("case_id", "demand_rule", "source_rule"):
            check(bundle[key] == bundle["scenario"][key], f"mismatched embedded {key}")
        check(implementation["base_revision"] == BASE_REVISION and implementation["base_file_sha256"] == BASE_SHA
              and implementation["hash_policy"] == {"case": CASE_HASH_POLICY, "biology": BIOLOGY_HASH_POLICY}
              and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", implementation["build"]["nlohmann_json_version"]),
              "mismatched native base/hash policy or missing serializer pin")
    expected_events = [event for day in bundle["scenario"]["days"] for event in day["events"]]
    observed_events = [(day["day"], event["kind"], event["organ_id"]) for day in bundle["days"]
                       for event in day["events"] if event["kind"] in {"thin_fruit", "prune_leaf", "harvest_ripe_fruit"}]
    check(observed_events == ([(28, "thin_fruit", 34)] if expected_events and target >= 28 else []),
          "native management delivery differs from the canonical schedule")
    lod = verify_removal(bundle) if expected_events and target >= 28 else None
    return {
        "tag": tag, "day": target, "case_sha256": case_digest, "scenario": fingerprint(bundle["scenario"]),
        "native_build": implementation["build"], "closing": fingerprint(bundle["closing_state"]),
        "parameters": fingerprint(implementation["resolved_parameters"]),
        "source_parameters": fingerprint(implementation.get("resolved_source_parameters")),
        "records": {field: [fingerprint(value) for value in bundle[field]] for field in PREFIX_FIELDS},
        "legacy_diagnostics": [fingerprint({key: value for key, value in day.items() if key not in DAY_EXTRAS})
                               for day in bundle["days"]],
        "opening_27": bundle["snapshots"][27] if target >= 27 else None, "lod": lod,
        "set_34_days": [day["day"] for day in bundle["days"] for event in day["events"]
                        if event["kind"] == "fruit_set" and event["organ_id"] == 34],
        "first_ripe_day": next((day["day"] for day in bundle["days"] for event in day["events"]
                                if event["kind"] == "ripe"), None),
    }


def close(actual, expected):
    return (math.isfinite(actual) and math.isfinite(expected)
            and abs(actual - expected) <= 1e-10 + 1e-10 * max(abs(actual), abs(expected)))


def verify_removal(bundle):
    opening = bundle["snapshots"][27]
    attached = {organ["id"]: organ for organ in opening["organs"] if organ["attached"]}
    fruit = attached[34]["structural_dm_mg"]
    reserve = opening["reserve_ch2o_mg"]
    attributed = reserve * fruit / math.fsum(organ["structural_dm_mg"] for organ in attached.values())
    day_28 = bundle["days"][27]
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
    for snapshot, day in zip(bundle["snapshots"][28:], bundle["days"][27:], strict=True):
        fruit_slot = [organ for organ in snapshot["organs"] if organ["parent_id"] == 18 and organ["slot"] == 1]
        check(len(fruit_slot) == 1 and fruit_slot[0]["id"] == 34, "removed fruit slot was recycled")
        tombstone = fruit_slot[0]
        check(tombstone["attached"] is False and tombstone["ripe"] is False and tombstone["removal_day"] == 28
              and tombstone["structural_dm_mg"] == 0 and close(tombstone["exported_structural_dm_mg"], fruit),
              "removed fruit tombstone differs from the completed export")
        for row in day["growth"]:
            if row["organ_id"] == 34:
                check(all(row[field] == 0 for field in ("eligible_gain_dm_mg", "demand_ch2o_mg",
                          "allocation_ch2o_mg", "structural_gain_dm_mg")), "removed fruit received growth or demand")
        check(all(row["leaf_id"] != 34 for row in day["opening_patches"])
              and all(row["leaf_id"] != 34 for interval in day["intervals"] for row in interval["patches"]),
              "removed fruit participated in the optical source")
    return {"day": 28, "organ_id": 34, "fruit_dm_mg": fruit, "reserve_ch2o_mg": attributed}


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


def verify_case_inputs(manifest, custody, base):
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
        check(case_id in CASE_IDS and type(depth) is int and depth == 1 and case_id not in cases,
              f"unexpected case descriptor: {case_id}/{depth}")
        check(source_cases[(case_id, 1)] == row, f"original and experiment case descriptors differ: {case_id}")
        scenario_artifact = manifest["case_artifacts"][f"{case_id}-depth-1"]
        scenario = document(custody.verify(scenario_artifact).read_bytes())
        expected = canonical_case(base, case_id)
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
    summary = custody.inspect(artifacts["bundle"])
    expected = scenario
    if mode == "plant-v1":
        expected = legacy_case(scenario)
        supplied = document(custody.verify(artifacts["plant_v1_scenario"]).read_bytes())
        check(encoded(supplied) == encoded(expected), f"plant-v1 input projection mismatch: {case}")
    closing = document(custody.verify(artifacts["stdout"]).read_bytes())
    check(summary["scenario"] == fingerprint(expected) and summary["native_build"] == receipt["build"]["native_metadata"]
          and summary["case_sha256"] == receipt["case_sha256"] and summary["day"] == target
          and summary["closing"] == fingerprint(closing) and summary["first_ripe_day"] == receipt["first_ripe_day"],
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


def verify_comparisons(verified, custody, selected):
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
                left = document(load_bundle(custody.verify(receipt["artifacts"]["bundle"])))
                right = document(load_bundle(custody.verify(direct["artifacts"]["bundle"])))
                for key in ("days", "snapshots"):
                    compare_tolerant(left[key], right[key], f"{case}/{key}")
            evidence["cross"] += 1
            evidence["cross_exact_records"] += exact
            evidence["cross_equal_biology_hashes"] += summary["records"]["daily_hashes"] == direct_summary["records"]["daily_hashes"]
        else:
            raise ValueError(f"unrecognized mode: {mode}")
    complete_cases = sorted(case for case in selected if (case, "direct", None) in groups)
    return complete_cases, preflights, exports, evidence


def verify_telemetry(manifest, receipts, custody):
    telemetry = manifest["telemetry"]
    for key in ("sampled_peak_total_bytes", "sampled_peak_scratch_bytes", "sample_count"):
        check(type(telemetry[key]) is int and telemetry[key] > 0, f"invalid sampled telemetry {key}")
    check(telemetry["sampled_peak_total_bytes"] >= telemetry["sampled_peak_scratch_bytes"],
          "sampled scratch exceeds sampled total")
    for key in ("sampled_peak_total_bytes", "sampled_peak_scratch_bytes"):
        check(telemetry[key] >= max(receipt["telemetry"][key] for receipt in receipts),
              f"aggregate telemetry drops an attempt peak: {key}")
    root = custody.root
    control = sum((root / name).stat().st_size for name in ("manifest.json", ".runner.lock"))
    retained = scoped_size(root) - control
    archives = scoped_size(root / "archives")
    check(retained == telemetry["retained_evidence_bytes"] and archives == telemetry["retained_archive_bytes"],
          "measured retained bytes differ from the actual evidence directory")
    budget = manifest["storage"]["budget_bytes"]
    check(budget == 10 * 1024**3, "the archived execution used a different disk budget")
    actual_archives = {item.relative_to(root).as_posix() for item in (root / "archives").glob("*.csrun.gz")}
    indexed_archives = {path for path, artifact in custody.artifacts.items() if "compression" in artifact}
    return telemetry | {
        "audited_unique_archive_count": len(indexed_archives),
        "unreferenced_archives": sorted(actual_archives - indexed_archives),
        "audited_expanded_archive_bytes": sum(artifact.get("raw_size_bytes", 0) for artifact in custody.artifacts.values()),
        "native_child_elapsed_seconds": math.fsum(receipt["process"]["elapsed_seconds"] for receipt in receipts
                                                 if receipt["process"] is not None),
        "budget_bytes": budget,
    }


def verify_pilot(path, final_index, plan, run_paths, receipt_hashes):
    pilot = document(path.read_bytes())
    ids = pilot["pilot"]["run_ids"]
    check(pilot["pilot_status"] == "valid" and pilot["stop_reason"] == "pilot-complete"
          and pilot["pilot"] == final_index and final_index["case_id"] == "CTRLPLANT-REF-D1S1" and final_index["depth"] == 1
          and ids == [row["run_id"] for row in plan[:len(ids)]] and pilot["plan"] == plan,
          "pilot snapshot is not the validated stopped phase")
    old_paths = {run["run_id"]: entry for run, entry in zip(plan, pilot["runs"], strict=True) if isinstance(entry, str)}
    check(set(old_paths) == set(ids), "pilot snapshot includes completed evidence outside the pilot")
    check(all(run_paths[run_id] == entry and receipt_hashes[entry] == pilot["receipt_sha256"][entry]
              for run_id, entry in old_paths.items()), "pilot receipt paths or hashes changed")
    return len(old_paths)


def verify_recipe(plan, selected, with_cross):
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
        check(row["depth"] == 1 and encoded(row["target_day"]) == encoded(target),
              f"incorrect target or depth for {row['run_id']}")


def audit(manifest_path, base_path, pilot_path=None):
    manifest_path = manifest_path.resolve(strict=True)
    manifest = document(manifest_path.read_bytes())
    check(manifest["schema_version"] == "controlled-experiment-1" and manifest["synthetic"] is False,
          "expected actual controlled-experiment-1 evidence")
    check(file_hash(base_path) == BASE_SHA, "reference base SHA-256 differs from frozen contract")
    base = document(base_path.read_bytes())
    for path, digest, _ in COMPILERS.values():
        check(file_hash(Path(path)) == digest, f"verified runtime binary has changed: {path}")
    verify_build(manifest["build"], PRIMARY)
    if manifest["cross_compiler_requested"]:
        verify_build(manifest["cross_build"], SECONDARY)
    custody = Custody(manifest_path.parent)
    check(file_hash(custody.verify(manifest["validator_source"])) == manifest["validator_sha256"],
          "archived validator source differs from the manifest identity")
    cases = verify_case_inputs(manifest, custody, base)
    seen_paths, run_paths, verified, attempts = set(), {}, {}, []
    coverage, exclusions = Counter(), []
    plan = manifest["plan"]
    plan_by_id = {row["run_id"]: row for row in plan}
    check(len(plan_by_id) == len(plan), "duplicate planned run ID")
    selected = {row["case_id"] for row in manifest["selected_cases"]}
    check(selected and all(type(row["depth"]) is int and row["depth"] == 1 for row in manifest["selected_cases"])
          and selected <= cases.keys(), "unexpected selected case or depth")
    verify_recipe(plan, selected, manifest["cross_compiler_requested"])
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
    direct, preflights, exports, comparisons = verify_comparisons(verified, custody, selected)
    reused = None if pilot_path is None else verify_pilot(
        pilot_path, manifest["pilot"], plan, run_paths, manifest["receipt_sha256"],
    )
    storage = verify_telemetry(manifest, attempts, custody)
    return {
        "manifest_sha256": file_hash(manifest_path), "base_file_sha256": BASE_SHA, "tested_build_revision": REVISION,
        "executables": {compiler: {"path": path, "sha256": digest} for compiler, (path, digest, _) in COMPILERS.items()},
        "canonical_cases": sorted(cases), "selected_cases": sorted(selected), "valid_direct_cases": direct,
        "valid_receipts_by_mode": dict(coverage), "receipt_exclusions": exclusions,
        "run_count_planned": len(plan), "valid_receipt_count": len(verified), "reused_pilot_receipt_count": reused,
        "pilot_manifest_sha256": None if pilot_path is None else file_hash(pilot_path),
        "preflights": preflights, "lod_exports": exports, "comparisons": comparisons, "storage": storage,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--pilot-manifest", type=Path)
    parser.add_argument("--require-matrix", action="store_true", help="require all 235 depth-1 receipts including clang")
    args = parser.parse_args()
    try:
        result = audit(args.manifest, args.base, args.pilot_manifest)
        if args.require_matrix:
            check(set(result["valid_direct_cases"]) == set(CASE_IDS) and result["valid_receipt_count"] == 235
                  and result["run_count_planned"] == 235 and not result["receipt_exclusions"]
                  and len(result["preflights"]) == len(result["lod_exports"]) == 4
                  and result["comparisons"]["plant_v1"] == 3 and result["comparisons"]["cross"] == 12
                  and result["comparisons"]["split_at_27"] == 12 and not result["storage"]["unreferenced_archives"],
                  "depth-1 coverage is incomplete")
            check(result["reused_pilot_receipt_count"] == 21, "complete audit requires the preserved pilot index")
    except (ValueError, KeyError, TypeError, OSError, EOFError) as error:
        parser.exit(2, f"execution audit: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
