"""Reproduce the published RX958 scenario pack with the native executable."""

import json
import math
import os
import subprocess
from pathlib import Path

import pytest

from cropsim_tools.run_spec import validate_run_spec

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "examples" / "single-plant"
PAIRED_SEED = 2**64 - 1
# Temperature °C, PAR MJ m^-2 d^-1, water multiplier, nitrogen multiplier.
DESIGNS = {
    "baseline": (20, 6, 1, 1),
    "cooler": (16, 6, 1, 1),
    "warmer": (24, 6, 1, 1),
    "lower-par": (20, 3, 1, 1),
    "resource-limits": (20, 6, 0.6, 0.8),
    "topped": (20, 6, 1, 1),
}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def native_run(tmp_path_factory):
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI for the workflow gate")
    executable = Path(configured).resolve()
    assert executable.is_file(), executable

    def run(input_path, day=None):
        directory = tmp_path_factory.mktemp("single-plant-cli")
        output = directory / "result.csim.json"
        command = [str(executable), "run", str(input_path), "--out", str(output), "--hash-every-day"]
        if day is not None:
            command.extend(("--days", str(day)))
        # Exercises path resolution from the spec's own directory.
        completed = subprocess.run(
            command, cwd=directory, capture_output=True, encoding="utf-8", timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
        )
        assert completed.returncode == 0, (command, completed.stderr, completed.stdout[-2000:])
        return output

    return run


@pytest.fixture(scope="module")
def continuous_runs(native_run):
    return {case: native_run(EXAMPLES / f"{case}.json") for case in DESIGNS}


def check_daily_graph_and_dry_matter(frames):
    identities = {}
    exported = {}
    previous_stock = 0.0
    previous_fluxes = (0.0,) * 5
    for day, frame in enumerate(frames):
        assert frame["day"] == day
        assert frame["lifecycle"]["terminal"] is (day == len(frames) - 1)
        metrics = frame["metrics"]
        organs = {organ["id"]: organ for organ in frame["organs"]}
        assert len(organs) == len(frame["organs"]) == metrics["organ_count"]
        assert identities.keys() <= organs.keys()
        standing_wet, standing_dry, picked_wet, picked_dry, removed_dry, areas = ([] for _ in range(6))
        for id_, organ in organs.items():
            parent, kind, birth = (organ[field] for field in ("parent", "type", "birth_day"))
            assert id_ > 0 and 0 <= parent < id_
            if parent:
                assert parent in organs and organs[parent]["birth_day"] <= birth
            if kind == "fruit":
                assert parent and organs[parent]["type"] == "inflorescence"
            if id_ not in identities:
                assert birth == day
                identities[id_] = (parent, kind, birth)
            assert (parent, kind, birth) == identities[id_]
            assert all(math.isfinite(coord) for coord in (*organ["start"], *organ["end"]))
            assert 0 <= organ["maturity"] <= 1
            for key in ("radius_m", "width_m", "mass_g", "dry_mass_g", "leaf_area_m2", "development_age"):
                assert math.isfinite(organ[key]) and organ[key] >= 0, (day, id_, key)
            wet, dry = organ["mass_g"], organ["dry_mass_g"]
            status = (organ["harvested"], organ["removed"])
            assert status != (True, True)
            if id_ in exported:
                assert (wet, dry, status) == exported[id_]
            if any(status):
                exported[id_] = (wet, dry, status)
            if organ["harvested"]:
                picked_wet.append(wet)
                picked_dry.append(dry)
            elif organ["removed"]:
                removed_dry.append(dry)
            else:
                standing_wet.append(wet)
                standing_dry.append(dry)
                if kind in ("leaf", "cotyledon"):  # model version 2 counts the cotyledons in leaf_area_m2
                    areas.append(organ["leaf_area_m2"])
        totals = dict(zip(("biomass_g", "dry_biomass_g", "harvest_g", "harvest_dry_g", "removed_dry_g", "leaf_area_m2"),
                          map(math.fsum, (standing_wet, standing_dry, picked_wet, picked_dry, removed_dry, areas)), strict=True))
        for key, value in totals.items():
            assert metrics[key] == pytest.approx(value, rel=1e-10, abs=1e-9), (day, key)
        assert metrics["fresh_biomass_g"] == metrics["biomass_g"]
        assert all(math.isfinite(metrics[key]) and metrics[key] >= 0
                   for key in ("height_m", "leaf_count", "thermal_time_degC_day"))
        seed, assimilated, respired, reserve = (
            metrics[key] for key in ("seed_source_dry_g", "assimilated_dry_g", "respired_dry_g", "reserve_dry_g")
        )
        assert all(math.isfinite(value) and value >= -1e-9 for value in (seed, assimilated, respired, reserve))
        stock = math.fsum((totals["dry_biomass_g"], reserve))
        picked, removed = totals["harvest_dry_g"], totals["removed_dry_g"]
        assert math.fsum((seed, assimilated)) == pytest.approx(
            math.fsum((stock, picked, removed, respired)), rel=1e-10, abs=1e-9,
        ), day
        fluxes = (seed, assimilated, respired, picked, removed)
        seed_in, source_in, maintenance, picked_out, removed_out = (
            after - before for after, before in zip(fluxes, previous_fluxes, strict=True)
        )
        assert min(seed_in, source_in, maintenance, picked_out, removed_out) >= -1e-9, day
        assert stock - previous_stock == pytest.approx(
            math.fsum((seed_in, source_in, -maintenance, -picked_out, -removed_out)), rel=1e-10, abs=1e-9,
        ), day
        previous_stock, previous_fluxes = stock, fluxes


