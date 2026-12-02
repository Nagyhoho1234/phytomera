"""Transcription tests: plan values are carried over unchanged, with flags, and the plan's option table is complete."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from conftest import FIXTURES

from cropsim_tools.common import load_yaml
from cropsim_tools.template.check import resolve_path

PLAN_FIXTURES = {"potato": "plan_potato_2_4.txt", "maize": "plan_maize_2_5.txt", "tomato": "plan_tomato_2_6.txt"}


def count_conf(data: Any, flag: str) -> int:
    """Count records (not qualifiers) with the given flag, outside scenario options."""
    from cropsim_tools.template.check import iter_records

    return sum(1 for r in iter_records(data) if not r.qualifier and r.data.get("conf") == flag and not r.dotted.startswith("scenario_options"))


@pytest.mark.parametrize("crop", ["potato", "maize", "tomato"])
def test_m_records_cover_plan_m_tags(crops_dir: Path, crop: str):
    text = (FIXTURES / PLAN_FIXTURES[crop]).read_text(encoding="utf-8")
    tags = len(re.findall(r"\[M:", text))
    tpl = load_yaml(crops_dir / crop / f"{crop}.yaml")
    assert tags > 0
    assert count_conf(tpl, "M") >= tags


@pytest.mark.parametrize("crop", ["potato", "maize", "tomato"])
def test_every_m_record_names_a_map_id_and_page_rows(crops_dir: Path, registry, crop: str):
    from cropsim_tools.template.check import iter_records

    tpl = load_yaml(crops_dir / crop / f"{crop}.yaml")
    for r in iter_records(tpl):
        if r.data.get("conf") == "M":
            assert any(registry[s]["status"] == "mapped" for s in r.data["src"]), r.dotted


def get(tpl: dict[str, Any], path: str) -> dict[str, Any]:
    return resolve_path(tpl, path)


def test_potato_values(crops_dir: Path):
    t = load_yaml(crops_dir / "potato" / "potato.yaml")
    d = get(t, "propagule.sprout_elongation.default")
    assert (d["v"], d["unit"], d["base_temp"]["v"], d["src"], d["rows"]) == (1.0, "mm per degC_day", 2, ["potato-032", "potato-033"], ["potato-032:p4", "potato-033:p114"])
    a = get(t, "propagule.sprout_elongation.alt")
    assert (a["v"], a["base_temp"]["v"], a["src"], a["rows"]) == (0.7, 0, ["potato-031"], ["potato-031:p4"])
    assert d["conf"] == a["conf"] == "M"
    ph = get(t, "axes[main_stem].phyllotaxis.divergence_deg")
    assert (ph["v"], ph["unit"], ph["rows"]) == (138.5, "deg", ["potato-061:p7"])
    assert get(t, "axes[main_stem].phytomer_count.true_seed")["v"] == 15.9
    assert get(t, "axes[main_stem].phytomer_count.seedling_tuber")["v"] == 17.2
    assert get(t, "leaves.appearance.phyllochron_bintje_base0")["v"] == 28
    assert get(t, "leaves.appearance.phyllochron_base4")["min"] == 24.3
    assert get(t, "leaves.appearance.phyllochron_base4")["max"] == 28.2
    assert get(t, "leaves.appearance.phyllochron")["min"] == 32
    assert get(t, "leaves.appearance.phyllochron")["max"] == 41
    assert (get(t, "leaves.appearance.leaf_appearance_rate")["min"], get(t, "leaves.appearance.leaf_appearance_rate")["max"]) == (0.33, 0.53)
    clocks = {c["id"]: c for c in t["clocks"]}
    beta = clocks["development_beta"]["parameters"]
    assert (beta["optimum"]["v"], beta["ceiling"]["v"], beta["base"]["v"], beta["base"]["pm"]["v"]) == (23.4, 34.6, 5.5, 5.2)
    assert beta["base"]["rows"] == ["potato-074:p33"]
    assert clocks["tuberisation"]["parameters"]["base"]["rows"] == ["potato-033:p115"]
    assert clocks["sprout_canopy_lintul"]["parameters"]["base"]["v"] == 2
    assert clocks["sprout_canopy_dss"]["parameters"]["base"]["v"] == 0
    y = t["yield"]
    assert y["location"]["above_ground"]["v"] is False
    assert y["location"]["borne_on"]["v"] == "stolon"
    assert y["location"]["position"]["v"] == "subapical_swelling(stolon)"
    assert y["requires_pollination"]["v"] is False
    assert (y["number_per_plant"]["greenhouse"]["min"], y["number_per_plant"]["greenhouse"]["max"]) == (24.6, 31.4)
    assert (get(t, "roots.max_depth")["min"], get(t, "roots.max_depth")["max"]) == (59, 140)
    assert get(t, "roots.elongation_rate")["v"] == 1.2
    assert (get(t, "axes[stolon].count")["min"], get(t, "axes[stolon].count")["max"]) == (10.5, 11.6)
    assert get(t, "axes[apical_branch].count")["max"] == 14.0
    assert get(t, "propagule.planting_depth")["conf"] == "E"
    assert get(t, "inflorescences[cyme].position")["v"] == "terminal(main_stem) and terminal(apical_branch)"
    t_emerg = get(t, "phenology.timing.emergence_chamber")
    assert (t_emerg["t10"]["v"], t_emerg["t17"]["v"], t_emerg["t25"]["v"]) == (21, 9, 7)
    assert get(t, "phenology.timing.emergence_dss_example")["v"] == 28


def test_maize_values(crops_dir: Path):
    t = load_yaml(crops_dir / "maize" / "maize.yaml")
    p1, p2, sw = (get(t, f"leaves.appearance.{k}") for k in ("phyllochron_phase1", "phyllochron_phase2", "switch_leaf"))
    assert (p1["v"], p1["pm"]["v"], p2["v"], p2["pm"]["v"], sw["v"], sw["pm"]["v"]) == (57.9, 7.5, 30.9, 5.7, 9.8, 1.2)
    assert p1["base_temp"]["v"] == 8 and p1["src"] == ["maize-017"]
    assert get(t, "axes[culm].leaves_above_ear_inbred_panel")["v"] == 5.29
    assert get(t, "axes[culm].leaves_above_ear_inbred_panel")["pm"]["v"] == 0.81
    h = get(t, "axes[culm].leaves_above_ear")
    assert (h["min"], h["max"]) == (5.1, 5.7)
    tm = get(t, "axes[culm].leaves_above_ear_treatment_means")
    assert (tm["min"], tm["max"]) == (4.5, 6.2)
    assert get(t, "propagule.emergence_thermal_time.original")["unit"] == "degF_day"
    assert (get(t, "propagule.emergence_thermal_time.converted")["min"], get(t, "propagule.emergence_thermal_time.converted")["max"]) == (56, 67)
    assert get(t, "roots.root_front_velocity_phase1")["v"] == 0.62
    assert get(t, "roots.root_front_velocity_phase2")["v"] == 3.12
    assert (get(t, "roots.max_depth")["min"], get(t, "roots.max_depth")["max"]) == (120, 157)
    assert get(t, "phenology.milestones.r1_vt")["v"] == 790
    assert (get(t, "phenology.milestones.r6")["min"], get(t, "phenology.milestones.r6")["max"]) == (1300, 1470)
    assert (get(t, "phenology.milestones.r6_original")["min"], get(t, "phenology.milestones.r6_original")["max"]) == (2350, 2650)
    assert get(t, "phenology.milestones.r1_vt_original")["v"] == 1420
    box = get(t, "fractal_descriptors_expected.shoot.box_counting_2d")
    assert (box["min"], box["max"], box["rows"]) == (1.07, 1.26, ["shared-063:p131-139"])
    assert get(t, "fractal_descriptors_expected.roots.box_counting")["conf"] == "?"
    assert get(t, "yield.requires_pollination")["v"] is True
    assert get(t, "yield.inflorescence")["v"] == "ear"
    assert get(t, "inflorescences[ear].position")["v"] == "axillary(culm, 12..14)"
    assert get(t, "inflorescences[tassel].position")["v"] == "terminal(culm)"
    assert get(t, "yield.location.position")["v"] == "axillary(culm, mid)"
    assert (get(t, "yield.number_per_plant")["min"], get(t, "yield.number_per_plant")["max"]) == (400, 700)
    clocks = {c["id"]: c for c in t["clocks"]}
    assert clocks["leaf_appearance_base8"]["parameters"]["base"]["v"] == 8
    assert clocks["milestones_base10"]["parameters"]["base"]["v"] == 10
    assert get(t, "roots.shoot_borne_total")["max"] == 70


def test_tomato_values(crops_dir: Path):
    t = load_yaml(crops_dir / "tomato" / "tomato.yaml")
    ax = "axes[primary_shoot]"
    assert get(t, f"{ax}.leaves_before_first_truss")["v"] == 9
    assert get(t, f"{ax}.leaves_before_first_truss")["rows"] == ["tomato-072:p220"]
    assert (get(t, f"{ax}.leaves_before_first_truss_most_experiments")["min"], get(t, f"{ax}.leaves_before_first_truss_most_experiments")["max"]) == (7.5, 8.8)
    assert (get(t, f"{ax}.leaves_before_first_truss_low_light_raising")["min"], get(t, f"{ax}.leaves_before_first_truss_low_light_raising")["max"]) == (9.0, 11.8)
    assert (get(t, f"{ax}.leaves_before_first_truss_night_temperature")["min"], get(t, f"{ax}.leaves_before_first_truss_night_temperature")["max"]) == (7.1, 10.1)
    ph = f"{ax}.phyllotaxis"
    assert get(t, f"{ph}.divergence_deg")["v"] == 140 and get(t, f"{ph}.divergence_deg")["conf"] == "D"
    assert get(t, f"{ph}.divergence_deg")["pm"]["v"] == 10
    assert get(t, f"{ph}.divergence_deg_tomato_010")["v"] == 130
    assert get(t, f"{ph}.divergence_deg_tomato_012")["v"] == 140
    assert get(t, f"{ph}.divergence_deg_tomato_040")["v"] == 144
    assert get(t, f"{ph}.divergence_deg_tomato_040")["rows"] == ["tomato-040:p4-5"]
    assert (get(t, "axes[sympodial_unit].leaves_per_truss_measured")["min"], get(t, "axes[sympodial_unit].leaves_per_truss_measured")["max"]) == (2.87, 3.06)
    clocks = {c["id"]: c for c in t["clocks"]}
    tr = clocks["truss_appearance"]["parameters"]
    assert (tr["a"]["v"], tr["b"]["v"], tr["c"]["v"]) == (-0.296, 0.1454, -0.0010)
    assert (tr["check_first_truss_20C"]["v"], tr["check_truss_31_20C"]["v"]) == (7.2, 9.2)
    assert clocks["truss_appearance"]["parameters"]["a"]["rows"] == ["tomato-056:p31", "tomato-056:p47"]
    assert clocks["leaf_initiation"]["parameters"]["factor_of_truss_rate"]["v"] == 3
    fp = clocks["fruit_period_de_koning"]["parameters"]
    assert (fp["x"]["v"], fp["y"]["v"]) == ([17, 19, 21, 23], [72, 62, 56, 49])
    tp = clocks["fruit_period_tomsim"]["parameters"]
    assert (tp["x"]["v"], tp["y"]["v"]) == ([17, 20, 23], [71, 56, 48])
    assert tp["y"]["rows"] == ["tomato-072:p190"]
    assert clocks["thermal_time_base4"]["parameters"]["base"]["v"] == 4
    assert clocks["leaf_elongation"]["parameters"]["base"]["v"] == 6.8
    assert (get(t, "leaves.appearance.phyllochron")["min"], get(t, "leaves.appearance.phyllochron")["max"]) == (29, 48)
    assert get(t, "phenology.stop_rule.truss_limit")["v"] == 7
    assert get(t, "phenology.stop_rule.truss_limit")["conf"] == "E"
    assert get(t, "leaves.leaflet_count")["v"] == 11 and get(t, "leaves.leaflet_count_alt")["v"] == 7
    y = t["yield"]
    assert y["location"]["above_ground"]["v"] is True
    assert y["location"]["borne_on"]["v"] == "truss"
    assert y["location"]["position"]["v"].startswith("extra_axillary(primary_shoot, every_third_after_first_truss)")
    assert y["requires_pollination"]["v"] is True and y["inflorescence"]["v"] == "truss"
    assert get(t, "inflorescences[truss].position")["v"] == "terminal(primary_shoot) and terminal(sympodial_unit)"
    assert t["variant"]["growth_habit"]["v"] == "indeterminate"
    merlice = load_yaml(crops_dir / "tomato" / "paramsets" / "merlice.yaml")
    ph = merlice["overrides"]["leaves.appearance.phyllochron"]
    assert (ph["v"], ph["unit"], ph["base_temp"]["v"], ph["src"]) == (32.5, "degC_day", 4, ["tomato-038"])


# Plan 2.2 option table: crop -> option ids that must exist (RESEARCH_PLAN section 2.2).
PLAN_OPTIONS = {
    "tomato": ["growth_habit", "growing_system", "propagation", "side_shoot_removal", "leaf_removal", "truss_pruning", "topping",
               "truss_limit", "fruit_type", "harvest", "paramset", "environment", "plant_context", "random_seed", "ensemble_size",
               "run_length"],
    "maize": ["genotype_class", "tillers", "ears", "kernel_set", "kernel_type", "paramset", "environment", "plant_context",
              "random_seed", "ensemble_size", "run_length"],
    "potato": ["propagule", "main_stems", "maturity_class", "hilling", "berries", "tuber_type", "paramset", "environment",
               "plant_context", "random_seed", "ensemble_size", "run_length"],
}


@pytest.mark.parametrize("crop", ["tomato", "maize", "potato"])
def test_scenario_options_match_plan_table(crops_dir: Path, crop: str):
    t = load_yaml(crops_dir / crop / f"{crop}.yaml")
    ids = [o["id"] for o in t["scenario_options"]]
    assert ids == PLAN_OPTIONS[crop]
    for o in t["scenario_options"]:
        assert o["label"]["en"] and o["label"]["hu"], o["id"]
        for v in o.get("values", []):
            assert v["label"]["en"] and v["label"]["hu"], (o["id"], v["id"])


def test_option_defaults_are_the_first_value_listed_in_the_plan(crops_dir: Path):
    expect = {
        "tomato": {"growth_habit": "indeterminate", "growing_system": "greenhouse_trellised", "propagation": "transplanted",
                   "fruit_type": "round", "harvest": "remove_ripe", "truss_limit": 7},
        "maize": {"genotype_class": "hybrid", "tillers": "off", "ears": "one", "kernel_set": "full", "kernel_type": "yellow_dent"},
        "potato": {"propagule": "seed_tuber", "main_stems": 3, "maturity_class": "mid", "hilling": "enabled", "berries": "low_set_rate"},
    }
    for crop, defaults in expect.items():
        t = load_yaml(crops_dir / crop / f"{crop}.yaml")
        got = {o["id"]: o["default"] for o in t["scenario_options"]}
        for k, v in defaults.items():
            assert got[k] == v, (crop, k)


def test_hungarian_labels_use_proper_characters(crops_dir: Path):
    t = load_yaml(crops_dir / "tomato" / "tomato.yaml")
    opts = {o["id"]: o for o in t["scenario_options"]}
    assert opts["growth_habit"]["label"]["hu"] == "Növekedési típus"
    vals = {v["id"]: v for v in opts["growth_habit"]["values"]}
    assert vals["indeterminate"]["label"]["hu"] == "folytonos növekedésű"
    assert vals["determinate"]["label"]["hu"].startswith("determinált")
    text = (crops_dir / "tomato" / "tomato.yaml").read_text(encoding="utf-8")
    assert "\ufffd" not in text
    assert all("?" not in v["label"]["hu"] for o in t["scenario_options"] for v in o.get("values", []))


def test_gap_records_are_null(crops_dir: Path):
    from cropsim_tools.template.check import iter_records

    for crop in ("tomato", "potato", "maize"):
        t = load_yaml(crops_dir / crop / f"{crop}.yaml")
        gaps = [r for r in iter_records(t) if r.data.get("conf") == "?"]
        assert gaps
        assert all(r.data["v"] is None for r in gaps), crop


def test_model_variants_and_hard_anchors(crops_dir: Path):
    for crop in ("tomato", "potato", "maize"):
        t = load_yaml(crops_dir / crop / f"{crop}.yaml")
        assert {v["id"] for v in t["model_variants"]} == {"F", "B", "S"}
        assert [v["id"] for v in t["model_variants"] if v.get("recommended")] == ["B"]
        assert t["yield"]["location"]["position"]["conf"] == "D"
        assert t["yield"]["location"]["borne_on"]["conf"] == "D"
        assert set(t["optics"]["organ_classes"]["leaf"]["reflectance"]) == {"532", "905", "1064", "1550"}
