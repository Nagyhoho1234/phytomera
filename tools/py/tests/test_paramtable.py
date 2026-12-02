"""PARAMETER_TABLE.csv loader and evidence lookup."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from cropsim_tools.common import load_yaml
from cropsim_tools.paramtable import evidence_rows, load, lookup, write_evidence
from cropsim_tools.paramtable.table import default_table_path

pytestmark = pytest.mark.skipif(not default_table_path().exists(), reason="literature/PARAMETER_TABLE.csv not available")


def test_table_loads_with_expected_size():
    rows = load()
    # 12,707 is the imported baseline; ongoing source mapping adds evidence rows.
    assert len(rows) >= 12707
    assert {r.crop for r in rows} >= {"tomato", "potato", "maize", "generic"}
    assert {r.confidence for r in rows} <= {"L", "L?", "D"}


def test_lookup_equal_or_extends():
    rows = lookup("tomato", "leaves.appearance.phyllochron")
    assert rows
    assert all(r.template_field == "leaves.appearance.phyllochron" or r.template_field.startswith("leaves.appearance.phyllochron.") for r in rows)
    keys = [r.sort_key for r in rows]
    assert keys == sorted(keys)
    wide = lookup("tomato", "leaves")
    assert len(wide) > len(rows)
    # prefix match is on whole path segments: "leaves" must not match "leavesX.y"
    assert all(r.template_field == "leaves" or r.template_field.startswith("leaves.") for r in wide)


def test_evidence_for_tomato_has_over_100_rows(crops_dir: Path, tmp_path: Path):
    tpl = load_yaml(crops_dir / "tomato" / "tomato.yaml")
    out = tmp_path / "sub" / "evidence.csv"
    n = write_evidence(evidence_rows("tomato", tpl), out)
    assert n > 100
    with open(out, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == n
    assert {r["relation"] for r in rows} <= {"equal", "descendant", "alias", "ancestor"}
    assert any(r["template_path"] == "leaves.appearance.phyllochron" and r["relation"] == "equal" for r in rows)


def test_evidence_sorted_by_class_then_confidence(crops_dir: Path):
    tpl = load_yaml(crops_dir / "tomato" / "tomato.yaml")
    rows = [r for r in evidence_rows("tomato", tpl, include_ancestors=False) if r["template_path"] == "leaves.appearance.phyllochron"]
    rank = {"equal": 0, "descendant": 1, "alias": 2, "ancestor": 3}
    keys = [(rank[r["relation"]], r["source_class"], r["table_confidence"]) for r in rows]
    assert keys == sorted(keys)


def test_evidence_for_every_crop(crops_dir: Path, tmp_path: Path):
    for crop in ("tomato", "potato", "maize"):
        tpl = load_yaml(crops_dir / crop / f"{crop}.yaml")
        assert write_evidence(evidence_rows(crop, tpl), tmp_path / f"{crop}.csv") > 100


def test_no_ancestor_option(crops_dir: Path):
    tpl = load_yaml(crops_dir / "potato" / "potato.yaml")
    rows = list(evidence_rows("potato", tpl, include_ancestors=False))
    assert rows and all(r["relation"] != "ancestor" for r in rows)
