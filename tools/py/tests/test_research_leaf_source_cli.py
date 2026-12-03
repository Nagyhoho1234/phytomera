"""Verify native leaf gross source against the independent Decimal controls."""

import json
import math
import os
import subprocess
from pathlib import Path

import pytest

COMMAND = "research-a2-008-leaf-source"
EXPERIMENT = "a2_008_leaf_source_v1"
REFERENCE_PATH = Path(__file__).resolve().parents[3] / "research" / "wave4" / "leaf_source_reference.json"
REFERENCE = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
LEAF_CASES = REFERENCE["leaf_cases"]
RESULT_FIELDS = {
    "potential_umol_co2_m2_s", "adjusted_umol_co2_m2_s", "assimilated_co2_umol",
    "assimilated_co2_mg", "gross_ch2o_mg",
}


def inputs_for(case):
    return {key: float(value) for key, value in case["input"].items()}


@pytest.fixture(scope="module")
def native_executable():
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI under test")
    path = Path(configured).resolve()
    assert path.is_file(), f"native CLI is missing: {path}"
    return path


@pytest.fixture()
def invoke(native_executable, tmp_path):
    def run(*args):
        return subprocess.run(
            [str(native_executable), COMMAND, *map(str, args)], cwd=tmp_path,
            capture_output=True, encoding="utf-8", timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    return run


@pytest.fixture()
def run_input(invoke, tmp_path):
    def run(payload):
        path = tmp_path / "leaf run \u00e1rea.json"
        path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
        return invoke(path)

    return run


@pytest.fixture()
def dark_input():
    return inputs_for(next(case for case in LEAF_CASES if case["id"] == "darkness"))


def read_day(result):
    assert result.returncode == 0, (result.stderr, result.stdout)
    assert result.stderr == ""
    day = json.loads(result.stdout)
    assert day["experiment"] == EXPERIMENT
    assert set(day) == RESULT_FIELDS | {"experiment", "provenance", "limitations"}
    return day


@pytest.mark.parametrize("case", LEAF_CASES, ids=[case["id"] for case in LEAF_CASES])
def test_leaf_source_cli_matches_decimal_case(run_input, case):
    day = read_day(run_input(inputs_for(case)))
    assert set(case["expected"]) == RESULT_FIELDS
    for key, amount in case["expected"].items():
        expected = float(amount)
        actual = day[key]
        if expected == 0:
            assert actual == 0, key
        else:
            assert math.isclose(actual, expected, rel_tol=2e-13, abs_tol=0), key


def test_gross_leaf_cli_retains_provenance_scope_and_replay(run_input):
    inputs = inputs_for(next(case for case in LEAF_CASES if case["id"] == "exact_conversion_control"))
    first = run_input(inputs)
    day = read_day(first)
    assert run_input(inputs).stdout == first.stdout
    provenance = day["provenance"]
    assert provenance["source_doi"] == "10.1093/insilicoplants/diaf024"
    assert provenance["followup_doi"] == "10.1093/insilicoplants/diag030"
    published = provenance["published_model_basis"]
    conventions = provenance["experiment_conventions"]
    assert published and all(item.startswith("[M]") for item in published)
    assert conventions and all(item.startswith("[D]") for item in conventions)
    limits = day["limitations"]
    assert isinstance(limits, list) and limits
    text = " ".join(limits).lower()
    assert "gross" in text
    assert "maintenance" in text
    assert math.isclose(day["gross_ch2o_mg"], day["assimilated_co2_mg"] * 0.682, rel_tol=2e-13)


def fail_with(result, code):
    assert result.returncode == code, (result.stdout, result.stderr)
    assert result.stdout == ""
    assert result.stderr.strip()


@pytest.mark.parametrize("field,value", [
    ("absorbed_par_umol_photons_m2_s", -1),
    ("active_area_m2", -1),
    ("photoperiod_hours", -1), ("photoperiod_hours", 24.01),
    ("remaining_photosynthesis_fraction", -1), ("remaining_photosynthesis_fraction", 1.01),
    ("quantum_efficiency_umol_co2_per_umol_photons", -1), ("quantum_efficiency_umol_co2_per_umol_photons", 1.01),
    ("convexity", -1), ("convexity", 1.01), ("convexity", True), ("convexity", "0.7"),
    ("saturation_umol_co2_m2_s", 0), ("saturation_umol_co2_m2_s", None),
])
def test_leaf_source_cli_validates_before_darkness(run_input, dark_input, field, value):
    fail_with(run_input(dark_input | {field: value}), 2)


@pytest.mark.parametrize("payload", ["{", "[]", "{}", "null", '{"convexity":NaN}', '{"convexity":1e309}'])
def test_leaf_source_cli_rejects_bad_json(run_input, payload):
    fail_with(run_input(payload), 2)


def test_leaf_source_cli_requires_absorbed_light_and_rejects_arithmetic_overflow(run_input, dark_input):
    wrong_light = dark_input.copy()
    wrong_light["incident_par_umol_photons_m2_s"] = wrong_light.pop("absorbed_par_umol_photons_m2_s")
    fail_with(run_input(wrong_light), 2)
    fail_with(run_input(dark_input | {"absorbed_par_umol_photons_m2_s": 200, "active_area_m2": 1e308}), 2)


def test_leaf_source_cli_io_and_usage_errors(invoke, tmp_path):
    missing = tmp_path / "missing.json"
    fail_with(invoke(missing), 3)
    fail_with(invoke(), 1)
    fail_with(invoke(missing, "unexpected"), 1)
