"""Active default sets keep source clocks and biological/management endpoints distinct."""

import copy
import math

import pytest

from cropsim_tools.common import load_yaml
from cropsim_tools.template.check import (
    FileReport,
    check_data,
    check_lifecycle,
    check_simulation_clock,
    effective_overrides,
)


def reports(template):
    report = FileReport("test", "template")
    check_lifecycle(template, report)
    check_simulation_clock(template, report)
    return {d.code for d in report.errors}


@pytest.fixture()
def maize(crops_dir):
    return load_yaml(crops_dir / "maize/maize.yaml")


@pytest.mark.parametrize("value", [0, -1, math.inf, math.nan, True])
def test_no_unbounded_or_nonpositive_safety_limit(maize, value):
    maize["phenology"]["lifecycle"]["safety_max_days"]["v"] = value
    assert "LIFECYCLE_DAY" in reports(maize)


def test_safety_guard_is_later_than_planned_events(maize):
    maize["phenology"]["lifecycle"]["safety_max_days"]["v"] = 150
    assert "LIFECYCLE_SAFETY" in reports(maize)


def test_management_and_maturity_are_distinct(maize):
    life = maize["phenology"]["lifecycle"]
    life["endpoint_kind"]["v"] = "physiological_maturity"
    life["physiological_maturity_day"]["v"] = 140
    life["management_termination_day"]["v"] = 135
    life["first_harvest_day"]["v"] = 130
    assert "LIFECYCLE_STOP" in reports(maize)
    life["endpoint_kind"]["v"] = "management"
    assert "LIFECYCLE_STOP" not in reports(maize)


def test_harvest_does_not_kill_a_plant(maize):
    maize["phenology"]["lifecycle"]["harvest_ends_plant"]["v"] = True
    assert "LIFECYCLE_DEATH" in reports(maize)


def test_maize_base10_cannot_replace_apsim_leaf_base8(maize):
    maize["leaves"]["appearance"]["phyllochron_phase1"]["base_temp"]["v"] = 10
    assert "SIMULATION_THERMAL_BASE" in reports(maize)


@pytest.mark.parametrize("crop,base", [("tomato", 0), ("potato", 4)])
def test_thermal_coefficients_cannot_change_base(crops_dir, crop, base):
    tpl = load_yaml(crops_dir / crop / f"{crop}.yaml")
    if crop == "tomato":
        tpl["phenology"]["simulation"]["leaf_clock"]["v"] = "thermal_time_base4"
    tpl["phenology"]["simulation"]["leaf_base_temp"]["v"] = base
    assert "SIMULATION_THERMAL_BASE" in reports(tpl)


def test_indeterminate_and_self_pruning_do_not_invent_death_age(crops_dir, registry):
    tpl = load_yaml(crops_dir / "tomato/tomato.yaml")
    det = load_yaml(crops_dir / "tomato/paramsets/determinate_reference.yaml")
    reference = effective_overrides(tpl, det["overrides"])
    assert tpl["phenology"]["lifecycle"]["physiological_maturity_day"]["v"] is None
    assert reference["phenology"]["lifecycle"]["physiological_maturity_day"]["v"] is None
    assert reference["phenology"]["lifecycle"]["shoot_cessation_day"]["v"] > 0
    assert not reports(reference)
    assert check_data(tpl, registry=registry).ok


def test_tps_has_separate_origin_and_no_bintje_leaf_coefficient_transfer(crops_dir):
    tpl = load_yaml(crops_dir / "potato/potato.yaml")
    ps = load_yaml(crops_dir / "potato/paramsets/tps_reference.yaml")
    effective = effective_overrides(tpl, ps["overrides"])
    assert tpl["phenology"]["lifecycle"]["origin"]["v"] == "planting"
    assert effective["phenology"]["lifecycle"]["origin"]["v"] == "sowing"
    assert effective["phenology"]["simulation"]["leaf_clock"]["v"] == "fixed_daily_rate"
    assert effective["phenology"]["lifecycle"]["physiological_maturity_day"]["conf"] == "E"
    assert not reports(effective)


