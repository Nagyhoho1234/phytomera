"""PARAMETER_TABLE.csv access: lookup by ``template_field`` and evidence candidates for template records.

Columns of the table: source_id, crop, organ, parameter, symbol, value, value_min, value_max, units, conditions,
cultivar, page, table_or_figure, template_field, confidence, note, variant, source_citation, doi, source_class.
Table confidences: L = page read, L? = uncertain read, D = derived (design 4.3 maps them onto template flag M).
"""

from __future__ import annotations

import csv
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..common import literature_dir, load_yaml
from ..template.check import iter_records

CLASS_ORDER = {"A": 0, "B": 1, "C": 2}
CONF_ORDER = {"L": 0, "L?": 1, "D": 2}
RELATION_ORDER = {"equal": 0, "descendant": 1, "alias": 2, "ancestor": 3}
# Template blocks that the plan keeps under a different name in the table.
PATH_ALIASES: dict[str, tuple[str, ...]] = {"clocks": ("phenology.thermal_time",)}
EVIDENCE_COLUMNS = [
    "template_path", "record_conf", "record_v", "relation", "source_id", "source_class", "table_confidence",
    "page", "table_or_figure", "parameter", "value", "value_min", "value_max", "units", "conditions", "cultivar",
    "variant", "template_field", "doi", "source_citation", "note",
]


@dataclass(frozen=True)
class ParamRow:
    source_id: str
    crop: str
    template_field: str
    confidence: str
    source_class: str
    page: str
    data: dict[str, str]

    @property
    def sort_key(self) -> tuple[int, int, str, str]:
        return (CLASS_ORDER.get(self.source_class, 9), CONF_ORDER.get(self.confidence, 9), self.source_id, self.page)


def default_table_path() -> Path:
    return literature_dir() / "PARAMETER_TABLE.csv"


def default_table_paths() -> tuple[Path, ...]:
    primary = default_table_path()
    addon = literature_dir() / "addendum" / "PARAMETER_TABLE.csv"
    return tuple(path for path in (primary, addon) if path.is_file())


@lru_cache(maxsize=4)
def _load_cached(path: str, mtime_ns: int, size: int) -> tuple[ParamRow, ...]:
    rows: list[ParamRow] = []
    csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for rec in csv.DictReader(fh):
            rows.append(ParamRow(rec["source_id"], rec["crop"], (rec["template_field"] or "").strip(),
                                 rec["confidence"], rec["source_class"], rec["page"], rec))
    return tuple(rows)


def load(path: str | Path | None = None) -> tuple[ParamRow, ...]:
    """Default queries include core and addendum masters; explicit paths remain single-table."""
    targets = (Path(path),) if path is not None else default_table_paths()
    if not targets:
        raise FileNotFoundError(default_table_path())
    rows = []
    for target in targets:
        stamp = target.stat()
        rows.extend(_load_cached(str(target), stamp.st_mtime_ns, stamp.st_size))
    return tuple(rows)


def lookup(crop: str, field_prefix: str, *, path: str | Path | None = None, include_generic: bool = True) -> list[ParamRow]:
    """Rows whose ``template_field`` equals or extends ``field_prefix``, best evidence first."""
    out = [r for r in load(path)
           if (r.crop == crop or (include_generic and r.crop == "generic"))
           and (r.template_field == field_prefix or r.template_field.startswith(field_prefix + "."))]
    return sorted(out, key=lambda r: r.sort_key)


def _relation(record_path: str, field: str) -> str | None:
    if not field:
        return None
    if field == record_path:
        return "equal"
    if field.startswith(record_path + "."):
        return "descendant"
    head = record_path.split(".", 1)[0]
    for alias in PATH_ALIASES.get(head, ()):
        if field == alias or field.startswith(alias + "."):
            return "alias"
    if record_path.startswith(field + "."):
        return "ancestor"
    return None


def template_record_paths(template: dict) -> Iterator[tuple[str, dict]]:
    """Evidence paths (``axes.primary_shoot.phytomer_count``) of all non-qualifier records outside scenario options."""
    for rec in iter_records(template):
        if rec.qualifier or rec.dotted.startswith("scenario_options"):
            continue
        yield rec.dotted, rec.data


def evidence_rows(crop: str, template: dict, *, path: str | Path | None = None, include_ancestors: bool = True,
                  max_per_record: int = 25) -> Iterator[dict[str, str]]:
    rows = [r for r in load(path) if r.crop in (crop, "generic")]
    by_field: dict[str, list[ParamRow]] = {}
    for r in rows:
        by_field.setdefault(r.template_field, []).append(r)
    fields = sorted(by_field)
    for rpath, rec in template_record_paths(template):
        cands: list[tuple[int, tuple, ParamRow, str]] = []
        for f in fields:
            rel = _relation(rpath, f)
            if rel is None or (rel == "ancestor" and not include_ancestors):
                continue
            for r in by_field[f]:
                cands.append((RELATION_ORDER[rel], r.sort_key, r, rel))
        cands.sort(key=lambda t: (t[0], t[1]))
        for _, _, r, rel in cands[:max_per_record]:
            d = r.data
            yield {
                "template_path": rpath, "record_conf": str(rec.get("conf", "")), "record_v": str(rec.get("v", "")),
                "relation": rel, "source_id": r.source_id, "source_class": r.source_class, "table_confidence": r.confidence,
                "page": r.page, "table_or_figure": d.get("table_or_figure", ""), "parameter": d.get("parameter", ""),
                "value": d.get("value", ""), "value_min": d.get("value_min", ""), "value_max": d.get("value_max", ""),
                "units": d.get("units", ""), "conditions": d.get("conditions", ""), "cultivar": d.get("cultivar", ""),
                "variant": d.get("variant", ""), "template_field": r.template_field, "doi": d.get("doi", ""),
                "source_citation": d.get("source_citation", ""), "note": d.get("note", ""),
            }


def write_evidence(rows: Iterable[dict[str, str]], out: str | Path) -> int:
    p = Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=EVIDENCE_COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow(r)
            n += 1
    return n


def load_template(path: str | Path) -> dict:
    data = load_yaml(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: not a mapping")
    return data
