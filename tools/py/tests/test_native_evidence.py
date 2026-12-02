"""Independent evidence checks against an explicitly selected native build.

Run with CROPSIM_NATIVE_EXE pointing at the built CLI. The regular Python-only
suite skips these checks; no installed binary or other worktree is chosen silently.
"""

import json
import math
import os
import subprocess
from pathlib import Path

import pytest

from cropsim_tools.common import data_dir, load_yaml
from cropsim_tools.template.check import effective_overrides


@pytest.fixture(scope="module")
def native_exe():
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to audit a specific native build")
    executable = Path(configured)
    assert executable.is_file(), f"explicit native executable missing: {executable}"
    return executable


@pytest.fixture()
def native_run(native_exe, tmp_path):
    def run(crop, *, paramset=None, variant="B", day=None, **options):
        spec = {"template": str(data_dir() / "crops" / crop / f"{crop}.yaml"),
                "variant": variant, "seed": 42}
        if paramset:
            spec["paramset"] = paramset
        spec.update(options)
        input_path = tmp_path / "spec.json"
        output_path = tmp_path / "run.json"
        input_path.write_text(json.dumps(spec), encoding="utf-8")
        command = [str(native_exe), "run", str(input_path), "--out", str(output_path)]
        if day is not None:
            command += ["--days", str(day)]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                                timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        assert result.returncode == 0, f"{spec}\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
        return json.loads(output_path.read_text(encoding="utf-8"))
    return run


SETS = [("tomato", name) for name in ("calypso", "counter", "merlice", "determinate_reference",
                                      "rx958_managed_reference", "calypso_long_cycle")]
SETS += [("potato", "bintje"), ("potato", "tps_reference"), ("maize", "modern_hybrid")]


@pytest.mark.parametrize("crop,paramset", SETS)
@pytest.mark.parametrize("variant", ["F", "B", "S"])
def test_every_named_set_finishes_at_its_management_endpoint(native_run, crop, paramset, variant):
    result = native_run(crop, paramset=paramset, variant=variant)
    template = load_yaml(data_dir() / "crops" / crop / f"{crop}.yaml")
    parameters = load_yaml(data_dir() / "crops" / crop / "paramsets" / f"{paramset}.yaml")
    effective = effective_overrides(template, parameters["overrides"])
    end = effective["phenology"]["lifecycle"]["management_termination_day"]["v"]
    snapshot = result["snapshot"]
    assert result["last_day"] == snapshot["day"] == end
    assert snapshot["lifecycle"]["stop_reason"] == "management_termination"
    assert snapshot["lifecycle"]["terminal"] is True
    assert all(math.isfinite(snapshot["metrics"][key]) and snapshot["metrics"][key] >= 0
               for key in ("height_m", "leaf_area_m2", "biomass_g", "harvest_g"))


def test_default_applies_reviewed_rx958_management_and_proxy_provenance(native_run):
    result = native_run("tomato", day=35)
    effective = result["manifest"]["template"]
    assert effective["phenology"]["simulation"]["default_paramset"]["v"] == "rx958_managed_reference"
    assert next(c for c in effective["clocks"] if c["id"] == "truss_appearance")["parameters"]["a"]["conf"] == "E"
    assert next(e for e in effective["management_events"] if e["id"] == "topping")["enabled"]["v"] is True
    assert effective["phenology"]["stop_rule"]["truss_limit"]["v"] == 10


def apsim_maize_daily_thermal_time(t):
    """maize-017 physical p4, continuity reconstruction explicitly documented in map."""
    if t <= 0 or t > 44:
        return 0
    if t <= 18:
        return 10 * t / 18
    if t <= 34:
        return t - 8
    return 26 - 2.6 * (t - 34)


@pytest.mark.parametrize("temperature", [8, 15, 20, 25, 34, 40])
def test_maize_collared_leaves_follow_source_apsim_curve_and_9_8_switch(native_run, temperature):
    # Warm establishment allows the below-base10 leaf response to be tested after emergence.
    temperatures = [20] * 10 + [temperature] * 40
    result = native_run("maize", paramset="modern_hybrid", day=35,
                        environment={"daily_temperature": temperatures})
    snapshot = result["snapshot"]
    roots = [o for o in snapshot["organs"] if o["type"] == "root" and o["parent"] == 0]
    assert roots, "warm establishment must produce an emerged maize plant"
    emergence = min(o["birth_day"] for o in roots)
    thermal_sum = sum(apsim_maize_daily_thermal_time(t) for t in temperatures[emergence - 1:35])
    switch_tt = 57.9 * 9.8
    leaves = thermal_sum / 57.9 if thermal_sum <= switch_tt else 9.8 + (thermal_sum - switch_tt) / 30.9
    # A daily transition can discretize the phase boundary by less than one leaf.
    assert abs(snapshot["metrics"]["leaf_count"] - min(20, math.floor(leaves))) <= 1


@pytest.mark.parametrize("crop,paramset,expected", [("tomato", "calypso", 2),
                                                   ("maize", "modern_hybrid", 0),
                                                   ("potato", "bintje", 0),
                                                   ("potato", "tps_reference", 2)])
