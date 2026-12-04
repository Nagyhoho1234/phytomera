"""Autonomous Greenhouse Challenge, 2nd edition (Bleiswijk 2019-20, cultivar Axiany, CC0): indeterminate-tomato test.

Roles [D, YIELD_MODEL_Y_CHOICE.md section 4]: `Reference` is the only calibration compartment; AICU, Automatoes, Digilog,
IUACAAS are held out (same cultivar and season, different climate strategies).  TheAutomators is comparison-only
(Fink 2023, M01 Fig. 1) and is never fitted.  Files are untrusted data: plain csv parsing, python -I.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import warnings
from pathlib import Path

import numpy as np

from .common import AGC_ROOT, sha256_file

CAL = ("Reference",)
HOLDOUT = ("AICU", "Automatoes", "Digilog", "IUACAAS")
COMPARISON_ONLY = ("TheAutomators",)
EXCEL_EPOCH = dt.datetime(1899, 12, 30)
FILES = ("GreenhouseClimate.csv", "Production.csv", "CropParameters.csv", "TomQuality.csv")


def _read(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = [[c.strip() for c in r] for r in csv.reader(fh) if r and any(c.strip() for c in r)]
    return rows


def _f(x):
    try:
        v = float(x)
    except ValueError:
        return math.nan
    return v


def read_climate_hourly(comp: str) -> dict:
    rows = _read(AGC_ROOT / comp / "GreenhouseClimate.csv")
    hdr = rows[0]
    it, ic, ip = hdr.index("Tair"), hdr.index("CO2air"), hdr.index("Tot_PAR")
    t = np.array([_f(r[0]) for r in rows[1:]])
    v = np.array([[_f(r[it]), _f(r[ic]), _f(r[ip])] for r in rows[1:]])
    t0 = math.floor(t[0])
    hour = np.floor((t - t0) * 24.0 + 1e-6).astype(int)
    n_h = int(hour.max()) + 1
    out = np.full((n_h, 3), np.nan)
    n_nan = 0
    for h in range(n_h):
        sel = hour == h
        if sel.any():
            blk = v[sel]
            with np.errstate(all="ignore"), warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                m = np.nanmean(blk, axis=0)
            out[h] = m
    grid = np.arange(n_h, dtype=float)
    for k in range(3):
        ok = ~np.isnan(out[:, k])
        n_nan += int((~ok).sum())
        out[:, k] = np.interp(grid, grid[ok], out[ok, k])
    return {"t0_serial": t0, "start": EXCEL_EPOCH + dt.timedelta(days=t0), "t_air": out[:, 0], "co2": out[:, 1],
            "par": np.clip(out[:, 2], 0.0, None), "n_hours": n_h, "n_hours_filled": n_nan}


def read_stem_density(comp: str, n_hours: int, t0_serial: float) -> np.ndarray:
    """Hourly stems m-2: weekly CropParameters.stem_dens held forward; leading gap takes the first value [D]."""
    rows = _read(AGC_ROOT / comp / "CropParameters.csv")
    hdr = [h.strip() for h in rows[0]]
    isd = hdr.index("stem_dens")
    pts = [(_f(r[0]), _f(r[isd])) for r in rows[1:] if not math.isnan(_f(r[isd]))]
    out = np.empty(n_hours)
    for h in range(n_hours):
        ts = t0_serial + h / 24.0
        val = pts[0][1]
        for tt, vv in pts:
            if tt <= ts:
                val = vv
        out[h] = val
    return out


def read_dmc(comp: str) -> float:
    rows = _read(AGC_ROOT / comp / "TomQuality.csv")
    # the Reference header merges "Weight<TAB>DMC_fruit" into one cell, so DMC_fruit is taken as the LAST column of each row
    if "dmc" not in rows[0][-1].lower():
        raise ValueError(f"last column of {comp}/TomQuality.csv is not DMC_fruit: {rows[0]}")
    vals = [_f(r[-1]) for r in rows[1:]]
    vals = [x for x in vals if not math.isnan(x)]
    return float(np.mean(vals)) / 100.0


def read_production(comp: str, t0_serial: float, n_days: int):
    rows = _read(AGC_ROOT / comp / "Production.csv")
    out = []
    cum = 0.0
    for r in rows[1:]:
        ts = _f(r[0])
        if ts < t0_serial:  # the anomalous leading serial (43510) predates the crop; not repaired [D memo]
            continue
        cum += _f(r[1]) + _f(r[2])
        k = int(math.floor(ts - t0_serial)) + 1
        out.append((k, cum))
    idx = np.array([k for k, _ in out if 1 <= k <= n_days])
    fw = np.array([c for k, c in out if 1 <= k <= n_days])
    return idx, fw


def build(comp: str) -> dict:
    c = read_climate_hourly(comp)
    n_days = c["n_hours"] // 24
    stems = read_stem_density(comp, c["n_hours"], c["t0_serial"])
    dmc = read_dmc(comp)
    idx, fw = read_production(comp, c["t0_serial"], n_days)
    return {"compartment": comp, "climate": c, "n_days": n_days, "stems": stems, "dmc": dmc, "obs_day_index": idx,
            "obs_cum_fw": fw, "obs_cum_dm": fw * dmc,
            "file_sha256": {f: sha256_file(AGC_ROOT / comp / f) for f in FILES}}


def write_forcing_csv(series: dict, path: Path, extra_meta: dict | None = None) -> None:
    c = series["climate"]
    meta = {"site": "Bleiswijk (NL) greenhouse compartment " + series["compartment"],
            "source": "Autonomous Greenhouse Challenge 2nd edition 2019-20 (CC0), GreenhouseClimate.csv: Tair, CO2air, Tot_PAR (5 min -> hourly mean)",
            "licence": "CC0", "tz": "local (Excel serial datenum)", "gap_fill": "linear interpolation of NaN hours"}
    meta.update(extra_meta or {})
    lines = [f"# {k}: {v}" for k, v in meta.items()]
    lines.append("datetime_local,t_air_degC,par_above_canopy_umol_m2_s,co2_ppm,n_plants_m2")
    for h in range(c["n_hours"]):
        ts = c["start"] + dt.timedelta(hours=h)
        lines.append(f"{ts.isoformat()},{c['t_air'][h]:.3f},{c['par'][h]:.2f},{c['co2'][h]:.1f},{series['stems'][h]:.2f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
