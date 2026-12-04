"""4TU dwarf tomato chamber data (Righini et al. 2026): hourly forcing + cumulative dry fruit yield per folder.

Source DOI 10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c, extracted under data_external/4TU_dwarf_chamber with a
SHA-256 MANIFEST.json that is verified before any file is read.  The data are untrusted: plain csv parsing only.

Split (Righini 2026 Table 3, A2-030 p. 6): folders 1-4 (17.5 mol m-2 d-1) calibrate; 1a, 2a, 3a (35.1) are held out.
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import math
from pathlib import Path

import numpy as np

from .common import DATA_EXTERNAL, sha256_file

CHAMBER_DIR = DATA_EXTERNAL / "4TU_dwarf_chamber"
CULTIVAR = {"red": "F12414", "orange": "F13469B"}
FOLDER_COLOR = {"red": "Red", "orange": "Orange"}
CAL_IDS = ("1", "2", "3", "4")
HOLDOUT_IDS = ("1a", "2a", "3a")
NOMINAL_DLI = {"1": 17.5, "2": 17.5, "3": 17.5, "4": 17.5, "1a": 35.1, "2a": 35.1, "3a": 35.1}
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "mrt": 3, "apr": 4, "may": 5, "mei": 5, "jun": 6, "jul": 7, "aug": 8,
          "sep": 9, "oct": 10, "okt": 10, "nov": 11, "dec": 12}

# Righini 2026 Table 5 (A2-030 p. 9): initial states of the chamber runs, per cultivar [M]
INITIAL = {
    "red": {"t_can_sum": -700.0, "lai0": 0.12, "c_leaf": 6.8e3, "c_stem": 6.8e3},
    "orange": {"t_can_sum": -580.0, "lai0": 0.10, "c_leaf": 5.7e3, "c_stem": 5.7e3},
}
DENSITY = 16.2  # plants m-2 (Table 5)
LAI_MAX = 2.0
SLA_M2_PER_MG = 1.75e-5  # 175 cm2 g-1 DW (Table 5)

# Righini 2026 published metrics (A2-030 Tables 7 and 8, physical pp. 11, 13); RE from the figure legends (map section 5)
PUBLISHED = {
    ("red", "1"): {"rrmse": 21.3, "re": -10.8}, ("red", "2"): {"rrmse": 11.5, "re": 15.8},
    ("red", "3"): {"rrmse": 29.7, "re": -31.6}, ("red", "4"): {"rrmse": 24.6, "re": 6.1},
    ("orange", "1"): {"rrmse": 12.1, "re": 6.5}, ("orange", "2"): {"rrmse": 9.7, "re": -2.2},
    ("orange", "3"): {"rrmse": 19.2, "re": -14.3}, ("orange", "4"): {"rrmse": 16.3, "re": 8.8},
    ("red", "1a"): {"rrmse": 18.0, "re": 20.0}, ("red", "2a"): {"rrmse": 28.5, "re": 40.4},
    ("red", "3a"): {"rrmse": 8.3, "re": -4.0}, ("orange", "1a"): {"rrmse": 17.9, "re": 18.5},
    ("orange", "2a"): {"rrmse": 15.4, "re": 16.1}, ("orange", "3a"): {"rrmse": None, "re": None},
}


def verify_custody() -> dict:
    """Verify every extracted file against MANIFEST.json (fails closed)."""
    man = json.loads((CHAMBER_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    for rel, ident in man["files"].items():
        p = CHAMBER_DIR / rel
        if not p.is_file() or sha256_file(p) != ident["sha256"]:
            raise RuntimeError(f"dwarf dataset file changed or missing: {rel}")
    return man


def folder_for(dataset_id: str, color: str) -> Path:
    ds = CHAMBER_DIR / "extracted" / f"Dataset{dataset_id}_{FOLDER_COLOR[color]}"
    if not ds.is_dir():
        raise FileNotFoundError(ds)
    return ds


def _parse_date(tok: str) -> dt.date:
    tok = tok.strip().lower()
    parts = tok.split("-")
    if len(parts[0]) == 4:
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    else:
        d = int(parts[0])
        m = int(parts[1]) if parts[1].isdigit() else MONTHS[parts[1][:3]]
        y = int(parts[2])
        if y < 100:
            y += 2000
    return dt.date(y, m, d)


def _cells(path: Path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.reader(fh, delimiter=";"):
            if row and any(c.strip() for c in row):
                yield [c.strip() for c in row]


def read_climate(ds: Path) -> dict:
    """Hourly climate; gaps and missing values are filled by linear interpolation (counts reported)."""
    path = glob.glob(str(ds / "IndoorClimate*.csv"))[0]
    rows = list(_cells(Path(path)))
    hdr = rows[0]
    ci = {"t": 1, "rh": 2, "co2": 3, "rad": 4}
    assert "Tair" in hdr[1] and "CO2" in hdr[3] and "Rad" in hdr[4], hdr
    stamps, vals = [], []
    for r in rows[1:]:
        dpart, tpart = r[0].split()
        d = _parse_date(dpart)
        hh, mm = tpart.split(":")
        stamps.append(dt.datetime(d.year, d.month, d.day, int(hh), int(mm)))
        vals.append([float(r[ci[k]]) if r[ci[k]] not in ("", "NA", "NaN") else np.nan for k in ("t", "co2", "rad")])
    t0 = stamps[0]
    hours = np.array([(s - t0).total_seconds() / 3600.0 for s in stamps])
    n_h = int(round(hours[-1])) + 1
    grid = np.arange(n_h, dtype=float)
    v = np.array(vals, float)
    out = np.empty((n_h, 3))
    for k in range(3):
        ok = ~np.isnan(v[:, k])
        out[:, k] = np.interp(grid, hours[ok], v[ok, k])
    n_missing_hours = n_h - len(stamps)
    n_nan = int(np.isnan(v).sum())
    return {"start": t0, "t_air": out[:, 0], "co2": out[:, 1], "rad_w": out[:, 2], "n_hours": n_h,
            "n_missing_hours": n_missing_hours, "n_nan_cells": n_nan, "file": Path(path).name}


def read_production(ds: Path) -> list[tuple[dt.date, float, float]]:
    """(date, cumulative dry fruit yield as published kg DM m-2, incremental FW x DMC cumulative kg DM m-2)."""
    path = glob.glob(str(ds / "Production*.csv"))[0]
    rows = list(_cells(Path(path)))
    hdr = rows[0]
    i_date = hdr.index("Date")
    i_fw = [i for i, h in enumerate(hdr) if h.startswith("Fresh fruit yield")][0]
    i_dmc = [i for i, h in enumerate(hdr) if h.startswith("Fruit DM content")][0]
    i_cum = [i for i, h in enumerate(hdr) if h.startswith("Cumulative dry fruit yield")][0]
    out, inc = [], 0.0
    for r in rows[1:]:
        if not r[i_date]:
            continue
        fw = float(r[i_fw]) if r[i_fw] else 0.0
        raw = r[i_dmc]
        dmc = float(raw[:-1]) / 100.0 if raw.endswith("%") else float(raw)
        dmc = dmc / 100.0 if dmc > 1.0 else dmc
        inc += fw * dmc
        out.append((_parse_date(r[i_date]), float(r[i_cum]), inc))
    return out





def read_dmc_weighted(ds: Path) -> tuple[float, int]:
    """Fresh-weight-weighted fruit DM fraction of one folder's Production file (= total DM / total FW), and the row count."""
    path = glob.glob(str(ds / "Production*.csv"))[0]
    rows = list(_cells(Path(path)))
    hdr = rows[0]
    i_fw = [i for i, h in enumerate(hdr) if h.startswith("Fresh fruit yield")][0]
    i_dmc = [i for i, h in enumerate(hdr) if h.startswith("Fruit DM content")][0]
    tot_fw = tot_dm = 0.0
    n = 0
    for r in rows[1:]:
        if not r[i_fw]:
            continue
        raw = r[i_dmc]
        dmc = float(raw[:-1]) / 100.0 if raw.endswith("%") else float(raw)
        dmc = dmc / 100.0 if dmc > 1.0 else dmc
        fw = float(r[i_fw])
        tot_fw += fw
        tot_dm += fw * dmc
        n += 1
    return tot_dm / tot_fw, n


