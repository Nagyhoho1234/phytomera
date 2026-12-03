"""Exercise the opt-in A2-008 command as a caller composing daily inputs."""

import copy
import json
import os
import subprocess
from pathlib import Path

import pytest

COMMAND = "research-a2-008-internode"
EXPERIMENT = "a2_008_internode_experiment_v1"
MAX_ID = 2**32 - 1
TOLERANCE = {"rel": 1e-10, "abs": 1e-10}
DAY_FIELDS = {
    "organs", "total_demand_ch2o_mg", "total_allocation_ch2o_mg", "closing_reserve_ch2o_mg",
}
ORGAN_RESULT_FIELDS = {
    "id", "rank", "age_degree_days", "opening_potential_dm_mg", "closing_potential_dm_mg",
    "potential_increment_dm_mg", "eligible_growth_dm_mg", "demand_ch2o_mg", "allocation_ch2o_mg",
    "structural_gain_dm_mg", "structural_dm_mg", "length_m", "diameter_m",
}


def qorgan(organ_id, maximum, cost):
    return {
        "id": organ_id, "rank": 5, "age_degree_days": 0, "structural_dm_mg": 0,
        "maximum_structural_dm_mg": maximum, "peak_age_degree_days": 0,
        "end_age_degree_days": 2, "cost_mg_ch2o_per_mg_structural_dm": cost,
    }


@pytest.fixture()
def opening():
    return {
        "mean_temperature_c": 6.7, "opening_reserve_ch2o_mg": 3, "net_input_ch2o_mg": 3,
        "organs": [qorgan(MAX_ID, 8, 1), qorgan(0, 4, 2)],
    }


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
        path = tmp_path / "day input.json"
        path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
        return invoke(path)

    return run


def read_day(result):
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    day = json.loads(result.stdout)
    assert day["experiment"] == EXPERIMENT
    assert set(day) == DAY_FIELDS | {"experiment", "provenance", "limitations", "next_step"}
    assert all(set(organ) == ORGAN_RESULT_FIELDS for organ in day["organs"])
    return day


def check_balances(opening, day):
    available = opening["opening_reserve_ch2o_mg"] + opening["net_input_ch2o_mg"]
    withdrawals = sum(o["allocation_ch2o_mg"] for o in day["organs"])
    assert withdrawals == pytest.approx(day["total_allocation_ch2o_mg"], **TOLERANCE)
    assert available == pytest.approx(day["closing_reserve_ch2o_mg"] + withdrawals, **TOLERANCE)
    for options, internode in zip(opening["organs"], day["organs"], strict=True):
        gain = internode["structural_dm_mg"] - options["structural_dm_mg"]
        assert gain >= 0
        assert gain == pytest.approx(internode["structural_gain_dm_mg"], **TOLERANCE)
        assert internode["allocation_ch2o_mg"] == pytest.approx(
            options["cost_mg_ch2o_per_mg_structural_dm"] * gain, **TOLERANCE,
        )


def check_continuation(opening, day):
    continuation = day["next_step"]
    assert set(continuation) == {"organs", "opening_reserve_ch2o_mg"}
    assert continuation["opening_reserve_ch2o_mg"] == day["closing_reserve_ch2o_mg"]
    for options, result, later in zip(opening["organs"], day["organs"], continuation["organs"], strict=True):
        assert later == options | {
            "age_degree_days": result["age_degree_days"], "structural_dm_mg": result["structural_dm_mg"],
        }


def test_quadratic_two_day_cli_chain(opening, run_input):
    first = run_input(opening)
    day1 = read_day(first)
    assert run_input(opening).stdout == first.stdout
    assert [o["id"] for o in day1["organs"]] == [MAX_ID, 0]
    assert [o["rank"] for o in day1["organs"]] == [5, 5]
    assert day1["total_demand_ch2o_mg"] == pytest.approx(12, **TOLERANCE)
    assert day1["total_allocation_ch2o_mg"] == pytest.approx(6, **TOLERANCE)
    assert day1["closing_reserve_ch2o_mg"] == pytest.approx(0, **TOLERANCE)
    assert [o["structural_dm_mg"] for o in day1["organs"]] == pytest.approx([3, 1.5], **TOLERANCE)
    check_balances(opening, day1)
    check_continuation(opening, day1)

    opening2 = day1["next_step"] | {"mean_temperature_c": 8.7, "net_input_ch2o_mg": 9}
    day2 = read_day(run_input(opening2))
    assert [o["id"] for o in day2["organs"]] == [MAX_ID, 0]
    assert [o["age_degree_days"] for o in day2["organs"]] == pytest.approx([4, 4], **TOLERANCE)
    assert [o["potential_increment_dm_mg"] for o in day2["organs"]] == pytest.approx([2, 1], **TOLERANCE)
    assert day2["total_allocation_ch2o_mg"] == pytest.approx(4, **TOLERANCE)
    assert day2["closing_reserve_ch2o_mg"] == pytest.approx(5, **TOLERANCE)
    assert [o["structural_dm_mg"] for o in day2["organs"]] == pytest.approx([5, 2.5], **TOLERANCE)
    check_balances(opening2, day2)
    check_continuation(opening2, day2)


