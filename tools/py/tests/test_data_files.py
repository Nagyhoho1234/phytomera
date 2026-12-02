"""Every data file in data/ passes its checks; schema, units and vocabulary stay consistent."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from cropsim_tools import schemagen, units
from cropsim_tools.common import data_dir, load_yaml
from cropsim_tools.template import check_file
from cropsim_tools.template.position import PositionError, parse_position, parse_rule

CROPS = ["tomato", "potato", "maize"]


def test_three_crops_and_nine_paramsets_exist(crop_files, paramset_files):
    assert [p.stem for p in crop_files] == ["maize", "potato", "tomato"]
    assert sorted(p.stem for p in paramset_files) == ["bintje", "calypso", "calypso_long_cycle", "counter", "determinate_reference", "merlice", "modern_hybrid", "rx958_managed_reference", "tps_reference"]


@pytest.mark.parametrize("crop", CROPS)
def test_crop_template_passes(crops_dir, registry, crop):
    report = check_file(crops_dir / crop / f"{crop}.yaml", registry=registry)
    assert report.ok, [d.to_dict() for d in report.errors]
    assert not report.warnings, [d.to_dict() for d in report.warnings]


@pytest.mark.parametrize("crop", CROPS)
def test_paramsets_pass(crops_dir, registry, crop):
    for p in sorted((crops_dir / crop / "paramsets").glob("*.yaml")):
        report = check_file(p, paramset=True, registry=registry)
        assert report.ok, (p, [d.to_dict() for d in report.errors])
        data = load_yaml(p)
        assert data["paramset"]["status"] == "filled"
        assert data["overrides"], p
        assert data["maps"], p


def test_paramset_index_matches_files(crops_dir):
    for crop in CROPS:
        tpl = load_yaml(crops_dir / crop / f"{crop}.yaml")
        on_disk = sorted(p.stem for p in (crops_dir / crop / "paramsets").glob("*.yaml"))
        assert sorted(tpl["paramsets"]) == on_disk


def test_schema_file_is_up_to_date():
    committed = (data_dir() / "schema" / "crop_template.schema.json").read_text(encoding="utf-8")
    assert committed.replace("\r\n", "\n") == schemagen.dumps(schemagen.build_schema())


def test_schema_is_draft07_and_loads():
    schema = json.loads((data_dir() / "schema" / "crop_template.schema.json").read_text(encoding="utf-8"))
    assert schema["$schema"].endswith("draft-07/schema#")
    assert "record" in schema["$defs"]
    for block in ("sources", "scenario_options", "paramsets", "model_variants", "clocks", "biomass", "optics", "physiology",
                  "stress_response", "management_events", "validation_ranges", "fractal_descriptors_expected", "render_hints",
                  "open_questions"):
        assert block in schema["properties"], block
    assert schema["x-field-dimensions"]
    dims = set(schema["x-dimension-units"])
    assert set(schema["x-field-dimensions"].values()) <= dims


def test_registry_entries_match_source_schema(registry):
    from jsonschema import Draft7Validator

    schema = json.loads((data_dir() / "schema" / "crop_template.schema.json").read_text(encoding="utf-8"))
    v = Draft7Validator({"allOf": [{"$ref": "#/$defs/source"}], "$defs": schema["$defs"]})
    for key, entry in registry.items():
        errs = list(v.iter_errors(entry))
        assert not errs, (key, [e.message for e in errs])
        if entry["status"] == "mapped":
            assert entry.get("map"), key


def test_registry_covers_all_used_sources(crop_files, paramset_files, registry):
    used: set[str] = set()
    for p in crop_files:
        used |= set(check_file(p, registry=registry).stats["sources_used"])
    for p in paramset_files:
        used |= set(check_file(p, paramset=True, registry=registry).stats["sources_used"])
    assert used <= set(registry)
    assert set(registry) <= used | {"potato-004", "potato-005"}, "registry has unused keys"


def test_units_table_has_required_symbols():
    t = units.table()
    for sym in ("cm", "mm", "deg", "d", "count", "per_day", "mm per degC_day", "degF_day", "degC_day", "degC"):
        assert sym in t, sym
    assert units.dimension_of("degF_day") == "thermal_time"
    assert units.convert(180.0, "degF_day", "degC_day") == pytest.approx(100.0)
    assert units.convert(100.0, "degF_day", "degC_day") == pytest.approx(100.0 / 1.8)
    assert units.convert(50.0, "degF", "degC") == pytest.approx(10.0)
    assert units.convert(30, "cm", "mm") == pytest.approx(300.0)
    with pytest.raises(ValueError):
        units.convert(1, "cm", "d")


def test_every_schema_unit_dimension_is_declared():
    raw = load_yaml(data_dir() / "schema" / "units.yaml")
    for sym, u in raw["units"].items():
        assert u["dimension"] in raw["dimensions"], sym
    for dim, d in raw["dimensions"].items():
        assert d["canonical"] in raw["units"], dim
        assert raw["units"][d["canonical"]]["dimension"] == dim


@pytest.mark.parametrize("rule", [
    "terminal(main_stem)", "axillary(main_stem, 1..12)", "axillary(culm, 12..14)", "axillary(culm, mid)",
    "extra_axillary(primary_shoot, every_third_after_first_truss)", "subapical_swelling(stolon)",
    "node_whorl(culm, below_ground)", "embryonic", "adventitious(primary_shoot, hypocotyl)", "axillary(culm,3)",
])
def test_position_rule_grammar_accepts(rule):
    parse_rule(rule)
    vocab = load_yaml(data_dir() / "schema" / "vocabulary.yaml")
    assert re.fullmatch(vocab["position_rule"]["regex"]["rule"], rule)


@pytest.mark.parametrize("rule", [
    "terminal()", "terminal(a, b)", "sideways(x)", "axillary(x)", "axillary(x, 5..2)", "axillary(x, nowhere)",
    "embryonic(x)", "adventitious(x, 3)", "Terminal(x)",
])
def test_position_rule_grammar_rejects(rule):
    with pytest.raises(PositionError):
        parse_rule(rule)


def test_compound_position_rule():
    rules = parse_position("terminal(main_stem) and terminal(apical_branch)")
    assert [r.axis for r in rules] == ["main_stem", "apical_branch"]


def test_vocabulary_flags_match_design():
    vocab = load_yaml(data_dir() / "schema" / "vocabulary.yaml")
    assert set(vocab["conf"]) == {"M", "L", "E", "?", "D"}


def test_all_data_is_lf_and_utf8():
    for p in data_dir().rglob("*.*"):
        if p.suffix in (".yaml", ".json"):
            raw = p.read_bytes()
            assert b"\r\n" not in raw, p
            raw.decode("utf-8")


def test_cli_exit_codes(tmp_path: Path):
    py = sys.executable
    # Bootstrap the checked-out source even when the venv has another editable worktree installed.
    source = str(Path(__file__).resolve().parents[1])
    bootstrap = f"import sys,runpy;sys.path.insert(0,{source!r});runpy.run_module('cropsim_tools.template',run_name='__main__')"
    command = [py, "-I", "-c", bootstrap]
    ok = subprocess.run(command + ["check", str(data_dir() / "crops" / "maize" / "maize.yaml")],
                        capture_output=True, text=True, encoding="utf-8")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: '0.3'\ncrop: {id: x}\n", encoding="utf-8")
    res = subprocess.run(command + ["check", "--json", str(bad)],
                         capture_output=True, text=True, encoding="utf-8")
    assert res.returncode == 2
    report = json.loads(res.stdout)
    assert report["ok"] is False
    assert report["files"][0]["error_count"] > 0
    missing = subprocess.run(command + ["check", str(tmp_path / "nope.yaml")],
                             capture_output=True, text=True, encoding="utf-8")
    assert missing.returncode == 2
