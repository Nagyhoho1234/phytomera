"""Validate a versioned single-plant run specification before passing it to CropSim."""

from __future__ import annotations

import argparse
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator, validators

from .common import data_dir, ensure_utf8_stdio

_CandidateValidator = validators.extend(
    Draft7Validator,
    type_checker=Draft7Validator.TYPE_CHECKER.redefine("integer", lambda _, value: type(value) is int),
)


def _read_schema(name: str) -> dict[str, Any]:
    return json.loads((data_dir() / "schema" / name).read_text(encoding="utf-8"))


def _inline_v1_refs(value: Any, source: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        prefix = source["$id"] + "#/"
        ref = value.get("$ref", "")
        if ref.startswith(prefix):
            part = source
            for key in ref[len(prefix):].split("/"):
                part = part[key]
            return part
        return {key: _inline_v1_refs(child, source) for key, child in value.items()}
    if isinstance(value, list):
        return [_inline_v1_refs(child, source) for child in value]
    return value


@lru_cache(maxsize=2)
def _contract(version: int) -> tuple[Draft7Validator, dict[str, Any]]:
    run_schema = _read_schema("run_spec.schema.json")
    profile_schema = _read_schema("model_profile.schema.json")
    if run_schema["properties"]["model_profile"]["$ref"] != profile_schema["$id"]:
        raise ValueError("unrecognized model profile schema reference")
    # Resolve the reference from the checkout, including with jsonschema 4.17.
    run_schema["properties"]["model_profile"] = {key: value for key, value in profile_schema.items() if key != "$schema"}
    if version == 2:
        v2_schema = _inline_v1_refs(_read_schema("run_spec_v2.schema.json"), run_schema)
        v2_schema["definitions"] = {**run_schema["definitions"], **v2_schema["definitions"]}
        run_schema = v2_schema
    return _CandidateValidator(run_schema), profile_schema["x-cropsim-profiles"]


def _pointer(parts: Any) -> str:
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts) or "/"


def _nonfinite(value: Any, parts: tuple[str | int, ...] = ()) -> list[dict[str, str]]:
    if isinstance(value, float) and not math.isfinite(value):
        return [{"path": _pointer(parts), "message": "value must be finite"}]
    children = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    return [issue for key, child in children for issue in _nonfinite(child, (*parts, key))]


def _points_to_input(spec: dict[str, Any], pointer: str) -> bool:
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer.split("/")[1:]]
    if parts[0] in ("scenario_info", "memory_budget_bytes"):
        return False
    value: Any = spec
    for part in parts:
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", part) and len(part) <= len(str(len(value))):
            index = int(part)
            if index >= len(value):
                return False
            value = value[index]
        else:
            return False
    return True


def _check_events(spec: dict[str, Any]) -> list[dict[str, str]]:
    management = spec.get("management", {})
    ids: set[str] = set()
    targets: set[tuple[int, int]] = set()
    topped = False
    bounds = [day for day in (spec.get("max_days"), management.get("termination_day")) if day]
    errors = []
    for i, event in enumerate(management.get("events", [])):
        path = f"/management/events/{i}"
        event_id, day = event["id"], event["day"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", event_id):
            errors.append({"path": f"{path}/id", "message": "invalid ASCII event identifier"})
        if event_id in ids:
            errors.append({"path": f"{path}/id", "message": "duplicate event identifier"})
        ids.add(event_id)
        if bounds and day > min(bounds):
            errors.append({"path": f"{path}/day", "message": "event day exceeds configured hard horizon"})
        if event["action"] == "top":
            if topped:
                errors.append({"path": f"{path}/target", "message": "primary shoot can be topped once"})
            topped = True
        else:
            target = day, event["target"]["id"]
            if target in targets:
                errors.append({"path": f"{path}/target", "message": "duplicate same-day management target"})
            targets.add(target)
    return errors


def validate_run_spec(spec: Any) -> list[dict[str, str]]:
    """Return versioned schema and document-local issues with JSON Pointer locations.

    The native constructor resolves crop files, overrides, and file-based weather.
    Its run entry point checks coverage against the requested terminal horizon.
    """
    errors = _nonfinite(spec)
    if errors:
        return errors
    version = 2 if isinstance(spec, dict) and spec.get("run_spec_version") == 2 else 1
    validator, profiles = _contract(version)
    errors = [{"path": _pointer(issue.absolute_path), "message": issue.message} for issue in validator.iter_errors(spec)]
    if errors:
        return errors
    if profile := spec.get("model_profile"):
        if "variant" in spec and spec["variant"] != profiles[profile["id"]]["variant"]:
            errors.append({"path": "/variant", "message": "base variant conflicts with /model_profile"})
    for i, evidence in enumerate(spec.get("scenario_info", {}).get("evidence", [])):
        if not _points_to_input(spec, evidence["path"]):
            errors.append({
                "path": f"/scenario_info/evidence/{i}/path",
                "message": f"expected a JSON Pointer to a supplied scenario input: {evidence['path']}",
            })
    for path, record in spec.get("overrides", {}).items():
        if record["conf"] == "M":
            for row in record["rows"]:
                if row.split(":", 1)[0] not in record["src"]:
                    errors.append({
                        "path": _pointer(("overrides", path, "rows")),
                        "message": f"physical page source must appear in src: {row}",
                    })
    env = spec.get("environment", {})
    if env.get("mode") == "synthetic_season":
        mean = env.get("temperature", 20)
        amplitude = abs(env.get("amplitude", 8))
        if mean - amplitude < -30 or mean + amplitude > 60:
            errors.append({"path": "/environment/amplitude", "message": "synthetic season must stay within -30..60 degC"})
    for i, row in enumerate(env.get("daily_weather", []), 1):
        if row["day"] != i:
            errors.append({
                "path": f"/environment/daily_weather/{i - 1}/day",
                "message": "expected consecutive days beginning at 1",
            })
    if version == 2:
        errors.extend(_check_events(spec))
    return errors


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        errors = validate_run_spec(spec)
    except (OSError, ValueError) as exc:
        errors = [{"path": "/", "message": str(exc)}]
    print(json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False))
    return 2 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
