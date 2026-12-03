"""Generate the admitted W4 controlled inputs from the pinned plant-v1 scenario."""

import argparse
import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path

BASE_REVISION = "b8fa660"
BASE_FILE_SHA256 = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"
DESIGN_ORIGIN = "W4_CONTROLLED_COMPARISON_CONTRACT.md v1"
DEPTHS = (1, 4, 5)
DEMAND_RULES = ("absolute-headroom", "daily-increment")
SOURCE_RULES = ("linear-beer-quantum-slope", "patch-leaf-response")
CASES = {
    f"CTRLPLANT-{treatment}-D{d}S{s}": (treatment, demand, source)
    for treatment in ("REF", "SHA", "LOD")
    for d, demand in enumerate(DEMAND_RULES)
    for s, source in enumerate(SOURCE_RULES)
}
PROVENANCE_POINTERS = ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days")
NATIVE_HASH_POLICY = "sha256-nlohmann-json-compact-utf8-v1"

# A string (including escaped quotes and whitespace) is retained byte for byte.
_STRING_OR_SPACE = re.compile(rb'"(?:[^"\\]|\\.)*"|[ \t\r\n]+')
_JSON_SPACE = re.compile(r"[ \t\r\n]*")


def _selection(values, allowed, value_type, label):
    values = tuple(values)
    if not values:
        raise ValueError(f"select at least one {label}")
    selected = set()
    for value in values:
        if type(value) is not value_type or value not in allowed:
            raise ValueError(f"invalid {label} {value!r}; expected one of {', '.join(map(str, allowed))}")
        if value in selected:
            raise ValueError(f"duplicate {label} {value!r}")
        selected.add(value)
    return tuple(value for value in allowed if value in selected)


def _case_document(base, case_id, depth):
    treatment, demand, source = CASES[case_id]
    document = copy.deepcopy(base)
    document["format"] = "cropsim-w4-controlled-scenario-1"
    document["model_profile"] = {"id": "twiggy-red-controlled-comparison", "version": 1}
    document["case_id"] = case_id
    document["demand_rule"] = demand
    document["source_rule"] = source
    document["initial"]["subdivision_depth"] = depth
    for pointer in PROVENANCE_POINTERS:
        document["provenance"][pointer] = {
            "confidence": "D",
            "origin": DESIGN_ORIGIN,
            "units": "see resolved parameters",
            "description": pointer,
        }
    if treatment == "SHA":
        for day in document["days"]:
            for interval in day["intervals"]:
                for beam in interval["beams"]:
                    beam["normal_par_umol_photons_m2_s"] = 115.0
    if treatment == "LOD":
        document["days"][27]["events"] = [{"kind": "thin_fruit", "organ_id": 34}]
    return document


def _write_json(path, document):
    data = (json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    with path.open("xb") as file:
        file.write(data)
    return hashlib.sha256(data).hexdigest()


def generate_cases(base_path, output_root, case_ids=None, depths=(1, 4, 5)):
    """Write the selected inputs and a byte-identity manifest under a new directory."""
    case_ids = _selection(CASES if case_ids is None else case_ids, CASES, str, "case ID")
    depths = _selection(depths, DEPTHS, int, "depth")
    data = Path(base_path).read_bytes()
    base_sha256 = hashlib.sha256(data).hexdigest()
    if base_sha256 != BASE_FILE_SHA256:
        raise ValueError(f"base SHA-256 mismatch: expected {BASE_FILE_SHA256}, got {base_sha256}")
    base = json.loads(data)

    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=False)
    manifest = {
        "schema_version": "controlled-cases-1",
        "base_file_sha256": base_sha256,
        "base_revision": BASE_REVISION,
        "synthetic": False,
        "cases": [],
    }
    for case_id in case_ids:
        (root / case_id).mkdir()
        for depth in depths:
            relative_path = Path(case_id, f"depth-{depth}.json")
            document = _case_document(base, case_id, depth)
            input_sha256 = _write_json(root / relative_path, document)
            manifest["cases"].append({
                "case_id": case_id,
                "depth": depth,
                "input_path": relative_path.as_posix(),
                "input_raw_sha256": input_sha256,
                "demand_rule": document["demand_rule"],
                "source_rule": document["source_rule"],
            })
    _write_json(root / "manifest.json", manifest)
    return manifest


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("JSON object contains duplicate keys")
    return result


def _reject_constant(token):
    raise ValueError(f"invalid JSON number {token}")


def _native_keys(pairs):
    result = _unique_keys(pairs)
    if list(result) != sorted(result):
        raise ValueError("native scenario keys are not in nlohmann default order")
    return result


def _read_json(text, object_pairs_hook=_unique_keys):
    return json.loads(text, object_pairs_hook=object_pairs_hook, parse_constant=_reject_constant)