def test_cotyledons_match_propagule_not_a_universal_seedling(native_run, crop, paramset, expected):
    result = native_run(crop, paramset=paramset, day=35)
    assert sum(o["type"] == "cotyledon" for o in result["snapshot"]["organs"]) == expected


@pytest.mark.parametrize("temperature,period", [(17, 72), (20, 59), (23, 49)])
def test_tomato_fruit_uses_cohort_period_not_fixed_base10_degree_days(native_run, temperature, period):
    snapshot = native_run("tomato", paramset="calypso", day=100,
                          environment={"temperature": temperature})["snapshot"]
    cohorts = [o for o in snapshot["organs"] if o["type"] == "fruit" and 0 < o["maturity"] < 1]
    assert cohorts
    for fruit in cohorts:
        age = snapshot["day"] - fruit["birth_day"]
        assert abs(fruit["maturity"] * period - age) <= 1.01


def test_nearly_ripe_fruit_is_not_harvested_at_fds_0_95(native_run):
    snapshot = native_run("tomato", paramset="calypso", day=112,
                          management={"first_harvest_day": 112})["snapshot"]
    assert all(o["maturity"] >= 1 - 1e-10 for o in snapshot["organs"] if o["harvested"])


def test_potato_tuber_initiation_is_independent_of_flowering(native_run):
    snapshot = native_run("potato", paramset="bintje", day=40)["snapshot"]
    assert any(o["type"] == "tuber" for o in snapshot["organs"])
    assert not any(o["type"] == "flower" for o in snapshot["organs"])


@pytest.mark.parametrize("crop", ["maize", "potato"])
def test_physiological_maturity_does_not_end_the_managed_season(native_run, crop):
    template = load_yaml(data_dir() / "crops" / crop / f"{crop}.yaml")
    maturity = template["phenology"]["lifecycle"]["physiological_maturity_day"]["v"]
    snapshot = native_run(crop, day=maturity)["snapshot"]
    assert snapshot["lifecycle"]["terminal"] is False
    assert any(e["kind"] == "physiological_maturity" and e["plant_terminated"] is False
               for e in snapshot["events"])


def test_temperature_changes_development_but_management_is_calendar(native_run):
    cool = native_run("maize", day=6, environment={"temperature": 15})["snapshot"]
    warm = native_run("maize", day=6, environment={"temperature": 25})["snapshot"]
    assert not cool["organs"]
    assert any(o["type"] == "root" for o in warm["organs"])
    assert cool["lifecycle"]["planned_terminal_day"] == warm["lifecycle"]["planned_terminal_day"] == 150


@pytest.mark.parametrize("crop", ["tomato", "maize", "potato"])
def test_source_sink_accounts_for_every_gram_of_dry_matter(native_run, crop):
    metrics = native_run(crop, variant="S")["snapshot"]["metrics"]
    available = metrics["seed_source_dry_g"] + metrics["assimilated_dry_g"]
    accounted = sum(metrics[key] for key in ("dry_biomass_g", "harvest_dry_g", "removed_dry_g",
                                           "respired_dry_g", "reserve_dry_g"))
    assert available == pytest.approx(accounted, rel=1e-8, abs=1e-8)
    assert metrics["dry_biomass_g"] <= metrics["biomass_g"]
    assert metrics["harvest_dry_g"] <= metrics["harvest_g"]


def test_par_and_global_radiation_have_explicit_distinct_energy_basis(native_run):
    # LINTUL-POTATO potato-033: PAR is one half of global radiation by model convention.
    global_metrics = native_run("potato", variant="S", day=70,
                                environment={"radiation_mj_m2_day": 10})["snapshot"]["metrics"]
    par_metrics = native_run("potato", variant="S", day=70,
                             environment={"par_mj_m2_day": 5})["snapshot"]["metrics"]
    assert global_metrics["assimilated_dry_g"] == pytest.approx(par_metrics["assimilated_dry_g"])
    assert global_metrics["dry_biomass_g"] == pytest.approx(par_metrics["dry_biomass_g"])


def test_zero_light_has_only_the_declared_seed_carbon_source(native_run):
    metrics = native_run("tomato", variant="S", day=90,
                          environment={"par_mj_m2_day": 0})["snapshot"]["metrics"]
    assert metrics["assimilated_dry_g"] == 0
    assert metrics["dry_biomass_g"] + metrics["harvest_dry_g"] <= metrics["seed_source_dry_g"] + 1e-9


def test_leaf_area_matches_growing_unremoved_leaf_organs(native_run):
    snapshot = native_run("tomato", variant="S", day=150)["snapshot"]
    area = sum(o["leaf_area_m2"] for o in snapshot["organs"] if o["type"] == "leaf" and not o["removed"])
    assert snapshot["metrics"]["leaf_area_m2"] == pytest.approx(area)
    assert all(o["leaf_area_m2"] == 0 for o in snapshot["organs"] if o["type"] == "leaf" and o["removed"])
