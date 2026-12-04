"""Crop template and paramset checker (WP-02, design 4.3 "Python side").

Checks: JSON Schema draft-07, record flag rules, unit and dimension rules, source-id resolution,
position-rule grammar and references, cross-field rules (yield location, pollination), scenario-option
and paramset override paths, clock parameters. Semantic validation of the effective template stays with
``cropsim validate`` (ADR-12); this checker is the schema-level gate.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator
from jsonschema.exceptions import best_match

from .. import units as units_mod
from ..common import data_dir, load_yaml, load_yaml_text
from .position import PositionError, parse_position

RESERVED = frozenset({"v", "unit", "min", "max", "dist", "src", "rows", "conf", "note"})
CONF_FLAGS = ("M", "L", "E", "?", "D")
POSITION_FIELDS = {
    "axes": "arises_from",
    "storage_organs": "borne_on",
    "inflorescences": "position",
}
UNDERGROUND_ROLES = {"stolon", "rhizome"}
ROW_RE = re.compile(r"^(?P<id>[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*):p(?P<page>[0-9]+)(?:-(?P<page2>[0-9]+))?$")
PATH_TOKEN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\[([A-Za-z0-9_]+)\])?")


# --------------------------------------------------------------------------------------------------
# Report types
# --------------------------------------------------------------------------------------------------
@dataclass
class Diagnostic:
    severity: str  # "error" | "warning"
    code: str
    path: str  # JSON pointer into the file
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "code": self.code, "path": self.path, "message": self.message}


@dataclass
class FileReport:
    file: str
    kind: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "error"]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, code: str, path: str, message: str) -> None:
        self.diagnostics.append(Diagnostic("error", code, path, message))

    def warn(self, code: str, path: str, message: str) -> None:
        self.diagnostics.append(Diagnostic("warning", code, path, message))

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "kind": self.kind,
            "ok": self.ok,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "stats": self.stats,
        }


def pointer(*parts: Any) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


# --------------------------------------------------------------------------------------------------
# Shared resources
# --------------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def load_schema() -> dict[str, Any]:
    return json.loads((data_dir() / "schema" / "crop_template.schema.json").read_text(encoding="utf-8"))


def _validator(root: str | None) -> Draft7Validator:
    schema = load_schema()
    if root is None:
        return Draft7Validator(schema)
    wrapper = {"$schema": schema["$schema"], "allOf": [{"$ref": f"#/$defs/{root}"}], "$defs": schema["$defs"]}
    return Draft7Validator(wrapper)


def load_registry(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    p = Path(path) if path else data_dir() / "sources" / "sources.yaml"
    raw = load_yaml(p)
    return dict(raw.get("sources", {}))


@lru_cache(maxsize=1)
def field_dimensions() -> dict[str, str]:
    return dict(load_schema()["x-field-dimensions"])


def dimension_for_key(name: str) -> str | None:
    """Dimension of a field by name: exact match, else the longest table key that is a ``key_`` prefix."""
    table = field_dimensions()
    if name in table:
        return table[name]
    best = None
    for k in table:
        if name.startswith(k + "_") and (best is None or len(k) > len(best)):
            best = k
    return table[best] if best else None


# --------------------------------------------------------------------------------------------------
# Record walking
# --------------------------------------------------------------------------------------------------
@dataclass
class Rec:
    ptr: str
    dotted: str
    key: str
    data: dict[str, Any]
    qualifier: bool
    key_chain: tuple[str, ...]  # dict keys from the root down to this record (list ids excluded)


def is_record(d: Any) -> bool:
    return isinstance(d, dict) and ("conf" in d or "v" in d)


def iter_records(node: Any, ptr: str = "", dotted: str = "", chain: tuple[str, ...] = (), key: str = "",
                 qualifier: bool = False) -> Iterator[Rec]:
    if isinstance(node, dict):
        if is_record(node):
            yield Rec(ptr, dotted, key, node, qualifier, chain)
            for k, v in node.items():
                if k not in RESERVED and isinstance(v, dict):
                    yield from iter_records(v, ptr + pointer(k), dotted + "." + k, chain + (k,), k, True)
            return
        for k, v in node.items():
            if k in ("id", "label"):
                continue
            sub = dotted + "." + k if dotted else k
            if isinstance(v, dict):
                yield from iter_records(v, ptr + pointer(k), sub, chain + (k,), k, qualifier)
            elif isinstance(v, list):
                for i, el in enumerate(v):
                    if not isinstance(el, dict):
                        continue
                    ident = el.get("id")
                    ename = f"{sub}.{ident}" if isinstance(ident, str) else f"{sub}[{i}]"
                    yield from iter_records(el, ptr + pointer(k, i), ename, chain + (k,), k, qualifier)


def resolve_path(root: Any, path: str) -> Any:
    """Resolve a template path such as ``axes[primary_shoot].phytomer_count``; raises KeyError."""
    node = root
    for part in path.split("."):
        m = PATH_TOKEN.fullmatch(part)
        if not m:
            raise KeyError(f"bad path segment {part!r}")
        name, ident = m.group(1), m.group(2)
        if not isinstance(node, dict) or name not in node:
            raise KeyError(f"no field {name!r}")
        node = node[name]
        if ident is not None:
            if not isinstance(node, list):
                raise KeyError(f"{name!r} is not a list")
            for el in node:
                if isinstance(el, dict) and el.get("id") == ident:
                    node = el
                    break
            else:
                raise KeyError(f"no element with id {ident!r} in {name!r}")
    return node


def dotted_for_evidence(path: str) -> str:
    """``axes[main_stem].phytomer_count`` -> ``axes.main_stem.phytomer_count`` (PARAMETER_TABLE style)."""
    return re.sub(r"\[([A-Za-z0-9_]+)\]", r".\1", path)


# --------------------------------------------------------------------------------------------------
# Record rules
# --------------------------------------------------------------------------------------------------
def _dimension_of_record(rec: Rec) -> tuple[str | None, str | None]:
    for k in reversed(rec.key_chain):
        d = dimension_for_key(k)
        if d:
            return d, k
    return None, None


def check_record(rec: Rec, report: FileReport, registry: dict[str, dict[str, Any]], used_sources: set[str]) -> None:
    d, ptr = rec.data, rec.ptr
    conf = d.get("conf")
    if conf is None:
        if not rec.qualifier:
            report.error("RECORD_CONF", ptr, f"record without 'conf' flag (has 'v'): expected one of {', '.join(CONF_FLAGS)}")
    elif conf not in CONF_FLAGS:
        report.error("BAD_FLAG", ptr + "/conf", f"conf {conf!r} is not a valid evidence flag (allowed: {', '.join(CONF_FLAGS)})")
    src = d.get("src")
    if conf in ("M", "L"):
        if not src:
            report.error(f"{conf}_NO_SRC", ptr, f"conf {conf} record needs a non-empty 'src' naming a source id")
    if conf == "?" and d.get("v") is not None:
        report.warn("UNKNOWN_NONNULL", ptr + "/v", "conf '?' (gap) with a non-null value")
    # An explicitly inapplicable lifecycle event is a design choice, not a missing parameter.
    lifecycle_null = conf == "D" and rec.dotted in (
        "phenology.lifecycle.physiological_maturity_day", "phenology.lifecycle.shoot_cessation_day"
    )
    if conf in ("M", "L", "E", "D") and "v" in d and d["v"] is None and not lifecycle_null:
        report.error("NULL_VALUE", ptr + "/v", f"conf {conf} record has a null value (null is only allowed with conf '?')")
    if "v" not in d and not rec.qualifier:
        report.error("RECORD_V", ptr, "record without 'v'")
    if isinstance(src, list):
        for s in src:
            used_sources.add(s)
            if s not in registry:
                report.error("UNKNOWN_SOURCE", ptr + "/src", f"source id {s!r} is not in sources.yaml")
        if conf == "M" and src and not any(registry.get(s, {}).get("status") == "mapped" for s in src):
            report.error("M_SRC_NOT_MAPPED", ptr + "/src", "conf M needs at least one source with status 'mapped' (a map id)")
    rows = d.get("rows")
    if isinstance(rows, list):
        for r in rows:
            m = ROW_RE.match(r) if isinstance(r, str) else None
            if not m:
                report.error("BAD_ROW", ptr + "/rows", f"row pointer {r!r} must look like 'source_id:pN'")
            elif isinstance(src, list) and m.group("id") not in src:
                report.warn("ROW_SRC_MISMATCH", ptr + "/rows", f"row pointer {r!r} names a source that is not in src")
    unit = d.get("unit")
    if unit is not None:
        if not isinstance(unit, str) or units_mod.canonical_symbol(unit) is None:
            report.error("UNKNOWN_UNIT", ptr + "/unit", f"unit {unit!r} is not in units.yaml")
        else:
            dim, via = _dimension_of_record(rec)
            actual = units_mod.dimension_of(unit)
            if dim and actual != dim:
                report.error("UNIT_DIMENSION", ptr + "/unit",
                             f"unit {unit!r} has dimension {actual}, but field {via!r} expects {dim}")
    lo, hi, v = d.get("min"), d.get("max"), d.get("v")
    if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and lo > hi:
        report.error("RANGE", ptr, f"min {lo} is greater than max {hi}")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if isinstance(lo, (int, float)) and v < lo or isinstance(hi, (int, float)) and v > hi:
            report.warn("VALUE_OUTSIDE_RANGE", ptr + "/v", f"v {v} lies outside [{lo}, {hi}]")
    dist = d.get("dist")
    if isinstance(dist, dict):
        if dist.get("type") == "normal" and "sd" not in dist:
            report.error("DIST", ptr + "/dist", "dist normal needs 'sd'")
        if dist.get("type") == "lognormal" and "sdlog" not in dist:
            report.error("DIST", ptr + "/dist", "dist lognormal needs 'sdlog'")


# --------------------------------------------------------------------------------------------------
# Position rules and cross-field rules
# --------------------------------------------------------------------------------------------------
def _ids(data: dict[str, Any], block: str) -> set[str]:
    return {e["id"] for e in data.get(block, []) if isinstance(e, dict) and isinstance(e.get("id"), str)}


def _root_class_ids(data: dict[str, Any]) -> set[str]:
    roots = data.get("roots", {})
    classes = roots.get("classes", []) if isinstance(roots, dict) else []
    return {e["id"] for e in classes if isinstance(e, dict) and isinstance(e.get("id"), str)}


def _check_position(value: Any, ptr: str, report: FileReport, axes: set[str], on_ids: set[str]) -> None:
    if value is None:
        return
    try:
        rules = parse_position(value)
    except PositionError as e:
        report.error(e.code, ptr + "/v", str(e))
        return
    for r in rules:
        if r.kind == "adventitious":
            if r.axis not in on_ids:
                report.error("POSITION_AXIS", ptr + "/v", f"adventitious(...) refers to unknown axis or root class {r.axis!r}")
        elif r.axis and r.axis != "propagule" and r.axis not in axes:
            report.error("POSITION_AXIS", ptr + "/v", f"position rule refers to unknown axis {r.axis!r}")


def check_positions(data: dict[str, Any], report: FileReport) -> None:
    axes = _ids(data, "axes")
    on_ids = axes | _root_class_ids(data) | _ids(data, "storage_organs")
    for block, fld in POSITION_FIELDS.items():
        for i, el in enumerate(data.get(block, []) or []):
            if isinstance(el, dict) and isinstance(el.get(fld), dict):
                _check_position(el[fld].get("v"), pointer(block, i, fld), report, axes, on_ids)
    roots = data.get("roots")
    if isinstance(roots, dict):
        for i, el in enumerate(roots.get("classes", []) or []):
            if isinstance(el, dict) and isinstance(el.get("origin"), dict):
                _check_position(el["origin"].get("v"), pointer("roots", "classes", i, "origin"), report, axes, on_ids)
    loc = (data.get("yield") or {}).get("location") if isinstance(data.get("yield"), dict) else None
    if isinstance(loc, dict) and isinstance(loc.get("position"), dict):
        _check_position(loc["position"].get("v"), pointer("yield", "location", "position"), report, axes, on_ids)


def _val(d: Any) -> Any:
    return d.get("v") if isinstance(d, dict) else None


def check_cross_fields(data: dict[str, Any], report: FileReport) -> None:
    axes = {e["id"]: e for e in data.get("axes", []) if isinstance(e, dict) and "id" in e}
    infl = _ids(data, "inflorescences")
    roots = _root_class_ids(data)
    storage = _ids(data, "storage_organs")
    fruits = _ids(data, "fruits_seeds")
    # unique ids
    for block in ("axes", "inflorescences", "fruits_seeds", "storage_organs", "clocks", "scenario_options",
                  "management_events", "validation_ranges"):
        seen: set[str] = set()
        for i, el in enumerate(data.get(block, []) or []):
            if isinstance(el, dict) and isinstance(el.get("id"), str):
                if el["id"] in seen:
                    report.error("DUPLICATE_ID", pointer(block, i, "id"), f"duplicate id {el['id']!r} in {block}")
                seen.add(el["id"])
    y = data.get("yield")
    if isinstance(y, dict):
        loc = y.get("location", {}) if isinstance(y.get("location"), dict) else {}
        borne = _val(loc.get("borne_on"))
        known = set(axes) | infl | roots | storage | fruits
        if isinstance(borne, str) and borne not in known:
            report.error("BORNE_ON_UNKNOWN", pointer("yield", "location", "borne_on"), f"yield bearer {borne!r} is not a declared axis, root class, storage organ or inflorescence")
        if _val(loc.get("above_ground")) is False and isinstance(borne, str) and borne in known:
            axis = axes.get(borne)
            underground = (axis is not None and _val(axis.get("role")) in UNDERGROUND_ROLES) or borne in roots or borne in storage
            if not underground:
                report.error("YIELD_UNDERGROUND_BEARER", pointer("yield", "location", "borne_on"),
                             f"yield is below ground but its bearer {borne!r} is not an underground axis (stolon, rhizome) or root class")
        pollination = _val(y.get("requires_pollination"))
        ref = _val(y.get("inflorescence"))
        if pollination is True and not (isinstance(ref, str) and ref in infl):
            report.error("POLLINATION_NO_INFLORESCENCE", pointer("yield", "requires_pollination"),
                         "requires_pollination is true but yield.inflorescence does not reference a declared inflorescence")
        if isinstance(ref, str) and ref not in infl:
            report.error("INFLORESCENCE_UNKNOWN", pointer("yield", "inflorescence"), f"yield.inflorescence {ref!r} is not a declared inflorescence")
    for i, el in enumerate(data.get("fruits_seeds", []) or []):
        b = _val(el.get("borne_on")) if isinstance(el, dict) else None
        if isinstance(b, str) and b not in (set(axes) | infl | storage):
            report.error("BORNE_ON_UNKNOWN", pointer("fruits_seeds", i, "borne_on"), f"fruits_seeds bearer {b!r} is not declared")


def check_clocks(data: dict[str, Any], report: FileReport) -> None:
    need = {"linear": ["base"], "beta": ["base", "optimum", "ceiling"], "log_rate": [], "table": ["x", "y"]}
    by_process: dict[str, list[str]] = {}
    for i, c in enumerate(data.get("clocks", []) or []):
        if not isinstance(c, dict):
            continue
        params = c.get("parameters", {}) if isinstance(c.get("parameters"), dict) else {}
        form = c.get("form")
        for p in need.get(str(form), []):
            if p not in params:
                report.error("CLOCK_PARAM", pointer("clocks", i, "parameters"), f"clock {c.get('id')!r} of form {form} needs parameter {p!r}")
        if form == "log_rate" and not ({"a", "b"} <= set(params) or "factor_of_truss_rate" in params):
            report.error("CLOCK_PARAM", pointer("clocks", i, "parameters"), f"log_rate clock {c.get('id')!r} needs a and b, or factor_of_truss_rate")
        if form == "table":
            x, y = _val(params.get("x")), _val(params.get("y"))
            if not (isinstance(x, list) and isinstance(y, list) and len(x) == len(y) and len(x) >= 2):
                report.error("CLOCK_PARAM", pointer("clocks", i, "parameters"), f"table clock {c.get('id')!r} needs x and y lists of equal length >= 2")
        by_process.setdefault(str(c.get("process")), []).append(str(c.get("role")))
    for proc, roles in by_process.items():
        if roles.count("default") > 1:
            report.error("CLOCK_DEFAULT", pointer("clocks"), f"process {proc!r} has {roles.count('default')} default clocks (at most one)")
        elif roles.count("default") == 0:
            report.warn("CLOCK_DEFAULT", pointer("clocks"), f"process {proc!r} has no default clock (alternatives only)")


def check_labels(node: Any, ptr: str, report: FileReport) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "label" and isinstance(v, dict):
                if "en" not in v:
                    report.error("LABEL_EN", ptr + pointer(k), "label without 'en'")
                if "hu" not in v:
                    report.warn("LABEL_HU", ptr + pointer(k), "label without 'hu' (UI falls back to English)")
            else:
                check_labels(v, ptr + pointer(k), report)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            check_labels(v, ptr + pointer(i), report)


def check_options(data: dict[str, Any], report: FileReport, paramset_dir: Path | None) -> None:
    paramsets = set(data.get("paramsets", []) or [])
    for i, opt in enumerate(data.get("scenario_options", []) or []):
        if not isinstance(opt, dict):
            continue
        p = pointer("scenario_options", i)
        kind, default = opt.get("kind"), opt.get("default")
        values = opt.get("values", []) or []
        vids = [v.get("id") for v in values if isinstance(v, dict)]
        if len(vids) != len(set(vids)):
            report.error("DUPLICATE_ID", p + "/values", "duplicate value ids in option")
        if kind == "choice":
            if not values:
                report.error("OPTION_VALUES", p, "choice option needs values")
            if default not in vids:
                report.error("OPTION_DEFAULT", p + "/default", f"default {default!r} is not one of the option values {vids}")
        elif kind == "boolean" and not isinstance(default, bool):
            report.error("OPTION_DEFAULT", p + "/default", "boolean option needs a boolean default")
        elif kind == "integer":
            rng = opt.get("range")
            if not isinstance(default, int) or isinstance(default, bool):
                report.error("OPTION_DEFAULT", p + "/default", "integer option needs an integer default")
            elif isinstance(rng, dict) and not (rng.get("min", default) <= default <= rng.get("max", default)):
                report.error("OPTION_DEFAULT", p + "/default", "integer default lies outside the option range")
        if kind in ("boolean", "integer"):
            op = opt.get("overrides_path")
            if not op:
                report.error("OPTION_PATH", p, f"{kind} option needs overrides_path")
            else:
                try:
                    tgt = resolve_path(data, op)
                    if not is_record(tgt):
                        report.error("OVERRIDE_TARGET_NOT_RECORD", p + "/overrides_path", f"override target {op!r} is not a record")
                except KeyError as e:
                    report.error("OVERRIDE_PATH", p + "/overrides_path", f"override path {op!r} does not resolve: {e}")
        for j, val in enumerate(values):
            if not isinstance(val, dict):
                continue
            pv = pointer("scenario_options", i, "values", j)
            ps = val.get("paramset")
            if ps and ps != "generic" and ps not in paramsets:
                report.error("PARAMSET_UNKNOWN", pv + "/paramset", f"paramset {ps!r} is not listed in the template's paramsets index")
            for opath, orec in (val.get("overrides") or {}).items():
                po = pv + pointer("overrides", opath)
                try:
                    tgt = resolve_path(data, opath)
                except KeyError as e:
                    report.error("OVERRIDE_PATH", po, f"override path {opath!r} does not resolve: {e}")
                    continue
                _check_override(tgt, orec, opath, po, report)
            overrides = val.get("overrides") or {}
            if overrides and not any(d.path.startswith(pv) for d in report.errors):
                candidate = effective_overrides(data, overrides)
                semantic = FileReport(file=report.file, kind="scenario")
                check_lifecycle(candidate, semantic)
                check_simulation_clock(candidate, semantic)
                for diagnostic in semantic.diagnostics:
                    diagnostic.path = pv + diagnostic.path
                    report.diagnostics.append(diagnostic)
    if paramset_dir is not None:
        for name in paramsets:
            if not (paramset_dir / f"{name}.yaml").exists():
                report.error("PARAMSET_FILE", pointer("paramsets"), f"paramset {name!r} has no file {paramset_dir / (name + '.yaml')}")


def _check_override(target: Any, orec: Any, opath: str, po: str, report: FileReport) -> None:
    if not is_record(target):
        report.error("OVERRIDE_TARGET_NOT_RECORD", po, f"override target {opath!r} is not a record")
        return
    if not is_record(orec):
        report.error("OVERRIDE_RECORD", po, "an override must be a full record with conf (and src when conf is M or L)")
        return
    last = re.sub(r"\[[A-Za-z0-9_]+\]", "", opath.split(".")[-1])
    unit = orec.get("unit")
    dim = dimension_for_key(last)
    if dim and isinstance(unit, str) and units_mod.dimension_of(unit) not in (None, dim):
        report.error("UNIT_DIMENSION", po + "/unit", f"unit {unit!r} has dimension {units_mod.dimension_of(unit)}, but override target {last!r} expects {dim}")
    if last in ("arises_from", "origin", "borne_on", "position") and opath != "phenology.lifecycle.origin" and isinstance(orec.get("v"), (str, list)):
        try:
            parse_position(orec["v"])
        except PositionError as e:
            report.error(e.code, po + "/v", str(e))


def check_model_variants(data: dict[str, Any], report: FileReport) -> None:
    ids = {v.get("id") for v in data.get("model_variants", []) or [] if isinstance(v, dict)}
    for need in ("F", "B", "S"):
        if need not in ids:
            report.error("MODEL_VARIANT", pointer("model_variants"), f"model_variants must contain variant {need}")


def check_lifecycle(data: dict[str, Any], report: FileReport) -> None:
    """Validate managed season endpoints without turning harvest into organism death."""
    life = data.get("phenology", {}).get("lifecycle")
    if not isinstance(life, dict):
        return  # legacy transcription-only templates remain supported
    def val(key):
        return _val(life.get(key))
    for key in ("origin", "endpoint_kind", "emergence_day", "physiological_maturity_day",
                "first_harvest_day", "harvest_interval_day", "management_termination_day", "safety_max_days"):
        if key not in life:
            report.error("LIFECYCLE_REQUIRED", pointer("phenology", "lifecycle", key), "missing lifecycle record")
    if val("origin") not in ("sowing", "planting", "emergence", "transplanting"):
        report.error("LIFECYCLE_ORIGIN", "/phenology/lifecycle/origin", "declare the calendar day-zero event")
    endpoint = val("endpoint_kind")
    if endpoint not in ("physiological_maturity", "management"):
        report.error("LIFECYCLE_ENDPOINT", "/phenology/lifecycle/endpoint_kind", "endpoint must be physiological_maturity or management")
    numeric = {}
    for key in ("emergence_day", "physiological_maturity_day", "first_harvest_day", "harvest_interval_day",
                "shoot_cessation_day", "management_termination_day", "safety_max_days"):
        v = val(key)
        if v is None and key in ("physiological_maturity_day", "shoot_cessation_day"):
            continue
        zero_allowed = key in ("emergence_day", "harvest_interval_day")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (v == 0 and not zero_allowed):
            report.error("LIFECYCLE_DAY", pointer("phenology", "lifecycle", key), "expected a finite positive day (zero allowed for emergence or single harvest interval)")
        else:
            numeric[key] = v
        if key in life and life[key].get("unit") != "d":
            report.error("LIFECYCLE_UNIT", pointer("phenology", "lifecycle", key), "lifecycle day fields require unit d")
    maturity = numeric.get("physiological_maturity_day")
    management = numeric.get("management_termination_day")
    cap = numeric.get("safety_max_days")
    harvest = numeric.get("first_harvest_day")
    emergence = numeric.get("emergence_day")
    if endpoint == "physiological_maturity" and maturity is None:
        report.error("LIFECYCLE_MATURITY", "/phenology/lifecycle/physiological_maturity_day", "a maturity endpoint needs a positive crop-specific maturity date")
    if cap is not None and any(v >= cap for k, v in numeric.items() if k != "safety_max_days"):
        report.error("LIFECYCLE_SAFETY", "/phenology/lifecycle/safety_max_days", "safety guard must exceed every planned lifecycle event")
    if management is not None and harvest is not None and management < harvest:
        report.error("LIFECYCLE_HARVEST", "/phenology/lifecycle/management_termination_day", "reference harvest cannot start after management termination")
    if endpoint == "physiological_maturity" and management is not None and maturity is not None and management < maturity:
        report.error("LIFECYCLE_STOP", "/phenology/lifecycle/endpoint_kind", "management ends before maturity; select a management endpoint for this scenario")
    if emergence is not None and harvest is not None and harvest <= emergence:
        report.error("LIFECYCLE_ORDER", "/phenology/lifecycle/first_harvest_day", "first harvest must follow emergence")
    if val("harvest_ends_plant") is True:
        report.error("LIFECYCLE_DEATH", "/phenology/lifecycle/harvest_ends_plant", "harvest event must not imply organism death")


def check_simulation_clock(data: dict[str, Any], report: FileReport) -> None:
    """Prevent thermal coefficient/base mismatches in active compact model configurations."""
    sim = data.get("phenology", {}).get("simulation", {})
    for key, record in sim.items():
        if key.endswith("_dry_matter_fraction"):
            value = _val(record)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 1:
                report.error("SIMULATION_DRY_FRACTION", pointer("phenology", "simulation", key), "dry/fresh mass fraction must be finite and in (0,1]")
            if not isinstance(record, dict) or record.get("unit") != "g_per_g":
                report.error("SIMULATION_DRY_UNIT", pointer("phenology", "simulation", key), "dry/fresh mass conversion requires unit g_per_g")
    clock = _val(sim.get("leaf_clock"))
    expected = {"thermal_time_base4": 4, "potato_linear_base0": 0}
    if clock in expected and _val(sim.get("leaf_base_temp")) != expected[clock]:
        report.error("SIMULATION_THERMAL_BASE", "/phenology/simulation/leaf_base_temp", f"{clock} requires base {expected[clock]} degC")
    if clock in expected:
        ph = _val(sim.get("leaf_phyllochron"))
        if isinstance(ph, bool) or not isinstance(ph, (int, float)) or not math.isfinite(ph) or ph <= 0:
            report.error("SIMULATION_PHYLLOCHRON", "/phenology/simulation/leaf_phyllochron", "thermal clock requires a positive phyllochron")
    if clock == "maize_apsim_bilinear":
        appearance = data.get("leaves", {}).get("appearance", {})
        for key in ("phyllochron_phase1", "phyllochron_phase2"):
            if _val(appearance.get(key, {}).get("base_temp")) != 8:
                report.error("SIMULATION_THERMAL_BASE", pointer("leaves", "appearance", key), "maize APSIM bilinear coefficients require nominal base 8 degC, not the separate base-10 stage clock")
    supported = {"tomato_log_rate", "thermal_time_base4", "potato_linear_base0", "maize_apsim_bilinear", "fixed_daily_rate"}
    if clock is not None and clock not in supported:
        report.error("SIMULATION_CLOCK", "/phenology/simulation/leaf_clock", "unknown active leaf-clock response")


def effective_overrides(template: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Build a copy for semantic validation. Overrides replace complete provenance records."""
    effective = copy.deepcopy(template)
    for path, replacement in overrides.items():
        target = resolve_path(effective, path)
        if is_record(target) and is_record(replacement):
            target.clear()
            target.update(copy.deepcopy(replacement))
    return effective


