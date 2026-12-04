import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from cropsim_tools.common import data_dir
from cropsim_tools.run_spec import main, validate_run_spec

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "data" / "single_plant" / "contracts"
MAX_SEED = 2**64 - 1


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def test_schemas_are_valid_draft_7_and_catalog_matches_profile_ids():
    for name in ("run_spec", "model_profile"):
        schema = json.loads((data_dir() / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))
        Draft7Validator.check_schema(schema)
    assert set(schema["properties"]["id"]["enum"]) == set(schema["x-cropsim-profiles"])
    # Y = standalone yield stand model (C2); the two coupled yield profiles ride on B and F (C3, docs/YIELD_COUPLING.md).
    assert {pid: profile["variant"] for pid, profile in schema["x-cropsim-profiles"].items()} == {
        "fractal-anchored": "F", "botanical": "B", "reduced-dm": "S",
        "yield-vanthoor": "Y", "yield-vanthoor-botanical": "B", "yield-vanthoor-fractal": "F",
        "yield-wofost-potato": "Y", "yield-wofost-maize": "Y",  # C6a: WOFOST 7.2 standalone
        "yield-wofost-potato-architecture": "B", "yield-wofost-maize-architecture": "B",  # C6b: WOFOST on the v2 B architecture
    }


@pytest.mark.parametrize("name", ["rx958-reduced-weather", "potato-botanical-temperature", "tomato-fractal-mixed"])
def test_candidate_fixtures_validate(name):
    assert validate_run_spec(load(name)) == []


@pytest.mark.parametrize("seed", [0, 42, 2**63, MAX_SEED])
def test_unsigned_fields_preserve_boundary_values(seed):
    spec = load("tomato-fractal-mixed")
    spec.update(seed=seed, memory_budget_bytes=max(1024, seed))
    assert validate_run_spec(spec) == []


@pytest.mark.parametrize("value", [-1, 42.0, 2000000.5, True, MAX_SEED + 1])
@pytest.mark.parametrize("field", ["seed", "memory_budget_bytes"])
def test_unsigned_fields_reject_invalid_lexical_types_and_boundaries(field, value):
    spec = load("tomato-fractal-mixed")
    spec[field] = value
    assert any(issue["path"] == f"/{field}" for issue in validate_run_spec(spec))


def test_shape_rejects_reserved_controls_and_fractional_temporal_coordinates():
    [issue] = validate_run_spec(load("future-events-rejected"))
    assert issue["path"] == "/management" and "events" in issue["message"]
    spec = load("rx958-reduced-weather")
    spec["run_spec_version"] = 1.0
    spec["model_profile"]["version"] = 1.0
    spec["max_days"] = 18.0
    spec["management"]["termination_day"] = 3.5
    spec["environment"]["daily_weather"][1]["day"] = 2.0
    spec["environment"]["co2_ppm"] = 900
    assert {issue["path"] for issue in validate_run_spec(spec)} == {
        "/run_spec_version", "/model_profile/version", "/max_days", "/management/termination_day",
        "/environment/daily_weather/1/day", "/environment",
    }


def test_document_semantics_report_profile_conflict_weather_gap_and_evidence_pointer():
    spec = load("rx958-reduced-weather")
    spec["variant"] = "B"
    spec["environment"]["daily_weather"][1]["day"] = 3
    spec["scenario_info"]["evidence"][0]["path"] = "/missing"
    assert {issue["path"] for issue in validate_run_spec(spec)} == {
        "/variant", "/environment/daily_weather/1/day", "/scenario_info/evidence/0/path",
    }


def test_mapped_override_requires_provenance_fields_and_matching_source_identifier():
    spec = load("rx958-reduced-weather")
    spec["overrides"] = {"/phenology/lifecycle/first_harvest_day": {"v": 2, "conf": "M", "src": ["example"]}}
    assert validate_run_spec(spec)
    [record] = spec["overrides"].values()
    record.update(rows=["different:p2"], unit="d", scope={"v": "Example syntax fixture"})
    assert validate_run_spec(spec)[0]["path"].endswith("/rows")
    record["rows"] = ["example:p2"]
    assert validate_run_spec(spec) == []


def test_nonfinite_numbers_are_rejected_with_their_path():
    spec = load("rx958-reduced-weather")
    spec["environment"]["daily_weather"][0]["temperature"] = float("nan")
    assert validate_run_spec(spec) == [
        {"path": "/environment/daily_weather/0/temperature", "message": "value must be finite"}
    ]


def test_cli_validates_canonical_json_and_does_not_preview_ambiguous_yaml(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(sys, "argv", ["run_spec", str(FIXTURES / "rx958-reduced-weather.json")])
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == {"valid": True, "errors": []}
    path = tmp_path / "ambiguous.yaml"
    path.write_text("run_spec_version: 1\ntemplate: crop.yaml\nseed: 010\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["run_spec", str(path)])
    assert main() == 2
    assert not json.loads(capsys.readouterr().out)["valid"]


def test_native_cli_reports_template_type_before_path_rebasing(tmp_path):
    exe = os.environ.get("CROPSIM_NATIVE_EXE")
    if not exe:
        pytest.skip("set CROPSIM_NATIVE_EXE to audit a specific native build")
    path = tmp_path / "invalid-template.json"
    path.write_text('{"run_spec_version":1,"template":false}', encoding="utf-8")
    result = subprocess.run([exe, "run", str(path)], capture_output=True, text=True, timeout=30, check=False)
    assert result.returncode
    assert "/template" in result.stderr