def _same_json(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same_json(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(_same_json(a, b) for a, b in zip(left, right, strict=True))
    if isinstance(left, float):
        return math.isfinite(left) and left.hex() == right.hex()
    return left == right


def verify_native_scenario_digest(input_path, native_scenario_json, expected_digest):
    """Check a native-emitted scenario against the input and its native digest.

    Pass the raw scenario value emitted by nlohmann, before parsing or re-encoding
    that value in Python. Its serialized numeric lexemes supply the compact hash.
    """
    if isinstance(native_scenario_json, str):
        native_scenario_json = native_scenario_json.encode("utf-8")
    input_document = _read_json(Path(input_path).read_text(encoding="utf-8"))
    native_document = _read_json(native_scenario_json.decode("utf-8"), object_pairs_hook=_native_keys)
    if not _same_json(input_document, native_document):
        raise ValueError("native scenario differs from the input, including JSON numeric types")
    compact = _STRING_OR_SPACE.sub(
        lambda match: match[0] if match[0].startswith(b'"') else b"",
        native_scenario_json,
    )
    actual_digest = hashlib.sha256(compact).hexdigest()
    if actual_digest != expected_digest:
        raise ValueError(f"native case SHA-256 mismatch: bundle says {expected_digest!r}, computed {actual_digest}")
    return actual_digest


def _raw_top_level_value(text, field):
    # Called after a strict parse confirms that the enclosing object has this key.
    decoder = json.JSONDecoder()
    position = _JSON_SPACE.match(text).end() + 1
    while True:
        key, key_end = decoder.raw_decode(text, _JSON_SPACE.match(text, position).end())
        colon = _JSON_SPACE.match(text, key_end).end()
        start = _JSON_SPACE.match(text, colon + 1).end()
        _, end = decoder.raw_decode(text, start)
        if key == field:
            return text[start:end]
        position = _JSON_SPACE.match(text, end).end() + 1


def verify_native_identity(input_path, bundle_path):
    """Check identity in a day-zero bundle from a host-verified executable."""
    limit = 16 * 1024 * 1024
    with Path(bundle_path).open("rb") as file:
        raw = file.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("bundle exceeds the 16 MiB limit for day-zero verification")
    text = raw.decode("utf-8")
    bundle = _read_json(text)
    if not isinstance(bundle, dict) or bundle.get("format") != "cropsim-w4-controlled-run-1":
        raise ValueError("expected a cropsim-w4-controlled-run-1 bundle")
    if not _same_json(bundle.get("committed_day"), 0) or not _same_json(bundle.get("forcing_horizon"), 80):
        raise ValueError("expected an 80-day scenario committed through day zero")
    implementation = bundle.get("implementation")
    if not isinstance(implementation, dict) or implementation.get("hash_policy", {}) != {
        "case": NATIVE_HASH_POLICY,
        "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1",
    }:
        raise ValueError("bundle does not declare the controlled-v1 hash policy")
    if (implementation.get("base_revision"), implementation.get("base_file_sha256")) != (
        BASE_REVISION, BASE_FILE_SHA256,
    ):
        raise ValueError("bundle does not declare the pinned base identity")
    build = implementation.get("build")
    version = build.get("nlohmann_json_version") if isinstance(build, dict) else None
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("bundle does not declare the native JSON serializer version")
    scenario = bundle.get("scenario")
    if not isinstance(scenario, dict) or scenario.get("format") != "cropsim-w4-controlled-scenario-1":
        raise ValueError("bundle is missing its controlled scenario")
    for key in ("case_id", "demand_rule", "source_rule"):
        if key not in scenario or bundle.get(key) != scenario[key]:
            raise ValueError(f"bundle {key} differs from its embedded scenario")
    initial = scenario.get("initial")
    depth = initial.get("subdivision_depth") if isinstance(initial, dict) else None
    if type(depth) is not int or depth not in DEPTHS or not _same_json(bundle.get("subdivision_depth"), depth):
        raise ValueError("bundle subdivision_depth differs from its embedded scenario")
    return verify_native_scenario_digest(input_path, _raw_top_level_value(text, "scenario"), bundle.get("case_sha256"))


def _verify_cli(argv):
    parser = argparse.ArgumentParser(description="Verify input identity in a host-verified native day-zero bundle.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        digest = verify_native_identity(args.input, args.bundle)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Verified native case SHA-256 {digest}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "verify-native":
        _verify_cli(argv[1:])
        return
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Use verify-native --help for the native day-zero bundle identity check.",
    )
    parser.add_argument("--base", type=Path, required=True, help="pinned original w4_plant_v1.json")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--cases", nargs="+", choices=CASES, help="case IDs (default: all twelve)")
    parser.add_argument("--depths", nargs="+", type=int, choices=DEPTHS, default=DEPTHS, help="default: 1 4 5")
    args = parser.parse_args(argv)
    try:
        manifest = generate_cases(args.base, args.out, args.cases, args.depths)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Wrote {len(manifest['cases'])} canonical inputs under {args.out}")


if __name__ == "__main__":
    main()
