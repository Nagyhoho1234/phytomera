"""Generate ``data/schema/crop_template.schema.json`` from ``units.yaml`` and ``vocabulary.yaml``.

The schema is JSON Schema draft-07 (ADR-07). Keeping it generated guarantees that the unit lists, the
position-rule regex and the enums stay identical to the shared YAML tables.

Usage: ``python -m cropsim_tools.schemagen [--check]``
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .common import data_dir, ensure_utf8_stdio, load_yaml

SCHEMA_VERSION = "0.3"

# Field name -> physical dimension. Applied by the checkers to every record found under a key of
# that name (also inside variant sub-records). Dimensions are those of units.yaml.
FIELD_DIMENSIONS: dict[str, str] = {
    # length
    "length": "length", "max_length": "length", "height": "length", "planting_depth": "length",
    "max_depth": "length", "lateral_spread": "length", "radius": "length", "lateral_spacing": "length",
    "internode_length": "length", "mean_internode_length": "length", "diameter": "length",
    "length_range": "length", "size": "length", "crown_depth": "length", "depth": "length",
    "stolon_length": "length", "tuber_depth_fraction_of_planting_depth": "ratio",
    # time
    "duration": "time", "emergence_time": "time", "cycle_length": "time", "interval": "time",
    "days_per_truss": "time", "fruit_growth_period": "time", "r6_after_r1": "time", "lifespan": "time",
    # thermal time
    "phyllochron": "thermal_time", "phyllochron_phase1": "thermal_time", "phyllochron_phase2": "thermal_time",
    "emergence_thermal_time": "thermal_time", "r1": "thermal_time", "r6": "thermal_time",
    "milestone": "thermal_time", "tt_to_r1": "thermal_time", "tt_to_r6": "thermal_time",
    "front_velocity_period_end": "thermal_time",
    # temperature
    "base": "temperature", "base_temp": "temperature", "optimum": "temperature", "ceiling": "temperature",
    "temperature": "temperature", "base_temp_se": "temperature",
    # count
    "phytomer_count": "count", "count": "count", "axes_per_propagule": "count", "leaflet_count": "count",
    "flowers_per_inflorescence": "count", "number_per_plant": "count", "kernels_per_row": "count",
    "kernel_rows": "count", "branch_number": "count", "whorls": "count", "lateral_pairs": "count",
    "shoot_borne_total": "count", "leaves_above_ear": "count", "leaves_before_first_truss": "count",
    "leaves_per_truss": "count", "ear_shoots_started": "count", "ear_shoots_developing": "count", "stolons_per_stem": "count",
    "apical_branches_per_stem": "count", "basal_branches_per_plant": "count", "truss_limit": "count",
    "switch_leaf": "count", "kernels_per_ear": "count", "main_stems": "count",
    # angle
    "divergence_deg": "angle", "insertion_angle": "angle", "divergence": "angle", "angle": "angle",
    # rate
    "rate": "rate", "leaf_initiation_rate": "rate", "truss_rate": "rate", "leaf_appearance_rate": "rate",
    "elongation_rate": "length_per_time", "root_front_velocity": "length_per_time",
    "root_front_velocity_phase1": "length_per_time", "root_front_velocity_phase2": "length_per_time",
    "sprout_elongation": "length_per_thermal_time",
    # density / mass / area
    "tissue_density": "density", "dry_matter_fraction": "mass_fraction", "specific_leaf_area": "area_per_mass",
    "total_length": "length_density", "leaf_area": "area",
    # model version 2 leaf-area-by-rank profile parameters that are ranks (counts), not areas (E4)
    "leaf_area_rank_peak_position": "count", "leaf_area_rank_width": "count", "leaf_area_rank_linear_until": "count",
}


def _unit_enums(units: dict[str, Any]) -> tuple[list[str], dict[str, list[str]]]:
    symbols = list(units["units"].keys())
    by_dim: dict[str, list[str]] = {}
    for sym, u in units["units"].items():
        by_dim.setdefault(u["dimension"], []).append(sym)
    return symbols, by_dim


def build_schema() -> dict[str, Any]:
    units = load_yaml(data_dir() / "schema" / "units.yaml")
    vocab = load_yaml(data_dir() / "schema" / "vocabulary.yaml")
    en = vocab["enums"]
    unit_symbols, units_by_dim = _unit_enums(units)
    rule_re = vocab["position_rule"]["regex"]["rule"]
    position_re = f"^{rule_re}( and {rule_re})*$"
    id_re = "^" + vocab["position_rule"]["regex"]["id"] + "$"
    conf_flags = list(vocab["conf"].keys())

    ref = lambda name: {"$ref": f"#/$defs/{name}"}  # noqa: E731

    record_props: dict[str, Any] = {
        "v": {},
        "unit": {"type": "string", "enum": unit_symbols},
        "min": {"type": "number"},
        "max": {"type": "number"},
        "dist": ref("dist"),
        "src": {"type": "array", "items": {"type": "string", "minLength": 1}},
        "rows": {"type": "array", "items": {"type": "string", "pattern": r"^[A-Za-z0-9]+(-[A-Za-z0-9]+)*:p[0-9]+(-[0-9]+)?$"}},
        "conf": {"type": "string", "enum": conf_flags},
        "note": {"type": "string"},
    }

    defs: dict[str, Any] = {
        "dist": {
            "type": "object",
            "required": ["type"],
            "properties": {
                "type": {"enum": vocab["dist_types"]},
                "sd": {"type": "number"}, "sdlog": {"type": "number"},
                "p": {"type": "array", "items": {"type": "number"}},
                "values": {"type": "array"},
            },
            "additionalProperties": False,
        },
        "labels": {
            "type": "object",
            "required": ["en"],
            "properties": {"en": {"type": "string", "minLength": 1}, "hu": {"type": "string", "minLength": 1}},
            "additionalProperties": False,
        },
        "id": {"type": "string", "pattern": id_re},
        # A value record (design 4.3). Nested keys are qualifier records and inherit evidence.
        "record": {
            "type": "object",
            "required": ["v", "conf"],
            "properties": record_props,
            "additionalProperties": ref("qualifier"),
        },
        "qualifier": {
            "type": "object",
            "required": ["v"],
            "properties": record_props,
            "additionalProperties": ref("qualifier"),
        },
        "position_record": {
            "type": "object",
            "required": ["v", "conf"],
            "properties": {
                **record_props,
                "v": {"anyOf": [
                    {"type": "string", "pattern": position_re},
                    {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": position_re}},
                    {"type": "null"},
                ]},
            },
            "additionalProperties": ref("qualifier"),
        },
        # Generic tree: records and containers of records. Plain keys allowed in containers: id, label.
        "node": {"oneOf": [ref("record"), ref("container"), ref("node_list")]},
        "node_list": {"type": "array", "items": ref("node")},
        "container": {
            "type": "object",
            "not": {"anyOf": [{"required": ["conf"]}, {"required": ["v"]}]},
            "properties": {"id": {"type": "string"}, "label": ref("labels")},
            "additionalProperties": ref("node"),
        },
        "element": {
            "type": "object",
            "required": ["id"],
            "not": {"anyOf": [{"required": ["conf"]}, {"required": ["v"]}]},
            "properties": {"id": ref("id"), "label": ref("labels")},
            "additionalProperties": ref("node"),
        },
        "source": {
            "type": "object",
            "required": ["citation", "status", "class"],
            "properties": {
                "citation": {"type": "string", "minLength": 3},
                "doi": {"type": ["string", "null"]},
                "url": {"type": "string"},
                "map": {"type": ["array", "null"], "items": {"type": "string"}},
                "map_candidate": {"type": ["array", "null"], "items": {"type": "string"}},
                "class": {"enum": en["source_class"]},
                "status": {"enum": en["source_status"]},
                "year": {"type": ["integer", "null"]},
                "note": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "override_map": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": ref("override_record"),
        },
        "override_record": ref("record"),
        "scenario_value": {
            "type": "object",
            "required": ["id", "label"],
            "properties": {
                "id": ref("id"),
                "label": ref("labels"),
                "overrides": ref("override_map"),
                "paramset": ref("id"),
                "note": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "scenario_option": {
            "type": "object",
            "required": ["id", "label", "kind", "default"],
            "properties": {
                "id": ref("id"),
                "label": ref("labels"),
                "kind": {"enum": en["option_kind"]},
                "default": {"type": ["string", "integer", "boolean", "null"]},
                "values": {"type": "array", "minItems": 1, "items": ref("scenario_value")},
                "range": {"type": "object", "properties": {"min": {"type": "integer"}, "max": {"type": "integer"}},
                          "additionalProperties": False},
                "overrides_path": {"type": "string"},
                "default_conf": {"enum": conf_flags},
                "note": {"type": "string"},
            },
            "additionalProperties": False,
        },
        "management_event": {
            "type": "object",
            "required": ["id", "label", "kind", "enabled"],
            "properties": {
                "id": ref("id"),
                "label": ref("labels"),
                "kind": {"enum": en["management_event_kind"]},
                "enabled": ref("record"),
                "trigger": ref("node"),
                "target": ref("node"),
            },
            "additionalProperties": False,
        },
        "model_variant": {
            "type": "object",
            "required": ["id", "name", "status", "derived_file"],
            "properties": {
                "id": {"enum": en["variant_id"]},
                "name": {"enum": list(en["variant_name"].values())},
                "status": {"enum": en["variant_status"]},
                "recommended": {"type": "boolean"},
                "derived_file": {"type": "string"},
                "fractal_modes": {"type": "array", "items": {"enum": en["fractal_mode"]}},
                "note": ref("record"),
            },
            "additionalProperties": False,
        },
        "clock": {
            "type": "object",
            "required": ["id", "process", "form", "role", "parameters"],
            "properties": {
                "id": ref("id"),
                "process": {"type": "string", "minLength": 1},
                "form": {"enum": en["clock_form"]},
                "role": {"enum": ["default", "alt"]},
                "label": ref("labels"),
                "parameters": ref("container"),
                "note": ref("record"),
            },
            "additionalProperties": False,
        },
        "validation_range": {
            "type": "object",
            "required": ["id", "metric", "range"],
            "properties": {
                "id": ref("id"),
                "metric": {"type": "string", "minLength": 1},
                "label": ref("labels"),
                "range": ref("record"),
            },
            "additionalProperties": False,
        },
        "stage": {
            "type": "object",
            "required": ["id", "bbch", "label"],
            "properties": {
                "id": ref("id"),
                "bbch": {"type": "string", "minLength": 1},
                "label": ref("labels"),
                "scale": {"type": "string"},
            },
            "additionalProperties": ref("node"),
        },
        "optics_entry": {
            "type": "object",
            "required": ["reflectance"],
            "properties": {
                "reflectance": {
                    "type": "object",
                    "required": [str(w) for w in en["wavelength_nm"]],
                    "properties": {str(w): ref("record") for w in en["wavelength_nm"]},
                    "additionalProperties": False,
                },
                "transmittance": ref("node"),
            },
            "additionalProperties": False,
        },
        "paramset": {
            "type": "object",
            "required": ["schema_version", "paramset", "label", "maps", "overrides"],
            "properties": {
                "schema_version": {"const": SCHEMA_VERSION},
                "paramset": {
                    "type": "object",
                    "required": ["id", "crop", "status"],
                    "properties": {"id": ref("id"), "crop": ref("id"), "status": {"enum": ["stub", "filled"]},
                                   "note": {"type": "string"}},
                    "additionalProperties": False,
                },
                "label": ref("labels"),
                "maps": {"type": "array", "items": {"type": "string"}},
                "overrides": {"type": "object", "additionalProperties": ref("override_record")},
            },
            "additionalProperties": False,
        },
    }

    list_of = lambda d: {"type": "array", "minItems": 1, "items": ref(d)}  # noqa: E731

    props: dict[str, Any] = {
        "schema_version": {"const": SCHEMA_VERSION},
        "crop": {
            "type": "object",
            "required": ["id", "label", "scientific_name", "family", "clade", "photosynthesis"],
            "properties": {"id": ref("id"), "label": ref("labels")},
            "additionalProperties": ref("node"),
        },
        "variant": ref("container"),
        "scenario": ref("container"),
        "propagule": ref("container"),
        "axes": {
            "type": "array", "minItems": 1,
            "items": {
                "allOf": [ref("element"), {"properties": {"arises_from": ref("position_record")}}],
            },
        },
        "leaves": ref("container"),
        "roots": {
            "type": "object",
            "not": {"anyOf": [{"required": ["conf"]}, {"required": ["v"]}]},
            "properties": {
                "classes": {"type": "array", "items": {
                    "allOf": [ref("element"), {"properties": {"origin": ref("position_record")}}]}},
            },
            "additionalProperties": ref("node"),
        },
        "storage_organs": {"type": "array", "items": {
            "allOf": [ref("element"), {"properties": {"borne_on": ref("position_record")}}]}},
        "inflorescences": {"type": "array", "minItems": 1, "items": {
            "allOf": [ref("element"), {"required": ["position"], "properties": {"position": ref("position_record")}}]}},
        "fruits_seeds": {"type": "array", "items": ref("element")},
        "yield": {
            "type": "object",
            "required": ["organ", "location", "requires_pollination"],
            "properties": {
                "organ": ref("record"),
                "botanical_nature": ref("record"),
                "location": {
                    "type": "object",
                    "required": ["above_ground", "borne_on", "position"],
                    "properties": {
                        "above_ground": ref("record"),
                        "borne_on": ref("record"),
                        "position": ref("position_record"),
                    },
                    "additionalProperties": ref("node"),
                },
                "requires_pollination": ref("record"),
                "inflorescence": ref("record"),
            },
            "additionalProperties": ref("node"),
        },
        "phenology": {
            "type": "object",
            "required": ["master_scale"],
            "properties": {
                "master_scale": ref("record"),
                "stages": {"type": "array", "items": ref("stage")},
                "triggers": {"type": "array", "items": ref("element")},
            },
            "additionalProperties": ref("node"),
        },
        "clocks": list_of("clock"),
        "biomass": ref("container"),
        "optics": {
            "type": "object",
            "required": ["organ_classes"],
            "properties": {"organ_classes": {"type": "object", "minProperties": 1, "additionalProperties": ref("optics_entry")}},
            "additionalProperties": False,
        },
        "physiology": ref("container"),
        "stress_response": ref("container"),
        "management_events": {"type": "array", "items": ref("management_event")},
        "scenario_options": list_of("scenario_option"),
        "paramsets": {"type": "array", "items": ref("id")},
        "model_variants": {"type": "array", "minItems": 3, "items": ref("model_variant")},
        "validation_ranges": {"type": "array", "items": ref("validation_range")},
        "fractal_descriptors_expected": ref("container"),
        "render_hints": ref("container"),
        "open_questions": {"type": "array", "items": {"type": "string"}},
        "sources": {"type": "array", "items": {"type": "string"}, "uniqueItems": True},
    }

    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": "https://cropsim.invalid/schema/crop_template.schema.json",
        "title": "Crop template (schema v" + SCHEMA_VERSION + ")",
        "description": "Generated by cropsim_tools.schemagen from units.yaml and vocabulary.yaml. Do not edit by hand.",
        "type": "object",
        "required": ["schema_version", "crop", "variant", "propagule", "axes", "leaves", "inflorescences", "yield",
                     "phenology", "clocks", "scenario_options", "model_variants", "validation_ranges", "sources"],
        "properties": props,
        "additionalProperties": False,
        "x-field-dimensions": dict(sorted(FIELD_DIMENSIONS.items())),
        "x-dimension-units": {k: sorted(v) for k, v in sorted(units_by_dim.items())},
        "$defs": defs,
    }


def dumps(schema: dict[str, Any]) -> str:
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def schema_path() -> Path:
    return data_dir() / "schema" / "crop_template.schema.json"


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(prog="cropsim_tools.schemagen")
    ap.add_argument("--check", action="store_true", help="fail if the committed schema differs")
    args = ap.parse_args(argv)
    text = dumps(build_schema())
    path = schema_path()
    if args.check:
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        if current.replace("\r\n", "\n") != text:
            print(f"{path} is out of date; run python -m cropsim_tools.schemagen", file=sys.stderr)
            return 1
        return 0
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