# --------------------------------------------------------------------------------------------------
# Schema errors -> diagnostics
# --------------------------------------------------------------------------------------------------
def _flatten(err: Any) -> tuple[list[Any], str]:
    """Descend into anyOf/oneOf contexts to the most relevant error."""
    cur = err
    while cur.context:
        best = best_match(cur.context)
        if best is None:
            break
        cur = best
    return list(cur.absolute_path), cur.message


def schema_diagnostics(data: Any, report: FileReport, root: str | None, skip_prefixes: list[str]) -> None:
    validator = _validator(root)
    seen: set[tuple[str, str]] = set()
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        path_parts, msg = _flatten(err)
        ptr = pointer(*path_parts)
        if any(ptr.startswith(pfx) for pfx in skip_prefixes):
            continue
        if err.validator == "enum" and path_parts and path_parts[-1] == "unit":
            continue  # reported as UNKNOWN_UNIT
        if err.validator == "enum" and path_parts and path_parts[-1] == "conf":
            continue  # reported as BAD_FLAG
        msg = msg if len(msg) < 300 else msg[:297] + "..."
        key = (ptr, msg)
        if key in seen:
            continue
        seen.add(key)
        report.error("SCHEMA", ptr, msg)


# --------------------------------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------------------------------
def conf_stats(data: Any) -> dict[str, Any]:
    counts = {k: 0 for k in CONF_FLAGS}
    total = 0
    for rec in iter_records(data):
        if rec.qualifier:
            continue
        c = rec.data.get("conf")
        if c in counts:
            counts[c] += 1
            total += 1
    return {"records": total, "conf": counts}


