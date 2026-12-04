"""Characterize the unversioned CLI against an untouched pre-contract capture."""

import csv
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "data" / "single_plant" / "baseline"
MAX_SEED = 2**64 - 1
FROZEN_SETS = {"rx958_managed_reference", "bintje", "modern_hybrid"}
NAMED_SETS = [
    ("tomato", "rx958_managed_reference"),
    ("tomato", "counter"),
    ("tomato", "calypso"),
    ("tomato", "merlice"),
    ("tomato", "determinate_reference"),
    ("tomato", "calypso_long_cycle"),
    ("maize", "modern_hybrid"),
    ("potato", "bintje"),
    ("potato", "tps_reference"),
]


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def crop_template(crop):
    return ROOT / "data" / "crops" / crop / f"{crop}.yaml"


@pytest.fixture(scope="module")
def executable():
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI under test")
    path = Path(configured).resolve()
    assert path.is_file(), f"native CLI is missing: {path}"
    return path


@pytest.fixture(scope="module")
def frozen_hashes():
    reference = load_json(FIXTURES / "daily-hashes-msvc.json")
    return {(case["crop"], case["paramset"], case["variant"]): case for case in reference["cases"]}


@pytest.fixture()
def native_process(executable, tmp_path):
    def invoke(*args):
        return subprocess.run(
            [str(executable), *map(str, args)], cwd=tmp_path, capture_output=True,
            encoding="utf-8", timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    return invoke


@pytest.fixture()
def cli(native_process):
    def invoke(*args):
        result = native_process(*args)
        assert result.returncode == 0, f"{args}\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        return result.stdout

    return invoke


@pytest.fixture()
def native_run(cli, tmp_path):
    def run(source, day=None, *, output_name="result.json"):
        if isinstance(source, dict):
            spec = tmp_path / "spec.json"
            spec.write_text(json.dumps(source), encoding="utf-8")
            source = spec
        output = tmp_path / output_name
        args = [] if day is None else ["--days", day]
        cli("run", source, "--out", output, "--hash-every-day", *args)
        return load_json(output)

    return run


def assert_resume_matches(resumed, continuous):
    assert resumed["last_day"] == continuous["last_day"]
    for key in ("frames", "snapshot", "daily_hashes", "continuation"):
        assert resumed[key] == continuous[key], key
    for key in ("template_hash", "used_parameters", "seed", "variants"):
        assert resumed["manifest"][key] == continuous["manifest"][key], key


def weather_source(saved):
    template = crop_template("tomato")
    return saved["run_spec"] | {
        "template_path": str(template),
        "paramset": str(template.parent / "paramsets" / "rx958_managed_reference.yaml"),
        "environment": {"mode": "weather_file", "path": str(FIXTURES / "weather.csv")},
    }


@pytest.mark.parametrize("crop,paramset", NAMED_SETS)
@pytest.mark.parametrize("variant", ["F", "B", "S"])
def test_retained_named_set_and_variant(native_run, frozen_hashes, crop, paramset, variant):
    result = native_run({
        "template": str(crop_template(crop)), "paramset": paramset, "variant": variant, "seed": MAX_SEED,
    })
    assert result["format"] == "cropsim-run-2"
    assert result["run_spec"]["paramset"] == paramset
    assert result["manifest"]["seed"] == MAX_SEED
    assert result["resolved_template"]["crop"]["id"] == crop
    endpoint = result["resolved_template"]["phenology"]["lifecycle"]["management_termination_day"]["v"]
    snapshot = result["snapshot"]
    assert snapshot["day"] == result["last_day"] == endpoint
    assert snapshot["variant"] == variant
    assert set(snapshot["variants"].values()) == {variant}
    assert snapshot["lifecycle"]["stop_reason"] == "management_termination"
    assert snapshot["lifecycle"]["terminal"] is True
    assert snapshot["organs"]

    if paramset in FROZEN_SETS:
        reference = frozen_hashes[crop, paramset, variant]
        assert result["run_spec"]["seed"] == reference["seed"]
        assert len(result["daily_hashes"]) == len(reference["days"]) == endpoint + 1
        for day, (actual, expected) in enumerate(zip(result["daily_hashes"], reference["days"], strict=True)):
            assert bytes(actual).hex() == expected, f"first changed snapshot: day {day}"


def test_legacy_yaml_aliases_wrappers_and_ignored_fields(cli, native_run, tmp_path):
    template = tmp_path / "tomato.yaml"
    shutil.copyfile(crop_template("tomato"), template)
    (tmp_path / "paramsets").mkdir()
    default = "rx958_managed_reference"
    shutil.copyfile(crop_template("tomato").parent / "paramsets" / f"{default}.yaml",
                    tmp_path / "paramsets" / f"{default}.yaml")
    (tmp_path / "environment.yaml").write_text(
        "mode: chamber\ntemperature: {v: 22, conf: D}\nextra_legacy_field: preserved\n", encoding="utf-8",
    )
    legacy = tmp_path / "legacy.yaml"
    legacy.write_text(
        "last_day: 7\nrun_spec:\n"
        f"  template_path: {json.dumps(template.as_posix())}\n"
        "  paramset: ''\n"
        f"  seed: {MAX_SEED}\n"
        "  days: 4\n"
        "  environment: environment.yaml\n"
        "  scenario: {growth_habit: determinate}\n"
        "  overrides:\n"
        "    /phenology/lifecycle/management_termination_day: {v: 15, conf: D, unit: d}\n"
        "  management: {first_harvest_day: 6, extra_legacy_field: preserved}\n",
        encoding="utf-8",
    )
    assert [row["day"] for row in json.loads(cli("metrics", legacy))] == list(range(8))
    result = native_run(legacy)
    canonical = native_run({
        "template": "tomato.yaml", "paramset": default, "seed": MAX_SEED,
        "environment": {"mode": "chamber", "temperature": 22}, "scenario": {"growth_habit": "determinate"},
        "overrides": {"/phenology/lifecycle/management_termination_day": {"v": 15, "conf": "D", "unit": "d"}},
        "management": {"first_harvest_day": 6},
    })
    assert result["run_spec"]["seed"] == MAX_SEED
    assert result["run_spec"]["environment"]["extra_legacy_field"] == "preserved"
    assert result["run_spec"]["management"]["extra_legacy_field"] == "preserved"
    assert result["resolved_template"]["variant"]["growth_habit"]["v"] == "determinate"
    assert result["snapshot"]["lifecycle"]["first_harvest_day"] == 6
    assert result["last_day"] == 15
    assert_resume_matches(result, canonical)


def test_saved_precontract_weather_bundle_replays_offline(cli, native_run, tmp_path):
    archived = tmp_path / "relocated-checkpoint.json"
    shutil.copyfile(FIXTURES / "weather-checkpoint-v2.json", archived)
    saved = load_json(archived)
    assert "run_spec_version" not in saved["run_spec"]
    assert not (tmp_path / "missing-inputs").exists()
    prefix = native_run(archived, day=saved["last_day"])
    assert prefix["frames"] == saved["frames"]
    assert prefix["daily_hashes"] == saved["daily_hashes"]
    rows = json.loads(cli("metrics", archived))
    assert [row["day"] for row in rows] == list(range(saved["last_day"] + 1))

    continuous = native_run(weather_source(saved))
    resumed = native_run(archived)
    with (FIXTURES / "weather.csv").open(encoding="utf-8", newline="") as weather:
        temperatures = [float(row["temperature_degC"]) for row in csv.DictReader(weather)]
    assert [frame["metrics"]["temperature_degC"] for frame in resumed["frames"][1:]] == temperatures
    assert resumed["run_spec"]["environment"]["weather_hash"] == continuous["run_spec"]["environment"]["weather_hash"]
    assert resumed["snapshot"]["variants"] == {
        "shoot": "B", "leaves": "F", "inflorescence": "B", "fruit": "S", "storage": "B", "roots": "B",
    }
    assert_resume_matches(resumed, continuous)


@pytest.mark.parametrize("crop,paramset,variant,event", [
    ("tomato", "rx958_managed_reference", "S", "harvest"),
    ("potato", "bintje", "S", "tuber_initiation"),
    ("maize", "modern_hybrid", "F", "silking_and_kernel_set"),
])
def test_resume_after_crop_specific_event(native_run, tmp_path, crop, paramset, variant, event):
    source = {"template": str(crop_template(crop)), "paramset": paramset, "variant": variant, "seed": MAX_SEED}
    continuous = native_run(source)
    split = next(frame["day"] for frame in continuous["frames"] if any(e["kind"] == event for e in frame["events"]))
    assert 0 < split < continuous["last_day"]
    checkpoint = native_run(source, day=split, output_name="checkpoint.json")
    assert checkpoint["snapshot"]["lifecycle"]["terminal"] is False
    assert checkpoint["frames"] == continuous["frames"][:split + 1]
    resumed = native_run(tmp_path / "checkpoint.json")
    assert_resume_matches(resumed, continuous)


def test_v2_detects_weather_edited_after_checkpoint(native_process, tmp_path):
    bundle = load_json(FIXTURES / "weather-checkpoint-v2.json")
    environment = bundle["run_spec"]["environment"]
    assert environment["weather_hash"]
    day = 15
    assert day > bundle["last_day"]
    row = environment["daily_weather"][day - 1]
    assert row["day"] == day and row["temperature"] != 35
    row["temperature"] = 35
    source = tmp_path / "stale-weather-hash.json"
    source.write_text(json.dumps(bundle), encoding="utf-8")
    output = tmp_path / "resumed.json"
    result = native_process("run", source, "--days", day, "--out", output)
    assert result.returncode != 0, "resumed with changed weather rows and their original hash"
    assert "weather" in result.stderr.lower() and "hash" in result.stderr.lower(), result.stderr


def test_v2_reopens_checkpoint_saved_at_exact_memory_budget(native_run, native_process, tmp_path):
    saved = load_json(FIXTURES / "weather-checkpoint-v2.json")
    source = weather_source(saved)
    day = saved["last_day"]
    reference = native_run(source, day=day)
    source["memory_budget_bytes"] = reference["manifest"]["state_bytes"]
    checkpoint = native_run(source, day=day, output_name="exact-budget.json")
    assert checkpoint["last_day"] == day
    assert checkpoint["manifest"]["state_bytes"] == source["memory_budget_bytes"]
    output = tmp_path / "reopened.json"
    result = native_process("run", tmp_path / "exact-budget.json", "--days", day, "--out", output,
                            "--hash-every-day")
    assert result.returncode == 0, result.stderr
    assert_resume_matches(load_json(output), checkpoint)


@pytest.mark.parametrize("crop,paramset", [pair for pair in NAMED_SETS if pair[1] in FROZEN_SETS])
@pytest.mark.parametrize("variant", ["F", "B", "S"])
def test_model_version_2_golden_hashes(native_run, crop, paramset, variant):
    """Approved model-version-2 goldens (track E4, 2026-12-04). Version 1 goldens above stay frozen."""
    golden = load_json(FIXTURES / "daily-hashes-msvc-v2.json")
    assert golden["status"].startswith("approved")
    reference = next(case for case in golden["cases"] if (case["crop"], case["paramset"], case["variant"]) == (crop, paramset, variant))
    profile = {"F": "fractal-anchored", "B": "botanical", "S": "reduced-dm"}[variant]
    result = native_run({
        "run_spec_version": 2, "template": str(crop_template(crop)), "paramset": paramset, "variant": variant,
        "seed": MAX_SEED, "model_profile": {"id": profile, "version": 2},
    })
    assert reference["model_version"] == 2 and result["run_spec"]["seed"] == reference["seed"]
    assert len(result["daily_hashes"]) == len(reference["days"])
    for day, (actual, expected) in enumerate(zip(result["daily_hashes"], reference["days"], strict=True)):
        assert bytes(actual).hex() == expected, f"first changed snapshot: day {day}"