@pytest.mark.parametrize("case", DESIGNS)
def test_scenario_pack_resolves_evidence_and_closes_every_day(case, continuous_runs):
    source_path = EXAMPLES / f"{case}.json"
    source = load_json(source_path)
    temperature, par, water, nitrogen = DESIGNS[case]
    wanted_environment = {
        "mode": "chamber", "temperature": temperature, "par_mj_m2_day": par, "water_stress": water,
        "nitrogen_stress": nitrogen,
    }
    assert validate_run_spec(source) == []
    assert source["environment"] == wanted_environment
    assert source["seed"] == PAIRED_SEED and type(source["seed"]) is int
    assert source["run_spec_version"] == 2
    assert source["paramset"] == "rx958_managed_reference"
    assert source["model_profile"] == {"id": "reduced-dm", "version": 2}  # E4 re-baseline (2026-12-04): scenario pack runs model version 2
    assert "max_days" not in source and "termination_day" not in source.get("management", {})
    required_evidence = {
        "/environment/temperature", "/environment/par_mj_m2_day", "/environment/water_stress",
        "/environment/nitrogen_stress", "/seed",
    }
    if case == "topped":
        required_evidence.add("/management/events/0")
    evidence = source["scenario_info"]["evidence"]
    assert {item["path"] for item in evidence} == required_evidence
    assert all(item["conf"] == "D" and item["note"] for item in evidence)

    bundle = load_json(continuous_runs[case])
    assert bundle["format"] == "cropsim-run-3"
    native_input = bundle["run_spec"]
    assert Path(native_input["template"]).samefile(source_path.parent / source["template"])
    for key in source.keys() - {"template"}:
        assert native_input[key] == source[key], key
    resolved = bundle["manifest"]["resolved_inputs"]
    assert resolved["crop"] == "tomato"
    assert resolved["paramset"] == source["paramset"]
    assert resolved["model_profile"] == source["model_profile"]
    assert resolved["biological_seed"] == PAIRED_SEED and type(resolved["biological_seed"]) is int
    assert set(resolved["organ_variants"].values()) == {"S"}
    assert resolved["scenario_info"] == source["scenario_info"]
    assert resolved["management_events"] == source.get("management", {}).get("events", [])
    forcing = resolved["forcing"]
    assert (forcing["mode"], forcing["temperature_basis"], forcing["temperature_source"]) == (
        "chamber", "daily_mean_degC", "temperature",
    )
    assert forcing["initial_temperature_degC"] == temperature
    assert forcing["radiation"]["active"] and forcing["radiation"]["fallback_basis"] == "par_mj_m2_day"
    assert forcing["stress"] == {"combination": "minimum", "water_fallback": water, "nitrogen_fallback": nitrogen}
    origin, endpoint = resolved["initial_state"], resolved["lifecycle"]
    life = bundle["resolved_template"]["phenology"]["lifecycle"]
    assert origin["day"] == 0 and origin["calendar_origin"] == life["origin"]
    assert origin["calendar_origin"]["v"] == "sowing" and origin["propagule"]["v"] == "true_seed"
    assert endpoint["endpoint_kind"] == "management"
    assert endpoint["hard_horizon_day"] == endpoint["management_termination_day"] == life["management_termination_day"]["v"]
    assert endpoint["safety_max_days"] == life["safety_max_days"]["v"] > bundle["last_day"]
    assert bundle["last_day"] == endpoint["hard_horizon_day"]
    assert bundle["snapshot"]["lifecycle"]["stop_reason"] == "management_termination"
    assert not bundle["snapshot"]["model"]["validated_yield_forecast"]
    assert bundle["snapshot"]["metrics"]["assimilated_dry_g"] > 0
    assert all(frame["metrics"]["temperature_degC"] == temperature for frame in bundle["frames"])
    check_daily_graph_and_dry_matter(bundle["frames"])


