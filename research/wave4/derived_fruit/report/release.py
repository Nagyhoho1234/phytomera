"""Verify the frozen W4-84 report manifest and its release inputs."""

from .evidence import CONTRACT, REFERENCE, REFERENCE_PAYLOADS, REPORT, REPORT_CODE
from .evidence import load_outputs, load_reference, parse_json, read, tracked, verify_group


NATIVE = "examples/research/derived_fruit/native_evidence"
RELEASE_SCHEMA = "derived-fruit-report/1"
RELEASE_PATH = f"{REPORT}/manifest.json"
SCIENCE = "docs/science/W4_DERIVED_FRUIT_"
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
    "native_source": ("core/include/cropsim/research/derived_fruit.hpp", "cli/src/cmd_derived_fruit.cpp"),
    "native_numerics": (SCIENCE + "NATIVE_NUMERICAL_REVIEW.md",),
    "native_engineering": (SCIENCE + "NATIVE_ENGINEERING_REVIEW.md",),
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
        verify_group(pins[role], required)
    if set(pins["generator"]["sha256"]) != tracked(pins["generator"]["revision"], REPORT_CODE):
        raise ValueError("Incomplete W4-84 report generator pins")
    return manifest


def load_native(pins, reference):
    manifest = parse_json(read(f"{NATIVE}/manifest.json"))
    if (manifest["schema"], manifest["contract"]) != ("derived-fruit-native-verification/1", CONTRACT):
        raise ValueError("Unsupported W4-83 evidence manifest")
    for group in manifest["input_pins"].values():
        verify_group(group)
    trajectories, verification = load_outputs(NATIVE, manifest)
    expected_cases = set(reference) - {"sealed_oxidation_enlarged_boundary"}
    if not manifest["builds"] or set(manifest["builds"]) != trajectories.keys():
        raise ValueError("W4-83 evidence requires traces for each tested native build")
    for compiler, build in manifest["builds"].items():
        if build["source_revision"] != pins["native_source"]["revision"]:
            raise ValueError(f"W4-83 build revision differs from the accepted source: {compiler}")
        if set(trajectories[compiler]) != expected_cases or set(verification[compiler]["cases"]) != expected_cases:
            raise ValueError(f"W4-83 missing parity coverage: {compiler}")
        for case in expected_cases:
            trace = trajectories[compiler][case]
            verified = verification[compiler]["cases"][case]
            metrics = verified["metrics"]
            if (trace["status"] != reference[case]["status"] or len(trace["rows"]) != verified["rows_checked"] or
                not metrics or any(not 0 <= stat["fraction_of_limit"] <= 1 for stat in metrics.values())):
                raise ValueError(f"W4-83 comparison differs from its accepted parity record: {compiler} / {case}")
    return manifest, trajectories, verification


def load_release():
    manifest = verify_release()
    reference = load_reference()
    return manifest, reference, load_native(manifest["pins"], reference[1])
