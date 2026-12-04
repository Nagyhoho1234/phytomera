"""Data-integrity tests for the WOFOST 7.2 verification data and generated run artefacts (pytest).

Run: python -I -X utf8 -m pytest research/yield/wofost/tests
"""
import hashlib
import json
import pathlib

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[4]
DATA = ROOT / "data/params/yield/wofost"
EX = ROOT / "examples/yield/wofost"


def test_manifest_hashes_match_files():
    manifest = json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) == 123 and "EUPL" in manifest["licence"]
    for f in manifest["files"]:
        assert hashlib.sha256((DATA / f["path"]).read_bytes()).hexdigest() == f["sha256"], f["path"]
        assert f["commit"] in f["url"]


def test_24_specs_and_assets_exist_and_reference_existing_files():
    specs = sorted(EX.glob("pcse_*_*.json"))
    assert len(specs) == 24
    for s in specs:
        d = json.loads(s.read_text(encoding="utf-8"))
        assert d["model_profile"]["id"] in ("yield-wofost-potato", "yield-wofost-maize")
        assert (s.parent / d["daily_field_weather_file"]).exists()
        assert (s.parent / d["yield"]["params"]).exists()


@pytest.mark.parametrize("path", sorted((EX / "pcse/params").glob("*.yaml")) +
                         [ROOT / "data/params/yield/potato/wofost72_potato_701.yaml",
                          ROOT / "data/params/yield/maize/wofost72_grain_maize_203.yaml"])
def test_every_parameter_carries_provenance(path):
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert d["format"] == "cropsim-wofost72-params-1"
    for k, v in d["params"].items():
        assert v["conf"] == "M-sw", k
        repo_commit, rest = v["src"].split(":", 1)
        assert "@" in repo_commit and "#" in rest, k
        assert len(v["sha256"]) == 64, k
        assert v["unit"], k
        if "page" in v:  # corroborated by Boons-Prins 1993 (shared-090)
            assert "shared-090" in v["note"]


def test_boons_prins_crosscheck_recorded():
    d = json.loads((DATA / "boons_prins_crosscheck.json").read_text(encoding="utf-8"))
    assert set(d) == {"Potato_701", "Grain_maize_203"}
    assert len(d["Potato_701"]["matches"]) > 30 and len(d["Grain_maize_203"]["matches"]) > 30
    assert "TSUMEM" in d["Potato_701"]["differences"]  # printed 200, PCSE file 170


def test_golden_hashes_present():
    g = json.loads((DATA / "golden/csv_hashes.json").read_text(encoding="utf-8"))
    assert set(g) == {"pcse_pp_10", "pcse_wlp_10", "pcse_pp_40", "pcse_wlp_40"}
    assert all(len(v) == 16 for v in g.values())


def test_reference_precision_blocks_are_not_loosened():
    # the verification compares at the case file's own Precision; guard against a silently edited reference file
    for kind in ("potentialproduction", "waterlimitedproduction"):
        d = yaml.load((DATA / f"wofost72/test_{kind}_wofost72_40.yaml").read_text(encoding="utf-8"), Loader=yaml.CSafeLoader)
        assert d["Precision"]["DVS"] == 0.0001 and d["Precision"]["TWSO"] == 0.1 and d["Precision"]["TRA"] == 0.001
