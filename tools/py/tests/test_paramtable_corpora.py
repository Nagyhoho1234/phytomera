"""Corpus discovery and live aggregate replacement, independent of external literature files."""
from cropsim_tools.paramtable import table

HEADER = "source_id,crop,template_field,confidence,source_class,page,value\n"


def write(path, source, bom=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(("\ufeff" if bom else "") + HEADER + f"{source},tomato,leaves.test,L,A,1,3\n", encoding="utf-8")


def test_default_combines_both_corpora_but_explicit_path_is_single(tmp_path, monkeypatch):
    core, addon = tmp_path / "PARAMETER_TABLE.csv", tmp_path / "addendum/PARAMETER_TABLE.csv"
    write(core, "tomato-test", bom=True)
    write(addon, "M01")
    monkeypatch.setattr(table, "literature_dir", lambda: tmp_path)
    assert {row.source_id for row in table.load()} == {"tomato-test", "M01"}
    assert [row.source_id for row in table.load(core)] == ["tomato-test"]
    assert len(table.lookup("tomato", "leaves")) == 2


def test_atomic_aggregate_replacement_invalidates_cached_rows(tmp_path):
    path, replacement = tmp_path / "master.csv", tmp_path / "next.csv"
    write(path, "old")
    assert table.load(path)[0].source_id == "old"
    write(replacement, "new-source")
    replacement.replace(path)
    assert table.load(path)[0].source_id == "new-source"


def test_addendum_only_installation_can_query_evidence(tmp_path, monkeypatch):
    write(tmp_path / "addendum/PARAMETER_TABLE.csv", "M02")
    monkeypatch.setattr(table, "literature_dir", lambda: tmp_path)
    assert [row.source_id for row in table.load()] == ["M02"]