def par_factor() -> float:
    """PAR (umol m-2 s-1) per W m-2 of the file column Rad_in [D].

    Derived ONLY from the calibration folders 1-4: the factor that makes the daily integral of Rad_in equal the nominal
    layer DLI of Table 1 (17.5 mol m-2 d-1).  Mean over the four folders (climate files are identical for both cultivars).
    """
    fs = []
    for i in CAL_IDS:
        c = read_climate(folder_for(i, "red"))
        mj = c["rad_w"].sum() * 3600.0 / 1e6 / (c["n_hours"] / 24.0)
        fs.append(NOMINAL_DLI[i] / mj)
    return float(np.mean(fs))


def build_series(dataset_id: str, color: str, factor: float) -> dict:
    """Everything the harness needs for one (dataset, cultivar): forcing arrays, observation vector."""
    ds = folder_for(dataset_id, color)
    c = read_climate(ds)
    prod = read_production(ds)
    n_days = c["n_hours"] // 24
    start_date = c["start"].date()
    idx, cum_pub, cum_inc, dates = [], [], [], []
    for d, cp, ci in prod:
        k = (d - start_date).days + 1  # model day index whose end contains the harvest date
        if 1 <= k <= n_days:
            idx.append(k)
            cum_pub.append(cp)
            cum_inc.append(ci)
            dates.append(d)
    return {"dataset": dataset_id, "color": color, "cultivar": CULTIVAR[color], "climate": c, "n_days": n_days,
            "obs_day_index": np.array(idx), "obs_dates": dates, "obs_cum_dm": np.array(cum_pub),
            "obs_cum_dm_incremental": np.array(cum_inc), "n_obs_total": len(prod), "par_factor": factor,
            "start": c["start"]}


def write_forcing_csv(series: dict, path: Path, meta: dict) -> None:
    c = series["climate"]
    lines = [f"# {k}: {v}" for k, v in meta.items()]
    lines.append("datetime_local,t_air_degC,par_above_canopy_umol_m2_s,co2_ppm")
    t0 = c["start"]
    for h in range(c["n_hours"]):
        ts = t0 + dt.timedelta(hours=h)
        lines.append(f"{ts.isoformat()},{c['t_air'][h]:.3f},{c['rad_w'][h] * series['par_factor']:.3f},{c['co2'][h]:.1f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