def test_paramset_validation_checks_effective_clock(crops_dir, registry):
    tpl = load_yaml(crops_dir / "potato/potato.yaml")
    ps = load_yaml(crops_dir / "potato/paramsets/bintje.yaml")
    ps["overrides"]["phenology.simulation.leaf_base_temp"]["v"] = 4
    result = check_data(ps, kind="paramset", template=tpl, registry=registry)
    assert "SIMULATION_THERMAL_BASE" in {d.code for d in result.errors}


def test_effective_overrides_preserve_input_and_replace_provenance(crops_dir):
    tpl = load_yaml(crops_dir / "tomato/tomato.yaml")
    before = copy.deepcopy(tpl)
    ps = load_yaml(crops_dir / "tomato/paramsets/counter.yaml")
    result = effective_overrides(tpl, ps["overrides"])
    assert tpl == before
    a = next(c for c in result["clocks"] if c["id"] == "truss_appearance")["parameters"]["a"]
    assert a["v"] == -.2903
    assert a["src"] == ["tomato-072"]
    assert a["rows"] == ["tomato-072:p189"]


def test_observed_transplant_season_keeps_nursery_conversion_estimated(crops_dir):
    from datetime import date

    tpl = load_yaml(crops_dir / "tomato/tomato.yaml")
    ps = load_yaml(crops_dir / "tomato/paramsets/rx958_managed_reference.yaml")
    effective = effective_overrides(tpl, ps["overrides"])
    life = effective["phenology"]["lifecycle"]
    assert life["origin"]["v"] == "sowing"
    observed_days = (date.fromisoformat(life["reference_last_ripe_harvest_date"]["v"])
                     - date.fromisoformat(life["reference_greenhouse_planting_date"]["v"])).days
    assert observed_days == life["observed_transplant_to_termination_day"]["v"] == 176
    assert life["nursery_age_days"]["conf"] == "E"
    assert life["management_termination_day"]["v"] == observed_days + life["nursery_age_days"]["v"] == 211
    assert life["management_termination_day"]["conf"] == "E"
    assert life["first_harvest_day"]["conf"] == "E"
    assert all(value["conf"] == "E" for key, value in ps["overrides"].items()
               if key.startswith("clocks[truss_appearance].parameters."))


def test_long_greenhouse_cycle_is_explicit_design_scenario(crops_dir):
    tpl = load_yaml(crops_dir / "tomato/tomato.yaml")
    ps = load_yaml(crops_dir / "tomato/paramsets/calypso_long_cycle.yaml")
    life = effective_overrides(tpl, ps["overrides"])["phenology"]["lifecycle"]
    assert tpl["phenology"]["simulation"]["default_paramset"]["v"] == "rx958_managed_reference"
    assert life["management_termination_day"]["v"] == 300
    assert life["management_termination_day"]["conf"] == "D"
    assert life["physiological_maturity_day"]["v"] is None


def test_scenario_overrides_get_semantic_validation(crops_dir, registry):
    tpl = load_yaml(crops_dir / "potato/potato.yaml")
    scenario = next(o for o in tpl["scenario_options"] if o["id"] == "propagule")
    tps = next(v for v in scenario["values"] if v["id"] == "true_seed")
    tps["overrides"]["phenology.lifecycle.safety_max_days"]["v"] = 100
    result = check_data(tpl, registry=registry)
    assert any(d.code == "LIFECYCLE_SAFETY" and d.path.startswith("/scenario_options/") for d in result.errors)


@pytest.mark.parametrize("value", [0, -0.1, 1.01, math.inf, True])
def test_dry_matter_mass_basis_is_a_physical_fraction(maize, value):
    maize["phenology"]["simulation"]["fruit_dry_matter_fraction"]["v"] = value
    assert "SIMULATION_DRY_FRACTION" in reports(maize)
