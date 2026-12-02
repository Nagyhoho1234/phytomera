"""Negative fixtures: every mutation of the minimal template must fail with the expected diagnostic."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest
from conftest import MINI_REGISTRY

from cropsim_tools.template import check_data


def run(data: dict[str, Any]):
    return check_data(data, kind="template", registry=MINI_REGISTRY)


def codes(report) -> set[str]:
    return {d.code for d in report.errors}


def test_minimal_is_valid(minimal):
    report = run(minimal)
    assert report.ok, [d.to_dict() for d in report.errors]
    assert not report.warnings


def _m_without_src(d):
    del d["leaves"]["appearance"]["phyllochron"]["src"]


def _unknown_source(d):
    d["axes"][0]["phytomer_count"]["src"] = ["nobody99"]
    d["sources"].append("nobody99")


def _bad_position(d):
    d["inflorescences"][0]["position"]["v"] = "sideways(main_stem)"


def _unknown_unit(d):
    d["propagule"]["planting_depth"]["unit"] = "furlong"


def _override_missing_path(d):
    d["scenario_options"][0]["values"][1]["overrides"]["management_events[hilling].enabledd"] = {"v": False, "conf": "D"}


def _pollination_without_inflorescence(d):
    d["yield"]["requires_pollination"]["v"] = True
    del d["yield"]["inflorescence"]


def _bad_flag(d):
    d["variant"]["type_or_cultivar"]["conf"] = "X"


def _missing_en_label(d):
    d["scenario_options"][0]["label"] = {"hu": "Töltögetés"}


def _unit_dimension(d):
    d["propagule"]["planting_depth"]["unit"] = "degC_day"


def _underground_bearer(d):
    d["yield"]["location"]["borne_on"]["v"] = "main_stem"


def _position_unknown_axis(d):
    d["inflorescences"][0]["position"]["v"] = "terminal(ghost_axis)"


def _clock_table_mismatch(d):
    d["clocks"][1]["parameters"]["y"]["v"] = [72, 62]


def _duplicate_id(d):
    d["axes"].append(copy.deepcopy(d["axes"][0]))


def _l_without_src(d):
    del d["axes"][0]["phytomer_count"]["src"]


def _null_value_with_sourced_flag(d):
    d["axes"][0]["phytomer_count"]["v"] = None


def _range_inverted(d):
    d["validation_ranges"][0]["range"].update({"min": 20, "max": 10})


def _bad_node_range(d):
    d["axes"][1]["arises_from"]["v"] = "axillary(main_stem, 9..3)"


def _option_default_unknown(d):
    d["scenario_options"][0]["default"] = "sometimes"


def _record_without_conf(d):
    del d["propagule"]["type"]["conf"]


def _unknown_zone(d):
    d["axes"][1]["arises_from"]["v"] = "axillary(main_stem, somewhere)"


def _sources_list_missing(d):
    d["sources"].remove("srcL")


CASES: list[tuple[str, Callable[[dict[str, Any]], None], str, str]] = [
    ("m_without_src", _m_without_src, "M_NO_SRC", "needs a non-empty 'src'"),
    ("l_without_src", _l_without_src, "L_NO_SRC", "needs a non-empty 'src'"),
    ("unknown_source", _unknown_source, "UNKNOWN_SOURCE", "nobody99"),
    ("bad_position_rule", _bad_position, "POSITION_KIND", "sideways"),
    ("unknown_unit", _unknown_unit, "UNKNOWN_UNIT", "furlong"),
    ("override_missing_path", _override_missing_path, "OVERRIDE_PATH", "does not resolve"),
    ("pollination_without_inflorescence", _pollination_without_inflorescence, "POLLINATION_NO_INFLORESCENCE", "requires_pollination"),
    ("bad_flag", _bad_flag, "BAD_FLAG", "not a valid evidence flag"),
    ("missing_en_label", _missing_en_label, "LABEL_EN", "label without 'en'"),
    ("unit_dimension", _unit_dimension, "UNIT_DIMENSION", "expects length"),
    ("underground_bearer", _underground_bearer, "YIELD_UNDERGROUND_BEARER", "below ground"),
    ("position_unknown_axis", _position_unknown_axis, "POSITION_AXIS", "ghost_axis"),
    ("clock_table_mismatch", _clock_table_mismatch, "CLOCK_PARAM", "equal length"),
    ("duplicate_id", _duplicate_id, "DUPLICATE_ID", "duplicate id"),
    ("null_with_sourced_flag", _null_value_with_sourced_flag, "NULL_VALUE", "null"),
    ("range_inverted", _range_inverted, "RANGE", "greater than max"),
    ("bad_node_range", _bad_node_range, "POSITION_RANGE", "empty node range"),
    ("option_default_unknown", _option_default_unknown, "OPTION_DEFAULT", "sometimes"),
    ("record_without_conf", _record_without_conf, "RECORD_CONF", "without 'conf'"),
    ("unknown_zone", _unknown_zone, "POSITION_ZONE", "somewhere"),
    ("sources_list_incomplete", _sources_list_missing, "SOURCES_LIST", "srcL"),
]


def test_at_least_eight_negative_fixtures():
    assert len(CASES) >= 8


@pytest.mark.parametrize(("name", "mutate", "code", "fragment"), CASES, ids=[c[0] for c in CASES])
def test_negative_fixture_fails(minimal, name, mutate, code, fragment):
    mutate(minimal)
    report = run(minimal)
    assert not report.ok, f"{name} unexpectedly passed"
    assert code in codes(report), [d.to_dict() for d in report.errors]
    matching = [d for d in report.errors if d.code == code]
    assert any(fragment in d.message for d in matching), [d.message for d in matching]


def test_pollination_diagnostic_path(minimal):
    _pollination_without_inflorescence(minimal)
    report = run(minimal)
    d = next(d for d in report.errors if d.code == "POLLINATION_NO_INFLORESCENCE")
    assert d.path == "/yield/requires_pollination"


def test_unknown_with_value_is_a_warning_not_an_error(minimal):
    minimal["axes"][0]["phytomer_count"].update({"conf": "?", "v": 3})
    del minimal["axes"][0]["phytomer_count"]["src"]
    report = run(minimal)
    assert report.ok
    assert any(d.code == "UNKNOWN_NONNULL" for d in report.warnings)


def test_missing_hungarian_label_is_a_warning(minimal):
    minimal["management_events"][0]["label"] = {"en": "Hilling"}
    report = run(minimal)
    assert report.ok
    assert any(d.code == "LABEL_HU" for d in report.warnings)


def test_gap_record_with_null_is_fine(minimal):
    minimal["axes"][0]["phytomer_count"] = {"v": None, "conf": "?", "unit": "count"}
    assert run(minimal).ok


def test_paramset_override_to_missing_path_fails(minimal):
    ps = {
        "schema_version": "0.3",
        "paramset": {"id": "p", "crop": "toy", "status": "stub"},
        "label": {"en": "P", "hu": "P"},
        "maps": ["map-001"],
        "overrides": {"leaves.appearance.nothing": {"v": 1, "conf": "D"}},
    }
    report = check_data(ps, kind="paramset", registry=MINI_REGISTRY, template=minimal)
    assert "OVERRIDE_PATH" in codes(report)


def test_paramset_override_unit_dimension_checked(minimal):
    ps = {
        "schema_version": "0.3",
        "paramset": {"id": "p", "crop": "toy", "status": "stub"},
        "label": {"en": "P", "hu": "P"},
        "maps": ["map-001"],
        "overrides": {"leaves.appearance.phyllochron": {"v": 28, "unit": "cm", "conf": "D"}},
    }
    report = check_data(ps, kind="paramset", registry=MINI_REGISTRY, template=minimal)
    assert "UNIT_DIMENSION" in codes(report)


def test_paramset_valid(minimal):
    ps = {
        "schema_version": "0.3",
        "paramset": {"id": "p", "crop": "toy", "status": "stub"},
        "label": {"en": "P", "hu": "P"},
        "maps": ["map-001"],
        "overrides": {"leaves.appearance.phyllochron": {"v": 30, "unit": "degC_day", "conf": "M", "src": ["map-001"]}},
    }
    report = check_data(ps, kind="paramset", registry=MINI_REGISTRY, template=minimal)
    assert report.ok, [d.to_dict() for d in report.errors]