def test_reference_cli_reports_supplied_parameters_and_scientific_boundary(run_input):
    source_organ = qorgan(17, 203, 1.45) | {
        "rank": 6, "age_degree_days": 228, "structural_dm_mg": 60,
        "peak_age_degree_days": 228, "end_age_degree_days": 513,
    }
    opening = {
        "mean_temperature_c": 17.7, "opening_reserve_ch2o_mg": 0, "net_input_ch2o_mg": 20,
        "organs": [source_organ],
    }
    day = read_day(run_input(opening))
    provenance = day["provenance"]
    assert provenance["source_doi"] == "10.1093/insilicoplants/diaf024"
    assert provenance["source_id"] == "A2-008"
    assert provenance["published_model_basis"]
    assert all(entry.startswith("[M]") for entry in provenance["published_model_basis"])
    assert provenance["experiment_conventions"]
    assert all(entry.startswith("[D]") for entry in provenance["experiment_conventions"])
    assert "caller" in json.dumps(provenance["curve_and_cost_parameters"]).lower()
    assert isinstance(day["limitations"], list)
    assert day["limitations"]
    limits = " ".join(day["limitations"]).lower()
    assert "empirical" in limits
    assert "equivalence" in limits or "reproduction" in limits
    organ = day["organs"][0]
    assert organ["potential_increment_dm_mg"] == pytest.approx(6.945197569413265, **TOLERANCE)
    assert organ["structural_dm_mg"] == pytest.approx(66.945197569413265, **TOLERANCE)
    check_balances(opening, day)
    check_continuation(opening, day)


def test_empty_cli_step_carries_all_substrate(opening, run_input):
    empty = opening | {"organs": []}
    day = read_day(run_input(empty))
    assert day["organs"] == []
    assert day["total_demand_ch2o_mg"] == 0
    assert day["total_allocation_ch2o_mg"] == 0
    assert day["closing_reserve_ch2o_mg"] == 6
    check_balances(empty, day)
    check_continuation(empty, day)


def check_failure(result, code):
    assert result.returncode == code, (result.stdout, result.stderr)
    assert result.stdout == ""
    assert result.stderr.strip()


@pytest.mark.parametrize("field,value", [
    ("id", -1), ("id", 2**32), ("id", 2**64), ("id", 7.25), ("id", True), ("id", "7"),
    ("rank", 0), ("rank", -1), ("rank", 2**32), ("rank", 5.5), ("rank", True),
    ("age_degree_days", -1), ("structural_dm_mg", 9), ("maximum_structural_dm_mg", 0),
    ("peak_age_degree_days", 2), ("cost_mg_ch2o_per_mg_structural_dm", 0),
])
def test_invalid_organ_values_fail_as_input_errors(opening, run_input, field, value):
    # Use the last organ so a streaming implementation could already have emitted a partial first result.
    opening["organs"][1][field] = value
    check_failure(run_input(opening), 2)


def test_duplicate_ids_fail_without_partial_json(opening, run_input):
    opening["organs"][1]["id"] = opening["organs"][0]["id"]
    check_failure(run_input(opening), 2)


@pytest.mark.parametrize("payload", ["{", "[]", "{}", "null", '{"mean_temperature_c":1e309}',
                                    '{"mean_temperature_c":NaN}'])
def test_invalid_json_and_wrong_root_fail_without_stdout(run_input, payload):
    check_failure(run_input(payload), 2)


def test_missing_organ_field_wrong_array_type_and_overflow(opening, run_input):
    missing = copy.deepcopy(opening)
    del missing["organs"][1]["end_age_degree_days"]
    check_failure(run_input(missing), 2)
    check_failure(run_input(opening | {"organs": {}}), 2)
    check_failure(run_input(opening | {"opening_reserve_ch2o_mg": 1e308, "net_input_ch2o_mg": 1e308}), 2)


def test_cli_io_and_usage_errors(invoke, tmp_path):
    missing = tmp_path / "missing.json"
    check_failure(invoke(missing), 3)
    check_failure(invoke(), 1)
    check_failure(invoke(missing, "unexpected"), 1)