def check_data(data: Any, *, kind: str = "template", file: str = "<memory>", registry: dict[str, dict[str, Any]] | None = None,
               template: dict[str, Any] | None = None, paramset_dir: Path | None = None) -> FileReport:
    report = FileReport(file=file, kind=kind)
    registry = registry if registry is not None else load_registry()
    if not isinstance(data, dict):
        report.error("TYPE", "", "top level must be a mapping")
        return report
    used: set[str] = set()
    used_v2_block: set[str] = set()
    skip: list[str] = []

    # record-level rules first: their messages are clearer than the schema's oneOf errors
    for rec in iter_records(data):
        # Model version 2 records (E4 re-baseline) are registered in sources.yaml, but are not added to the template's
        # `sources` list: that list is part of the version 1 template hash, which stays frozen for old runs.
        in_v2_block = rec.dotted.startswith("phenology.simulation_v2.")
        check_record(rec, report, registry, used_v2_block if in_v2_block else used)
    used_base = set(used)
    used |= used_v2_block

    if kind == "template":
        check_positions(data, report)
        for d in report.diagnostics:
            if d.code.startswith("POSITION_"):
                skip.append(d.path)
        check_cross_fields(data, report)
        check_clocks(data, report)
        check_lifecycle(data, report)
        check_simulation_clock(data, report)
        check_options(data, report, paramset_dir)
        check_model_variants(data, report)
        listed = data.get("sources")
        if isinstance(listed, list):
            for s in sorted(used_base - set(listed)):
                report.error("SOURCES_LIST", "/sources", f"source {s!r} is used but missing from the template's sources list")
            for s in sorted(set(listed) - used):
                report.warn("SOURCES_UNUSED", "/sources", f"source {s!r} is listed but not used")
        schema_diagnostics(data, report, None, skip)
    else:
        schema_diagnostics(data, report, "paramset", skip)
        for m in data.get("maps", []) or []:
            if m not in registry:
                report.error("UNKNOWN_SOURCE", "/maps", f"map id {m!r} is not in sources.yaml")
        if template is not None:
            for opath, orec in (data.get("overrides") or {}).items():
                po = pointer("overrides", opath)
                try:
                    tgt = resolve_path(template, opath)
                except KeyError as e:
                    report.error("OVERRIDE_PATH", po, f"override path {opath!r} does not resolve in the {data.get('paramset', {}).get('crop')} template: {e}")
                    continue
                _check_override(tgt, orec, opath, po, report)
            if not report.errors:
                effective = effective_overrides(template, data.get("overrides") or {})
                check_lifecycle(effective, report)
                check_simulation_clock(effective, report)
    check_labels(data, "", report)
    report.stats = conf_stats(data)
    report.stats["sources_used"] = sorted(used)
    return report


def check_file(path: str | Path, *, paramset: bool = False, registry: dict[str, dict[str, Any]] | None = None,
               template_path: str | Path | None = None) -> FileReport:
    p = Path(path)
    kind = "paramset" if paramset else "template"
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        r = FileReport(file=str(p), kind=kind)
        r.error("IO", "", f"cannot read file: {e}")
        return r
    try:
        data = load_yaml_text(text) if p.suffix.lower() in (".yaml", ".yml") else json.loads(text)
    except Exception as e:  # noqa: BLE001 - parse errors of any kind are reported
        r = FileReport(file=str(p), kind=kind)
        r.error("PARSE", "", f"cannot parse file: {e}")
        return r
    template = None
    paramset_dir = None
    if paramset:
        crop = (data.get("paramset") or {}).get("crop") if isinstance(data, dict) else None
        tp = Path(template_path) if template_path else (data_dir() / "crops" / str(crop) / f"{crop}.yaml")
        if tp.exists():
            template = load_yaml(tp)
    else:
        paramset_dir = p.parent / "paramsets"
    return check_data(data, kind=kind, file=str(p), registry=registry, template=template, paramset_dir=paramset_dir)
