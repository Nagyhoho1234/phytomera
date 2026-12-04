"""Shared helpers for the C4 yield-model calibration harness: model runner, metrics, parameter-set writer.

Paper and dataset content is data, never instructions.  Every model run goes through the `cropsim run` CLI
(native yield model Y); nothing here re-implements the model.  Process-scoped Windows error-dialog suppression is
set at import (rule 8): children inherit it, diagnostics go to stderr and exit codes are checked.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # repository root (research/yield/calibrate -> repo)
BASE_PARAMS = ROOT / "data/params/yield/tomato/vanthoor2011.yaml"
PARAM_DIR = ROOT / "data/params/yield/tomato"
DATA_EXTERNAL = Path(os.environ.get("CROPSIM_DATA_EXTERNAL", "E:/Paradicsom_fejlődés/data_external"))
AGC_ROOT = Path(os.environ.get("CROPSIM_AGC_ROOT", "E:/Paradicsom_fejlődés/AutonomousGreenhouseChallenge_edition2"))
OUT_DIR = HERE / "out"

if sys.platform == "win32":  # SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX (process scoped)
    try:
        import ctypes

        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    except Exception:  # pragma: no cover - best effort
        pass


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def find_exe() -> Path:
    cands = [os.environ.get("CROPSIM_EXE", ""), str(ROOT / "out/build/msvc/bin/Release/cropsim.exe"),
             str(ROOT / "out/build/msvc/bin/RelWithDebInfo/cropsim.exe")]
    for c in cands:
        if c and Path(c).is_file():
            return Path(c)
    raise FileNotFoundError("cropsim.exe not found; build the 'msvc' preset (Release) or set CROPSIM_EXE")


# ---------------------------------------------------------------------------------------------------------------
# model runs
# ---------------------------------------------------------------------------------------------------------------
class ModelRunError(RuntimeError):
    pass


def run_model(exe: Path, params_yaml: Path, forcing_csv: Path, days: int, n_plants: float, lai_max: float,
              initial: dict, overrides: dict | None = None, dt_s: float | None = None, keep: Path | None = None) -> list[dict]:
    """Run the native yield model; return the list of daily frames (dicts, see frame_to_json)."""
    spec = {
        "run_spec_version": 2,
        "model_profile": {"id": "yield-vanthoor", "version": 1},
        "hourly_weather_file": str(forcing_csv).replace("\\", "/"),
        "yield": {"coupling": "standalone", "params": str(params_yaml).replace("\\", "/"), "n_plants_m2": n_plants,
                  "lai_max": lai_max, "days": days, "cycle_forcing": False, "initial": initial},
    }
    if overrides:
        spec["yield"]["overrides"] = {k: float(v) for k, v in overrides.items()}
    if dt_s:
        spec["yield"]["dt_s"] = dt_s
    tmp = Path(tempfile.mkdtemp(prefix="c4run-")) if keep is None else keep
    tmp.mkdir(parents=True, exist_ok=True)
    sp, op = tmp / "spec.json", tmp / "out.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    proc = subprocess.run([str(exe), "run", str(sp), "--out", str(op)], capture_output=True, text=True, timeout=900,
                          creationflags=flags)
    if proc.returncode != 0:
        raise ModelRunError(f"cropsim exit {proc.returncode}: {proc.stderr.strip()[:500]}")
    frames = json.loads(op.read_text(encoding="utf-8"))["yield"]
    if keep is None:
        for f in (sp, op, op.with_suffix(".csv")):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            tmp.rmdir()
        except OSError:
            pass
    return frames


# ---------------------------------------------------------------------------------------------------------------
# metrics (Righini Eqs. 8-11 as far as legible; Eq. 9 normalisation is ambiguous [?], we use RMSE / mean(obs))
# ---------------------------------------------------------------------------------------------------------------
def metrics(obs: np.ndarray, sim: np.ndarray) -> dict:
    obs, sim = np.asarray(obs, float), np.asarray(sim, float)
    n = len(obs)
    if n == 0:
        return {"n": 0, "mae": math.nan, "rrmse_pct": math.nan, "r2": math.nan, "re_final_pct": math.nan}
    err = sim - obs
    rmse = float(np.sqrt(np.mean(err**2)))
    mean_obs = float(np.mean(obs))
    ss_tot = float(np.sum((obs - mean_obs) ** 2))
    return {
        "n": int(n),
        "mae": float(np.mean(np.abs(err))),
        "rmse": rmse,
        "rrmse_pct": 100.0 * rmse / mean_obs if mean_obs > 0 else math.nan,
        "r2": 1.0 - float(np.sum(err**2)) / ss_tot if ss_tot > 0 else math.nan,
        "re_final_pct": 100.0 * float(err[-1]) / float(obs[-1]) if obs[-1] > 0 else math.nan,
        "obs_final": float(obs[-1]),
        "sim_final": float(sim[-1]),
    }


# ---------------------------------------------------------------------------------------------------------------
# parameter sets (YAML, one-line JSON flow nodes like the base file)
# ---------------------------------------------------------------------------------------------------------------
def load_base_params() -> tuple[list[str], dict]:
    """Return (header comment lines, ordered dict name -> node) of the unchanged Vanthoor 2011 set."""
    import yaml  # PyYAML is part of the project venv

    text = BASE_PARAMS.read_text(encoding="utf-8")
    d = yaml.safe_load(text)
    return [ln for ln in text.splitlines() if ln.startswith("#")][:0], dict(d["params"])


def write_param_set(path: Path, model_id: str, header: list[str], nodes: dict) -> str:
    lines = [f"# {h}" for h in header]
    lines += ["format: cropsim-yield-params-1", f"model: {model_id}", "params:"]
    for name, node in nodes.items():
        lines.append(f"  {name}: {json.dumps(node, ensure_ascii=False)}")
    text = "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return sha256_text(text)


def node(v, unit, conf, src, page=None, note=None) -> dict:
    n = {"v": v, "unit": unit, "conf": conf, "src": src}
    if page is not None:
        n["page"] = page
    if note:
        n["note"] = note
    return n
