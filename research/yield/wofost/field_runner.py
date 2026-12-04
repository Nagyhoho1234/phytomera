"""Run WOFOST 7.2 cases through the cropsim CLI (profile yield-wofost-potato | yield-wofost-maize).

Specs are written to a scratch directory with absolute paths; parameter changes go through the spec's yield.overrides
(set_param in the C++ loader), so the engine and the YAML provenance stay untouched.  Windows error dialogs are
suppressed for the child process (SetErrorMode in the creation flags environment is not enough, so the CLI links
no_dialogs.hpp; here the child gets CREATE_NO_WINDOW and its stdout/stderr are captured and checked).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[3]
PARAMS = {"potato": ROOT / "data/params/yield/potato/wofost72_potato_701.yaml",
          "maize": ROOT / "data/params/yield/maize/wofost72_grain_maize_203.yaml"}
TEMPLATE = {"potato": ROOT / "data/crops/potato/potato.yaml", "maize": ROOT / "data/crops/maize/maize.yaml"}
GENERIC_SOIL = ROOT / "data/params/yield/wofost/soils/generic_medium_texture.yaml"
PROFILE = {"potato": "yield-wofost-potato", "maize": "yield-wofost-maize"}
CREATE_NO_WINDOW = 0x08000000


class RunError(RuntimeError):
    pass


def find_exe() -> pathlib.Path:
    cands = [os.environ.get("CROPSIM_EXE", ""), str(ROOT / "out/build/msvc/bin/Release/cropsim.exe"),
             "E:/cropsim/out/build/msvc/bin/Release/cropsim.exe"]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return pathlib.Path(c)
    raise FileNotFoundError("cropsim.exe not found; build the msvc preset (Release) or set CROPSIM_EXE")


_base_cache: dict[str, dict] = {}


def base_params(crop: str) -> dict:
    if crop not in _base_cache:
        text = "\n".join(l for l in PARAMS[crop].read_text(encoding="utf-8").splitlines() if not l.startswith("#"))
        _base_cache[crop] = yaml.safe_load(text)["params"]
    return _base_cache[crop]


def base_value(crop: str, key: str):
    return base_params(crop)[key]["v"]


def make_spec(case: dict, overrides: dict | None, crop_end: dict | None = None) -> dict:
    crop = case["crop"]
    soil = case.get("soil")
    y = {"model": "wofost72", "mode": case["mode"], "coupling": "standalone", "params": str(PARAMS[crop]),
         "soil": str(ROOT / soil) if soil else str(GENERIC_SOIL)}
    if crop == "potato":
        y["crop_start"] = {"date": case["plant_date"], "type": "sowing"}
        y["crop_end"] = crop_end or {"type": "harvest", "date": case["harvest_date"], "max_duration": 320}
    else:
        y["crop_start"] = {"date": case["emergence_date_assumed"], "type": "emergence"}
        y["crop_end"] = crop_end or {"type": "earliest", "date": case["last_env_date"], "max_duration": 260}
    if overrides:
        y["overrides"] = overrides
    return {"run_spec_version": 2, "template": str(TEMPLATE[crop]), "model_profile": {"id": PROFILE[crop], "version": 1},
            "daily_field_weather_file": str(ROOT / case["forcing"]), "yield": y}


def run_spec(spec: dict, scratch: pathlib.Path, tag: str, log_dir: pathlib.Path | None = None) -> dict:
    scratch.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    sp = scratch / f"{tag}_{h}.json"
    op = scratch / f"{tag}_{h}.out.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    p = subprocess.run([str(find_exe()), "run", str(sp), "--out", str(op)], capture_output=True, text=True, timeout=300,
                       creationflags=CREATE_NO_WINDOW)
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        with open(log_dir / "c6cal_runs.log", "a", encoding="utf-8") as fh:
            fh.write(f"{tag} exit={p.returncode} {p.stderr.strip()[:300]}\n")
    if p.returncode != 0 or not op.exists():
        raise RunError(f"{tag}: exit {p.returncode}: {(p.stderr or p.stdout).strip()[:400]}")
    out = json.loads(op.read_text(encoding="utf-8"))
    sp.unlink(missing_ok=True)
    op.unlink(missing_ok=True)
    return out


def run_case(case: dict, overrides: dict | None, scratch: pathlib.Path, log_dir=None, crop_end=None) -> dict:
    return run_spec(make_spec(case, overrides, crop_end), scratch, case["id"], log_dir)["summary"]
