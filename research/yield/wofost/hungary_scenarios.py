"""Hungarian field-weather scenario library for WOFOST 7.2 potato and grain maize (C6).

* ERA5 daily weather (Open-Meteo, CC BY 4.0) 1986-2025 for Debrecen and Martonvasar, one consecutive-day forcing CSV per
  site (data/weather/field/hungary/).  Includes the 2023 season of the earlier Debrecen custody file.
* Soil: HYPRES texture-class van Genuchten means, Wosten et al. 1999 Table 4 [M: shared-093 p. 9], converted to the
  single-layer WOFOST soil (field capacity at pF 2.0, wilting point pF 4.2, both [E] WOFOST conventions).  Topsoil class gives
  SM0/SMFCF/SMW/K0/SOPE; the matching subsoil class gives KSUB.  Ks unit is NOT printed in Table 4: cm d-1 is assumed [D] (HYPRES
  convention; WOFOST K0/KSUB/SOPE are cm d-1; magnitudes 2-70 are plausible for cm d-1), map flag L? kept.  Site texture classes
  are assumptions [E] (no mapped Hungarian soil source in the corpus): Debrecen = Medium, Martonvasar = Medium fine.
  RDMSOL 120 cm [E, memo section 6]; initial water = field capacity over the rooting depth [E] (winter recharge).
* Management [E]: potato planted 20 April, maize sown 25 April, both to maturity (max_duration is a numerical cap).
* Modes: potential (pp) and water-limited free drainage (wlp_fd).  Parameter sets: default [M-sw] and the C6
  phenology-calibrated set (TSUM-type [C], growth untouched).
* Output: examples/yield/wofost/hungary/results.csv (every year), summary.json, and run specs for the driest, median and
  wettest April-September year (rain rank) per site and crop.
Run: python -I -X utf8 hungary_scenarios.py --om-cache D --om-manifest F
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import json
import math
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import field_runner as fr  # noqa: E402
import field_weather as fw  # noqa: E402
import fetch_openmeteo as om  # noqa: E402

ROOT = fr.ROOT
SITES = {"debrecen": dict(name="Debrecen", lat=47.53, lon=21.63, elev=120.0, soil="medium"),
         "martonvasar": dict(name="Martonvasar", lat=47.31, lon=18.78, elev=110.0, soil="medium_fine")}
Y0, Y1 = 1986, 2025
# HYPRES class means, Wosten et al. 1999 Table 4 [M: shared-093 p. 9]: (theta_r, theta_s, alpha cm-1, n, Ks).  Ks unit assumed cm d-1 [D], flag L?
HYPRES = {
    ("coarse", "top"): (0.025, 0.403, 0.0383, 1.3774, 60.000), ("coarse", "sub"): (0.025, 0.366, 0.0430, 1.5206, 70.000),
    ("medium", "top"): (0.010, 0.439, 0.0314, 1.1804, 12.061), ("medium", "sub"): (0.010, 0.392, 0.0249, 1.1689, 10.755),
    ("medium_fine", "top"): (0.010, 0.430, 0.0083, 1.2539, 2.272), ("medium_fine", "sub"): (0.010, 0.412, 0.0082, 1.2179, 4.000),
    ("fine", "top"): (0.010, 0.520, 0.0367, 1.1012, 24.800), ("fine", "sub"): (0.010, 0.481, 0.0198, 1.0861, 8.500),
    ("very_fine", "top"): (0.010, 0.614, 0.0265, 1.1033, 15.000), ("very_fine", "sub"): (0.010, 0.538, 0.0168, 1.0730, 8.235)}
CLASSES = ["coarse", "medium", "medium_fine", "fine", "very_fine"]
MANAGEMENT = {"potato": dict(date="04-20", type="sowing", max_duration=220),
              "maize": dict(date="04-25", type="sowing", max_duration=230)}
OUT = ROOT / "examples/yield/wofost/hungary"
SOILDIR = ROOT / "data/params/yield/wofost/soils/hungary"
SCRATCH = ROOT / "out/c6cal/hungary"
LOGS = ROOT / "out/logs"
SOIL_MODE = "site"   # "site": SoilGrids-derived site soils (SITE_SOIL_RULE_v1, current); "class": v1 texture-class assumption (kept for comparison)


def vg(theta_r, theta_s, alpha, n, h_cm):
    return theta_r + (theta_s - theta_r) / (1.0 + (alpha * h_cm) ** n) ** (1.0 - 1.0 / n)


def soil_yaml(cls):
    tr, ts, a, n, ks = HYPRES[(cls, "top")]
    str_, ts_s, a_s, n_s, ks_s = HYPRES[(cls, "sub")]
    fc, wp = vg(tr, ts, a, n, 100.0), vg(tr, ts, a, n, 15849.0)
    ref = "Wosten et al. 1999 Table 4, shared-093 physical p. 9 (doi:10.1016/S0016-7061(98)00132-3)"
    unit = "Ks unit not printed in Table 4: cm d-1 assumed [D] (HYPRES convention, WOFOST K0/KSUB/SOPE are cm d-1); map flag L?"
    why = (f"[M] HYPRES topsoil class '{cls}' (theta_r {tr}, theta_s {ts}, alpha {a} cm-1, n {n}, Ks {ks}), {ref}")
    sub = (f"[M] HYPRES subsoil class '{cls}' (theta_r {str_}, theta_s {ts_s}, alpha {a_s} cm-1, n {n_s}, Ks {ks_s}), {ref}")
    e = lambda v, u, s, c="M": (f'{{v: {v:.4f}, unit: "{u}", conf: M, src: shared-093, page: 9, note: "{s}"}}' if c == "M"
                                else f'{{v: {v:.4f}, unit: "{u}", conf: {c}, src: "{s}"}}')
    wav = (fc - wp) * 120.0
    return "\n".join([
        f"# Hungarian scenario soil, HYPRES texture class {cls}: class parameters [M] shared-093 p. 9 Table 4; field capacity = theta(pF 2.0), wilting = theta(pF 4.2) [E].",
        f"# Ks unit assumption [D]: cm d-1 (not printed in the table; map flag L? kept).  Site-to-class assignment is [E].",
        "format: cropsim-wofost72-params-1", f"id: hungary_{cls}", 'crop: ""', "params:",
        f"  SMW:    {e(wp, 'cm3 cm-3', why + '; theta at h = 15849 cm (pF 4.2 wilting convention [E]); van Genuchten evaluation of mapped values', 'E')}",
        f"  SMFCF:  {e(fc, 'cm3 cm-3', why + '; theta at h = 100 cm (pF 2.0 field-capacity convention [E]); van Genuchten evaluation of mapped values', 'E')}",
        f"  SM0:    {e(ts, 'cm3 cm-3', why + '; theta_s')}",
        f"  SMLIM:  {e(ts, 'cm3 cm-3', 'initial moisture limit set equal to SM0 [E]', 'E')}",
        '  CRAIRC: {v: 0.06, unit: "cm3 cm-3", conf: E, src: "pcse DummySoilDataProvider default"}',
        f"  SOPE:   {e(ks, 'cm d-1', why + '; Ks (L?) used as maximum percolation rate of the root zone [E]; ' + unit, 'E')}",
        f"  KSUB:   {e(ks_s, 'cm d-1', sub + '; subsoil Ks (L?); ' + unit)}",
        f"  K0:     {e(ks, 'cm d-1', why + '; topsoil Ks (L?); ' + unit)}",
        '  RDMSOL: {v: 120.0, unit: "cm", conf: E, src: "memo section 6: rooting depth 120 cm [E]"}',
        '  IFUNRN: {v: 0.0, unit: "-", conf: D, src: "no intensity-dependent non-infiltrating rain [D]"}',
        '  NOTINF: {v: 0.0, unit: "-", conf: D, src: "all rain infiltrates [D]"}',
        '  SSMAX:  {v: 0.0, unit: "cm", conf: D, src: "no surface storage [D]"}',
        '  SSI:    {v: 0.0, unit: "cm", conf: D, src: "no initial surface storage [D]"}',
        f"  WAV:    {e(wav, 'cm', 'initial available water = (field capacity - wilting) x 120 cm: soil at field capacity after winter [E]')}",
        ""])


def site_forcing(key, cache, manifest):
    s = SITES[key]
    era = fw.read_openmeteo_daily(om.fetch(s["lat"], s["lon"], f"{Y0}-01-01", f"{Y1}-12-31", cache, manifest))
    d0, d1 = dt.date(Y0, 1, 1), dt.date(Y1, 12, 31)
    rows = []
    for i in range((d1 - d0).days + 1):
        d = (d0 + dt.timedelta(days=i)).isoformat()
        e = era.get(d)
        if e is None:
            raise RuntimeError(f"ERA5 series for {key} lacks {d}")
        rows.append({"date": d, "tmin_degC": e["tmin"], "tmax_degC": e["tmax"], "irrad_MJ_m2_d": e["srad"], "vap_hPa": e["vap"],
                     "wind2m_m_s": e["wind2"], "rain_mm": e["rain"]})
    notes = fw.fill_gaps(rows)
    hdr = {"site": f"{s['name']} ERA5 {Y0}-{Y1}", "lat": s["lat"], "lon": s["lon"], "elev": s["elev"],
           "source": "Open-Meteo historical archive (ERA5 reanalysis) daily: Tmax, Tmin, shortwave sum, precipitation, 10 m wind -> 2 m (FAO-56), dew point -> VAP [E]",
           "licence": om.LICENCE, "notes": "; ".join(notes) if notes else "none"}
    fc = fw.Forcing(hdr, rows)
    path = ROOT / f"data/weather/field/hungary/{key}_{Y0}_{Y1}.csv"
    sha = fw.write(path, fc)
    return fc, path, sha


def spec_for(crop, key, year, mode, params, forcing_path, rel_to=None):
    m = MANAGEMENT[crop]
    if SOIL_MODE == "site":
        soil = ROOT / f"data/params/yield/wofost/soils/sites/{key}_scenario_{crop}.yaml"
    else:
        soil = ROOT / f"data/params/yield/wofost/soils/hungary/hungary_{SITES[key]['soil']}.yaml"
    sp = {"run_spec_version": 2, "template": str(fr.TEMPLATE[crop]), "model_profile": {"id": fr.PROFILE[crop], "version": 1},
          "daily_field_weather_file": str(forcing_path),
          "yield": {"model": "wofost72", "mode": mode, "coupling": "standalone", "params": str(params), "soil": str(soil),
                    "crop_start": {"date": f"{year}-{m['date']}", "type": m["type"]},
                    "crop_end": {"type": "maturity", "max_duration": m["max_duration"]}}}
    if rel_to:
        import os
        for path_key in ("daily_field_weather_file", "template"):
            sp[path_key] = os.path.relpath(sp[path_key], rel_to).replace("\\", "/")
        for path_key in ("params", "soil"):
            sp["yield"][path_key] = os.path.relpath(sp["yield"][path_key], rel_to).replace("\\", "/")
    return sp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--om-cache", required=True)
    ap.add_argument("--om-manifest", required=True)
    ap.add_argument("--soils", choices=["site", "class"], default="site")
    a = ap.parse_args()
    global SOIL_MODE
    SOIL_MODE = a.soils
    OUT.mkdir(parents=True, exist_ok=True)
    SOILDIR.mkdir(parents=True, exist_ok=True)
    if SOIL_MODE == "class":
        for cls in CLASSES:
            (SOILDIR / f"hungary_{cls}.yaml").write_text(soil_yaml(cls), encoding="utf-8")
    report = json.loads((ROOT / "examples/yield/wofost/calibration/report.json").read_text(encoding="utf-8"))
    paramsets = {"default": {c: fr.PARAMS[c] for c in fr.PARAMS},
                 "c6_pheno": {c: ROOT / report["crops"][c]["pheno_only_param_file"] for c in fr.PARAMS}}
    rows, jobs = [], []
    rain_amj = {}
    for key in SITES:
        fc, fpath, sha = site_forcing(key, a.om_cache, a.om_manifest)
        for y in range(Y0, Y1 + 1):
            rain_amj[(key, y)] = sum(r["rain_mm"] for r in fc.rows if f"{y}-04-01" <= r["date"] <= f"{y}-09-30")
        for crop in ("potato", "maize"):
            for mode in ("pp", "wlp_fd"):
                for pname, pf in paramsets.items():
                    for y in range(Y0, Y1 + 1):
                        jobs.append((key, crop, mode, pname, y, spec_for(crop, key, y, mode, pf[crop], fpath)))

    def run(j):
        key, crop, mode, pname, y, sp = j
        return j, fr.run_spec(sp, SCRATCH, f"hu_{key}_{crop}_{mode}_{pname}_{y}", LOGS)["summary"]

    with cf.ThreadPoolExecutor(16) as ex:
        res = list(ex.map(run, jobs))
    for (key, crop, mode, pname, y, _), s in res:
        rows.append({"site": key, "crop": crop, "mode": mode, "paramset": pname, "year": y, "rain_apr_sep_mm": round(rain_amj[(key, y)], 1),
                     "twso_kg_ha": round(s["twso_kg_ha"], 1), "tagp_kg_ha": round(s["tagp_kg_ha"], 1), "laimax": round(s["laimax"], 2),
                     "days": s["days"], "finish": s["finish_type"], "emergence": s["date_emergence"], "dvs1": s["date_anthesis"],
                     "maturity": s["date_maturity"], "transpiration_cm": round(s["ctrat_cm"], 2), "wbal_profile_cm": s["wbal_profile_cm"]})
    with open(OUT / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    # summary and committed example specs
    summary = {"years": [Y0, Y1], "management": MANAGEMENT, "soil_mode": SOIL_MODE, "soil_classes_v1": {k: v["soil"] for k, v in SITES.items()}, "cells": {}}
    for key in SITES:
        wet = sorted(range(Y0, Y1 + 1), key=lambda y: rain_amj[(key, y)])
        pick = {"driest": wet[0], "median": wet[len(wet) // 2], "wettest": wet[-1]}
        for crop in ("potato", "maize"):
            for mode in ("pp", "wlp_fd"):
                for pname in paramsets:
                    v = [r["twso_kg_ha"] for r in rows if (r["site"], r["crop"], r["mode"], r["paramset"]) == (key, crop, mode, pname)]
                    summary["cells"][f"{key}/{crop}/{mode}/{pname}"] = {"n": len(v), "mean_kg_ha": st.mean(v), "sd_kg_ha": st.pstdev(v),
                                                                       "min_kg_ha": min(v), "max_kg_ha": max(v), "cv_pct": 100 * st.pstdev(v) / st.mean(v)}
                for lab, y in pick.items():
                    sp = spec_for(crop, key, y, mode, paramsets["c6_pheno"][crop], ROOT / f"data/weather/field/hungary/{key}_{Y0}_{Y1}.csv", OUT)
                    (OUT / f"hungary_{crop}_{mode}_{key}_{y}_{lab}.json").write_text(json.dumps(sp, indent=2), encoding="utf-8")
        summary.setdefault("rain_rank_years", {})[key] = pick
        summary.setdefault("rain_apr_sep_mm", {})[key] = {str(y): round(rain_amj[(key, y)], 1) for y in range(Y0, Y1 + 1)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("runs", len(rows), "wbal max", max(abs(r["wbal_profile_cm"]) for r in rows))


if __name__ == "__main__":
    main()
