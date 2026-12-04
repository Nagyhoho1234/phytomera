"""Tests of the fixed site-soil rule (SITE_SOIL_RULE_v1).  Run: python -I -X utf8 -m pytest research/yield/wofost/tests -q"""
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import site_soil as ss  # noqa: E402


def layers(clay, sand, soc=10.0, cfvo=0.0):
    return {f"{t}-{b}": {"clay_pct": clay, "sand_pct": sand, "silt_pct": 100 - clay - sand, "bdod_kg_dm3": 1.4,
                         "soc_g_kg": soc, "cfvo_pct": cfvo} for t, b in ss.LAYERS}


@pytest.mark.parametrize("clay,sand,cls", [(10, 80, "coarse"), (10, 40, "medium"), (25, 40, "medium"), (25, 10, "medium_fine"),
                                           (5, 5, "medium_fine"), (40, 20, "fine"), (35, 20, "fine"), (65, 5, "very_fine"),
                                           (17.9, 65.1, "coarse"), (10, 65, "medium"), (30, 15, "medium")])
def test_texture_class_rules(clay, sand, cls):
    assert ss.texture_class(clay, sand) == cls


def test_organic_class():
    lay = layers(20, 30, soc=150.0)["0-5"]
    assert ss.layer_class(lay) == "organic"


def test_derive_medium_matches_hypres_medium_curve():
    d = ss.derive(layers(25, 40), 100.0)
    top = ss.class_theta("medium", "top")
    sub = ss.class_theta("medium", "sub")
    exp_fc = (30 * top[1] + 70 * sub[1]) / 100.0
    assert d["SMFCF"] == pytest.approx(exp_fc)
    assert d["SMW"] < d["SMFCF"] < d["SM0"]
    assert d["WAV"] == pytest.approx((d["SMFCF"] - d["SMW"]) * 100.0)
    assert d["K0"] == pytest.approx(top[3])
    assert d["KSUB"] == pytest.approx(sub[3])


def test_root_zone_clip_and_fragments():
    d50 = ss.derive(layers(25, 40), 50.0)
    assert sum(r["used_thickness_cm"] for r in d50["layers"]) == 50.0
    d_cf = ss.derive(layers(25, 40, cfvo=20.0), 100.0)
    d0 = ss.derive(layers(25, 40), 100.0)
    assert d_cf["SMFCF"] == pytest.approx(0.8 * d0["SMFCF"])


def test_parse_and_median():
    body = {"properties": {"layers": [{"name": "clay", "unit_measure": {"d_factor": 10},
                                       "depths": [{"range": {"top_depth": 0, "bottom_depth": 5}, "values": {"mean": 250}},
                                                  {"range": {"top_depth": 5, "bottom_depth": 15}, "values": {"mean": None}}]}]}}
    p = ss.parse_soilgrids(body)
    assert p["0-5"]["clay_pct"] == 25.0 and p["5-15"]["clay_pct"] is None
    assert not ss.is_valid(p)
    m = ss.median_profile([{"0-5": {"clay_pct": 10}}, {"0-5": {"clay_pct": 30}}, {"0-5": {"clay_pct": 20}}])
    assert m["0-5"]["clay_pct"] == 20
