import ctypes
import json
import os
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from cropsim_tools import native_abi as abi
from cropsim_tools.common import data_dir
from cropsim_tools.run_spec import validate_run_spec

FIXTURE = Path(__file__).resolve().parents[3] / "tests/data/single_plant/events/rx958-top-and-prune.json"
EXPECTED_ORDER = ["stop-primary", "prune-leaf-5", "prune-leaf-7", "prune-after-growth"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_v2_schema_accepts_event_fixture_and_optional_empty_schedule():
    Draft7Validator.check_schema(load(data_dir() / "schema/run_spec_v2.schema.json"))
    spec = load(FIXTURE)
    assert validate_run_spec(spec) == []
    spec["management"]["events"] = []
    spec.pop("scenario_info")
    assert validate_run_spec(spec) == []
    spec.pop("management")
    assert validate_run_spec(spec) == []


@pytest.mark.parametrize(
    ("field", "value", "path_suffix"),
    [
        ("day", 0, "/day"),
        ("day", 43.0, "/day"),
        ("id", "invalid id", "/id"),
        ("action", "graft", "/action"),
        ("target", {"kind": "axis", "id": 1}, "/target/kind"),
        ("target", {"kind": "organ", "id": 2**32}, "/target/id"),
    ],
)
def test_v2_rejects_malformed_event_fields(field, value, path_suffix):
    spec = load(FIXTURE)
    spec["management"]["events"][0][field] = value
    assert any(issue["path"].endswith(path_suffix) for issue in validate_run_spec(spec))


def test_v2_rejects_top_end_phase_and_harvest_start_phase():
    spec = load(FIXTURE)
    events = spec["management"]["events"]
    events[2]["phase"] = "end_of_day"
    events[1]["action"] = "harvest"
    assert {issue["path"] for issue in validate_run_spec(spec)} == {
        "/management/events/1/phase", "/management/events/2/phase",
    }


def test_v2_static_conflicts_and_horizon_report_original_declaration_paths():
    spec = load(FIXTURE)
    events = spec["management"]["events"]
    events.append(events[2] | {"day": 44})
    events.append(events[0] | {"id": "duplicate-target"})
    spec["management"]["termination_day"] = 43
    paths = {issue["path"] for issue in validate_run_spec(spec)}
    assert paths == {
        "/management/events/4/id", "/management/events/4/day",
        "/management/events/4/target", "/management/events/5/target",
    }


def test_v1_continues_to_reject_scheduled_actions():
    spec = load(FIXTURE)
    spec["run_spec_version"] = 1
    assert any(issue["path"] == "/management" for issue in validate_run_spec(spec))


@pytest.fixture
def executable():
    exe = os.environ.get("CROPSIM_NATIVE_EXE")
    if not exe:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native build under test")
    return Path(exe).resolve()


def test_cli_replays_v3_after_topping_and_pruning(executable, tmp_path):
    def run(source, day, name):
        destination = tmp_path / name
        result = subprocess.run(
            [str(executable), "run", str(source), "--days", str(day), "--hash-every-day", "--out", str(destination)],
            capture_output=True, encoding="utf-8", timeout=60, check=False,
        )
        assert result.returncode == 0, result.stderr
        return destination, load(destination)

    _, continuous = run(FIXTURE, 150, "continuous.json")
    checkpoint_path, checkpoint = run(FIXTURE, 43, "before-resume.json")
    _, resumed = run(checkpoint_path, 150, "resumed.json")
    assert checkpoint["format"] == "cropsim-run-3"
    assert checkpoint["manifest"]["resolved_inputs"]["run_spec_version"] == 2
    assert checkpoint["continuation"]["management"]["next_event"] == 4
    assert [item["id"] for item in checkpoint["manifest"]["resolved_inputs"]["management_events"]] == EXPECTED_ORDER
    records = [event for event in checkpoint["frames"][43]["events"] if event["kind"] == "management"]
    assert [item["id"] for item in records] == EXPECTED_ORDER
    assert resumed == continuous


def test_c_abi_loads_and_continues_v3_checkpoint(executable, tmp_path):
    dll = executable.with_name("cropsim_native.dll")
    assert dll.is_file()
    lib = abi.bind(ctypes.CDLL(str(dll)))
    context, source, resumed = (ctypes.c_void_p() for _ in range(3))
    spec = load(FIXTURE)
    spec["template"] = str((FIXTURE.parent / spec["template"]).resolve())
    assert lib.cs_context_create(None, ctypes.byref(context)) == 0
    try:
        assert lib.cs_sim_create(context, json.dumps(spec).encode(), ctypes.byref(source)) == 0
        assert lib.cs_sim_run_to(source, 42) == 0
        checkpoint = tmp_path / "abi-v3-checkpoint.json"
        assert lib.cs_bundle_save(source, str(checkpoint).encode(), None) == 0
        assert load(checkpoint)["format"] == "cropsim-run-3"
        assert lib.cs_bundle_load(context, str(checkpoint).encode(), ctypes.byref(resumed)) == 0
        assert lib.cs_sim_run_to(source, 60) == 0
        assert lib.cs_sim_run_to(resumed, 60) == 0
        digest_type = ctypes.c_uint8 * 16
        original_digest, resumed_digest = digest_type(), digest_type()
        for day in (42, 43, 60):
            assert lib.cs_sim_state_hash(source, day, original_digest) == 0
            assert lib.cs_sim_state_hash(resumed, day, resumed_digest) == 0
            assert bytes(original_digest) == bytes(resumed_digest)
    finally:
        if resumed.value:
            lib.cs_sim_destroy(resumed)
        if source.value:
            lib.cs_sim_destroy(source)
        lib.cs_context_destroy(context)