@pytest.mark.parametrize("case", DESIGNS)
def test_day_42_checkpoint_remains_partial_and_resumes_after_relocation(case, continuous_runs, native_run, tmp_path):
    continuous = load_json(continuous_runs[case])
    prefix = load_json(native_run(EXAMPLES / f"{case}.json", 42))
    assert len(prefix["frames"]) == 43 and prefix["last_day"] == 42
    lifecycle = prefix["snapshot"]["lifecycle"]
    assert not lifecycle["terminal"] and lifecycle["stop_reason"] == ""
    assert lifecycle["planned_terminal_day"] == continuous["last_day"] > 42
    assert prefix["daily_hashes"] == continuous["daily_hashes"][:43]
    assert prefix["manifest"]["resolved_inputs"]["lifecycle"] == continuous["manifest"]["resolved_inputs"]["lifecycle"]
    if case == "topped":
        assert prefix["continuation"]["management"]["next_event"] == 0
    prefix["run_spec"]["template"] = "missing-inputs/missing-template.yaml"
    prefix["run_spec"]["paramset"] = "missing-inputs/missing-paramset.yaml"
    moved = tmp_path / "moved-checkpoint.csim.json"
    moved.write_text(json.dumps(prefix), encoding="utf-8")
    resumed = load_json(native_run(moved))
    for key in ("daily_hashes", "frames", "snapshot", "continuation", "last_day"):
        assert resumed[key] == continuous[key], key
    assert resumed["manifest"]["used_parameters"] == continuous["manifest"]["used_parameters"]


def test_chamber_forcing_and_light_produce_independent_model_responses(continuous_runs):
    runs = {case: load_json(continuous_runs[case]) for case in ("baseline", "cooler", "warmer", "lower-par")}
    warm, base, cool = (runs[key]["snapshot"]["lifecycle"]["actual_emergence_day"] for key in ("warmer", "baseline", "cooler"))
    assert 0 < warm < base < cool
    controls, shaded = (runs[key]["frames"] for key in ("baseline", "lower-par"))
    first_source = next(frame["day"] for frame in controls if frame["metrics"]["assimilated_dry_g"] > 0)
    # Model version 2: the seed-supplied cotyledons already use the light-dependent SLA on the emergence day, so the two
    # light levels are identical only before emergence (version 1: before the first assimilation).
    assert controls[:base] == shaded[:base]
    # Half the light halves the assimilation per intercepted area. The shaded cotyledons are larger (low-light SLA), and at
    # the tiny first-day canopy the interception is proportional to the area (model version 2).
    area_ratio = shaded[first_source - 1]["metrics"]["leaf_area_m2"] / controls[first_source - 1]["metrics"]["leaf_area_m2"]
    assert area_ratio > 1
    assert shaded[first_source]["metrics"]["assimilated_dry_g"] == pytest.approx(
        controls[first_source]["metrics"]["assimilated_dry_g"] * 0.5 * area_ratio, rel=2e-3,
    )


def test_topping_arrests_nodes_and_preserves_opening_truss_cohorts(continuous_runs):
    baseline = load_json(continuous_runs["baseline"])
    topped = load_json(continuous_runs["topped"])
    schedule, = topped["run_spec"]["management"]["events"]
    day = schedule["day"]
    assert day == 70 and schedule["target"] == {"kind": "primary_shoot"}  # version 2: first truss on day 45, fourth on day 67
    assert topped["daily_hashes"][:day] == baseline["daily_hashes"][:day]
    opening = baseline["frames"][day - 1]
    assert 0 < opening["lifecycle"]["actual_emergence_day"] < day
    stems = {organ["id"] for organ in opening["organs"] if organ["type"] == "stem" and organ["parent"] == 0}
    trusses = {organ["id"] for organ in opening["organs"] if organ["type"] == "inflorescence"}
    assert stems and len(trusses) > 1
    records = [event for frame in topped["frames"] for event in frame["events"] if event["kind"] == "management"]
    assert records == [schedule | {"kind": "management", "fresh_mass_g": 0, "dry_mass_g": 0, "affected_organ_ids": []}]
    for frame in topped["frames"][day:]:
        assert frame["metrics"]["leaf_count"] == opening["metrics"]["leaf_count"]
        assert {organ["id"] for organ in frame["organs"] if organ["type"] == "stem" and organ["parent"] == 0} == stems
    final = topped["snapshot"]
    ripe_parents = {
        organ["parent"] for organ in final["organs"]
        if organ["type"] == "fruit" and organ["maturity"] >= 1 - 1e-9 and organ["harvested"]
    }
    assert ripe_parents == trusses
    assert final["metrics"]["harvest_dry_g"] > 0
    assert baseline["snapshot"]["metrics"]["leaf_count"] > final["metrics"]["leaf_count"]
