"""Verify the frozen W4-84 report manifest and its release inputs."""

from itertools import combinations

from .evidence import CONTRACT, REFERENCE, REFERENCE_PAYLOADS, REPORT, REPORT_CODE
from .evidence import digest, load_outputs, load_reference, parse_json, read, tracked, verify_group


NATIVE = "examples/research/derived_fruit/native_evidence"
RELEASE_SCHEMA = "derived-fruit-report/1"
RELEASE_PATH = f"{REPORT}/manifest.json"
OUTPUT_PATH = f"{REPORT}/outputs.json"
SCIENCE = "docs/science/W4_DERIVED_FRUIT_"
SHARED_BUILD_PATHS = (
    "CMakeLists.txt", "core/CMakeLists.txt", "cli/CMakeLists.txt", "cli/src/main.cpp", "tests/CMakeLists.txt",
    "CMakePresets.json", "cmake/Version.cmake", "cmake/version.hpp.in", "vcpkg.json", "vcpkg-configuration.json",
)
NATIVE_SOURCE_PATHS = (
    "cli/src/cmd_derived_fruit.cpp",
    "core/include/cropsim/research/derived_fruit.hpp",
    "core/include/cropsim/research/derived_fruit_io.hpp",
    "core/src/research/derived_fruit.cpp",
    "core/src/research/derived_fruit_certified.hpp",
    "core/src/research/derived_fruit_io.cpp",
)
RELEASE_GROUPS = {
    "generator": (f"{REPORT_CODE}/__main__.py", f"{REPORT_CODE}/evidence.py",
                  f"{REPORT_CODE}/release.py", f"{REPORT_CODE}/render.py"),
    "contract_science": (SCIENCE + "CONTRACT_SCIENCE_REVIEW.md",),
    "contract_engineering": (SCIENCE + "CONTRACT_ENGINEERING_REVIEW.md",),
    "reference_numerics": (SCIENCE + "REFERENCE_NUMERICAL_REVIEW.md",
                           "research/wave4/derived_fruit/review_checks/audit.py"),
    "reference_engineering": (SCIENCE + "REFERENCE_ENGINEERING_REVIEW.md",
                              "research/wave4/derived_fruit/engineering_checks/probe_reference.py"),
    "reference_evidence": tuple(f"{REFERENCE}/{name}" for name in sorted(REFERENCE_PAYLOADS | {"manifest.json"})),
    "native_evidence": tuple(f"{NATIVE}/{name}" for name in sorted(REFERENCE_PAYLOADS | {"manifest.json"})),
    "native_source": NATIVE_SOURCE_PATHS + SHARED_BUILD_PATHS,
    "native_numerics": (SCIENCE + "NATIVE_NUMERICAL_REVIEW.md", "research/wave4/derived_fruit/review_checks/native_audit.py"),
    "native_engineering": (SCIENCE + "NATIVE_ENGINEERING_REVIEW.md",
                           "research/wave4/derived_fruit/engineering_checks/probe_native.py"),
}


def verify_release():
    manifest = parse_json(read(RELEASE_PATH))
    if (manifest["schema"], manifest["contract"], manifest["native_gate"]) != (
        RELEASE_SCHEMA, CONTRACT, "accepted",
    ):
        raise ValueError("The W4-84 report requires the reviewed native gate")
    pins = manifest["pins"]
    if set(pins) != set(RELEASE_GROUPS):
        raise ValueError("Incomplete W4-84 source, evidence or independent review pins")
    for role, required in RELEASE_GROUPS.items():
        shared = SHARED_BUILD_PATHS if role == "native_source" else ()
        verify_group(pins[role], required, historical=shared)
    if set(pins["generator"]["sha256"]) != tracked(pins["generator"]["revision"], REPORT_CODE):
        raise ValueError("Incomplete W4-84 report generator pins")
    return manifest


def load_native(pins, reference_manifest, reference):
    manifest = parse_json(read(f"{NATIVE}/manifest.json"))
    if (manifest["schema"], manifest["contract"]) != ("derived-fruit-native-verification/1", CONTRACT):
        raise ValueError("Unsupported W4-83 evidence manifest")
    parity_pins = manifest["input_pins"]
    reference_pins = reference_manifest["input_pins"]
    if (set(parity_pins) != (set(reference_pins) | {"frozen_bundle", "native_harness"}) or
        parity_pins["frozen_bundle"] != pins["reference_evidence"] or
        any(parity_pins[role] != group for role, group in reference_pins.items())):
        raise ValueError("W4-83 parity input differs from the accepted W4-82 freeze")
    verify_group(parity_pins["native_harness"], ("tests/capi/derived_fruit_cli.py",))
    trajectories, verification = load_outputs(NATIVE, manifest)
    expected_cases = set(reference) - {"sealed_oxidation_enlarged_boundary"}
    if (not manifest["builds"] or
        manifest["builds"].keys() != trajectories.keys() or
        manifest["builds"].keys() != verification["builds"].keys()):
        raise ValueError("W4-83 evidence requires traces for each tested native build")
    for compiler, build in manifest["builds"].items():
        if (build["source_revision"] != pins["native_source"]["revision"] or
            build["source"] != pins["native_source"]):
            raise ValueError(f"W4-83 build revision differs from the accepted source: {compiler}")
        run = verification["builds"][compiler]
        if set(trajectories[compiler]) != set(reference) or set(run["cases"]) != expected_cases:
            raise ValueError(f"W4-83 missing parity coverage: {compiler}")
        custody = run["artifact_custody"]
        if (custody["late_numerical_failure_exit"] != 3 or
            not custody["prior_artifact_bytes_preserved"] or not custody["no_partial_outputs"]):
            raise ValueError(f"W4-83 artifact custody checks failed: {compiler}")
        for case in expected_cases:
            trace = trajectories[compiler][case]
            verified = run["cases"][case]
            metrics = (*verified["metrics"].values(), *verified["python_reference_metrics"].values())
            if (trace["status"] != reference[case]["status"] or len(trace["rows"]) != verified["rows_checked"] or
                not metrics or any(not 0 <= metric["fraction_of_limit"] <= 1 for metric in metrics)):
                raise ValueError(f"W4-83 comparison differs from its accepted parity record: {compiler} / {case}")
    pairs = verification["compiler_parity"]
    expected_pairs = {frozenset(pair) for pair in combinations(manifest["builds"], 2)}
    if len(pairs) != len(expected_pairs) or {frozenset(pair["builds"]) for pair in pairs} != expected_pairs:
        raise ValueError("W4-83 cross-build parity coverage differs from the executed builds")
    for pair in pairs:
        if set(pair["cases"]) != expected_cases:
            raise ValueError("W4-83 cross-build parity omits an accepted fixture")
    return manifest, trajectories, verification


def load_release():
    manifest = verify_release()
    reference = load_reference()
    return manifest, reference, load_native(manifest["pins"], reference[0], reference[1])


def check_frozen_output(payload):
    outputs = parse_json(read(OUTPUT_PATH))
    expected = {"schema": RELEASE_SCHEMA, "sha256": {
        "index.html": digest(payload), "manifest.json": digest(read(RELEASE_PATH)),
    }}
    if outputs != expected:
        raise ValueError(f"W4-84 output SHA-256 receipts differ from the frozen manifest: {OUTPUT_PATH}")
