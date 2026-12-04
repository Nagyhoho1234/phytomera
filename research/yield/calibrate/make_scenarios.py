"""Scenario / weather library for yield model Y: examples/yield/scenarios/**.

    python -I -X utf8 research/yield/calibrate/make_scenarios.py        (after run_dwarf.py / run_agc.py `cal`)

Scenarios (all hourly forcing CSV v1 + run specs; provenance in each CSV header and in scenarios/MANIFEST.json):
  dwarf_chamber_reference_*   4TU dwarf chamber folder 1 (20.8 degC, 17.5 mol m-2 d-1), measured, red + orange   [M data]
  dutch_agc_reference         AGC2 Reference compartment, Bleiswijk 2019-20, measured, with stems m-2             [M data]
  hungary_greenhouse_spring   Debrecen ERA5 outside weather 2023 x tau_Gh 0.78 + prescribed setpoint band         [E]
  hungary_openfield_season    Debrecen ERA5 2023, ambient CO2, no cover; OUT-OF-DOMAIN for a greenhouse model     [E]
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from calibrate import agc_data as A  # noqa: E402
from calibrate import dwarf_data as D  # noqa: E402
from calibrate.common import DATA_EXTERNAL, OUT_DIR, ROOT, sha256_file  # noqa: E402

OUT = ROOT / "examples/yield/scenarios"
PARAMS = "../../../data/params/yield/tomato/"
TEMPLATE = "../../../data/crops/tomato/tomato.yaml"
OPENMETEO = DATA_EXTERNAL / "OpenMeteo_Debrecen"


def spec(name, forcing, params, days, n_plants, lai_max, initial, label, note, extra_info=None, overrides=None):
    y = {"coupling": "standalone", "params": PARAMS + params, "n_plants_m2": n_plants, "lai_max": lai_max, "days": days,
         "cycle_forcing": False, "initial": initial}
    if overrides:
        y["overrides"] = overrides
    info = {"name": name, "label": label, "note": note}
    info.update(extra_info or {})
    return {"run_spec_version": 2, "template": TEMPLATE, "model_profile": {"id": "yield-vanthoor", "version": 1},
            "scenario_info": info, "hourly_weather_file": "forcing/" + forcing, "yield": y}


def write_json(p: Path, d: dict):
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def dwarf(manifest):
    f = D.par_factor()
    for color in ("red", "orange"):
        cv = D.CULTIVAR[color]
        s = D.build_series("1", color, f)
        fname = f"dwarf_chamber_reference_{cv.lower()}.csv"
        D.write_forcing_csv(s, OUT / "forcing" / fname, {
            "site": "WUR Bleiswijk vertical-farm chamber, 2022, folder Dataset1 (20.8 degC, 17.5 mol m-2 d-1, 14 h)",
            "source": "4TU doi 10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c (Righini et al. 2026), IndoorClimate_Exp2022_2219_348.csv",
            "licence": "CC BY 4.0 (4TU.ResearchData); derived hourly forcing",
            "archive_sha256": "45a9897791d5655f0a695ce4f64287e15ffa3edf6cb59e4a00dffb2d336492da",
            "par_factor": f"{f:.4f} umol PAR per W m-2 of Rad_in [D] (nominal DLI of folders 1-4)",
            "gap_fill": "none needed in folder 1 (hourly, complete)", "label": "[M] measured chamber climate"})
        init = {"c_leaf_mg_m2": D.INITIAL[color]["c_leaf"], "c_stem_mg_m2": D.INITIAL[color]["c_stem"],
                "t_can_sum_degC_d": D.INITIAL[color]["t_can_sum"]}
        for tag, pset, lab in (("c4", f"dwarf_{cv.lower()}_c4.yaml", "[C] calibrated on folders 1-4"),
                               ("righini", f"righini2026_{cv.lower()}.yaml", "[M] Righini 2026 Table 4")):
            name = f"dwarf_chamber_reference_{cv.lower()}_{tag}"
            write_json(OUT / f"{name}.json", spec(
                name, fname, pset, s["n_days"], D.DENSITY, D.LAI_MAX, init, lab,
                f"Dwarf determinate tomato {cv}, chamber folder 1 climate (measured), parameter set {pset}; initial states Righini Table 5 [M]",
                {"observations": "cumulative dry fruit yield in the 4TU Production file (kg DM m-2), see examples/yield/calibration"}))
            manifest[name] = {"forcing": fname, "forcing_sha256": sha256_file(OUT / "forcing" / fname), "label": lab}


def agc(manifest):
    rec = json.loads((OUT_DIR / "agc_calibration.json").read_text(encoding="utf-8"))
    fit = rec["fitted"]
    s = A.build("Reference")
    fname = "dutch_agc_reference.csv"
    A.write_forcing_csv(s, OUT / "forcing" / fname, {"label": "[M] measured greenhouse climate, high-wire indeterminate tomato Axiany",
                                                      "n_plants_m2": "stems m-2 from CropParameters.stem_dens, held forward [D]"})
    init = {"c_leaf_mg_m2": 0.4 / 2.66e-5, "c_stem_mg_m2": 0.66 * 0.4 / 2.66e-5, "t_can_sum_degC_d": fit["t_can_sum0"]}
    name = "dutch_agc_reference_c4"
    write_json(OUT / f"{name}.json", spec(
        name, fname, "agc_axiany_reference_c4.yaml", s["n_days"], 2.5, fit.get("lai_max", 3.0), init, "[C] calibrated on the Reference compartment",
        "Dutch glasshouse season 16 Dec 2019 - 30 May 2020 (AGC 2nd edition Reference compartment, measured Tair, CO2, total PAR). "
        "Initial states [E], T_CanSum0 [C].", {"observations": "cumulative ProdA+ProdB x measured DMC, see examples/yield/calibration"}))
    manifest[name] = {"forcing": fname, "forcing_sha256": sha256_file(OUT / "forcing" / fname), "label": "[C]"}
    name = "dutch_agc_reference_vanthoor_default"
    write_json(OUT / f"{name}.json", spec(
        name, fname, "vanthoor2011.yaml", s["n_days"], 2.5, 3.0,
        {"c_leaf_mg_m2": 0.4 / 2.66e-5, "c_stem_mg_m2": 0.66 * 0.4 / 2.66e-5, "t_can_sum_degC_d": 0.0}, "[M] unchanged Vanthoor 2011 set",
        "Same climate with the unchanged Vanthoor 2011 parameters (uncalibrated baseline); initial states [E]"))
    manifest[name] = {"forcing": fname, "forcing_sha256": sha256_file(OUT / "forcing" / fname), "label": "[M]/[E]"}


def era5():
    d = json.loads((OPENMETEO / "debrecen_2023_hourly.json").read_text(encoding="utf-8"))
    h = d["hourly"]
    times = [dt.datetime.fromisoformat(t) for t in h["time"]]
    return times, np.array(h["temperature_2m"], float), np.array(h["shortwave_radiation"], float), d


def hungary(manifest):
    times, tout, rad, meta = era5()
    src = (f"Open-Meteo historical archive API (ERA5 reanalysis, CC BY 4.0), grid cell {meta['latitude']} N {meta['longitude']} E "
           "(requested for Debrecen 47.53 N 21.63 E), hourly temperature_2m + shortwave_radiation, tz Europe/Budapest; "
           f"raw JSON sha256 {sha256_file(OPENMETEO / 'debrecen_2023_hourly.json')}")

    def window(start, days):
        i0 = times.index(start)
        return slice(i0, i0 + 24 * days)

    # ---- greenhouse spring: real outside weather, prescribed setpoint band ---------------------------------------
    sl = window(dt.datetime(2023, 3, 1), 120)
    lines = ["# site: Debrecen, Hungary (ERA5 grid cell; greenhouse climate PRESCRIBED, not measured)",
             f"# source: {src}", "# licence: CC BY 4.0 (ERA5 via Open-Meteo), derived",
             "# label: [E] outside weather is reanalysis; inside T = clamp(T_out + 6*rad/800 + 8, 18, 26) degC (setpoint band, same rule as the synthetic greenhouse_spring), CO2 800 ppm [D]",
             "# tz: Europe/Budapest", "# transmission: 0.78", "datetime_local,t_air_degC,global_rad_out_w_m2,co2_ppm"]
    for t, to, r in zip(times[sl], tout[sl], rad[sl]):
        tin = min(max(to + 6.0 * (r / 800.0) + 8.0, 18.0), 26.0)
        lines.append(f"{t.isoformat()},{tin:.2f},{r:.1f},800")
    fn = "hungary_greenhouse_spring.csv"
    (OUT / "forcing" / fn).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    init = {"c_leaf_mg_m2": 40000.0, "c_stem_mg_m2": 30000.0, "t_can_sum_degC_d": -300.0}
    for tag, pset, lab in (("vanthoor_default", "vanthoor2011.yaml", "[M] unchanged Vanthoor 2011 set"),
                           ("agc_c4", "agc_axiany_reference_c4.yaml", "[C] AGC Reference calibration (rg_fruit, T_CanSum0; LAI_max 3.0 [E])")):
        name = f"hungary_greenhouse_spring_{tag}"
        write_json(OUT / f"{name}.json", spec(
            name, fn, pset, 120, 2.5, 3.0, init, "[E] prescribed greenhouse climate over real outside weather",
            "Hungarian spring glasshouse, 1 Mar - 28 Jun 2023, Debrecen reanalysis weather x tau_Gh 0.78 with a prescribed setpoint band. "
            "Not a measurement and not a validation case; the greenhouse climate model is Project 2.",
            {"domain": "in domain (greenhouse), climate prescribed"}))
        manifest[name] = {"forcing": fn, "forcing_sha256": sha256_file(OUT / "forcing" / fn), "label": "[E]"}

    # ---- open field: out of domain ------------------------------------------------------------------------------
    sl = window(dt.datetime(2023, 5, 15), 120)
    lines = ["# site: Debrecen, Hungary (ERA5 grid cell), open field, 15 May - 11 Sep 2023",
             f"# source: {src}", "# licence: CC BY 4.0 (ERA5 via Open-Meteo), derived",
             "# label: [E] OUT-OF-DOMAIN. Vanthoor 2011 is a greenhouse model: T_Can = 2 m air T, ambient CO2 420 ppm [E], full sun (tau = 1, eta_Glob_PAR 2.3 [M02 Table 9.1]); "
             "no water stress, wind, frost, chilling or heat-set failure beyond the 24 h temperature switches",
             "# tz: Europe/Budapest", "# transmission: 1.0", "datetime_local,t_air_degC,global_rad_out_w_m2,co2_ppm"]
    for t, to, r in zip(times[sl], tout[sl], rad[sl]):
        lines.append(f"{t.isoformat()},{to:.2f},{r:.1f},420")
    fn = "hungary_openfield_season.csv"
    (OUT / "forcing" / fn).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    name = "hungary_openfield_season_vanthoor_default"
    write_json(OUT / f"{name}.json", spec(
        name, fn, "vanthoor2011.yaml", 120, 2.5, 3.0,
        {"c_leaf_mg_m2": 12000.0, "c_stem_mg_m2": 8000.0, "t_can_sum_degC_d": -300.0},
        "[E] OUT-OF-DOMAIN (greenhouse model applied to an open-field season)",
        "Hungarian open-field season, transplant 15 May 2023, Debrecen reanalysis weather. Yield numbers are indicative only: no water, "
        "wind, chilling or heat-set model; determinate processing-tomato habit is not represented (dwarf determinate sets are cultivar-specific to LED chambers).",
        {"domain": "OUT OF DOMAIN"}))
    manifest[name] = {"forcing": fn, "forcing_sha256": sha256_file(OUT / "forcing" / fn), "label": "[E] out-of-domain"}


def main():
    (OUT / "forcing").mkdir(parents=True, exist_ok=True)
    manifest = {}
    dwarf(manifest)
    agc(manifest)
    hungary(manifest)
    write_json(OUT / "MANIFEST.json", {"generated_by": "research/yield/calibrate/make_scenarios.py", "scenarios": manifest,
                                       "note": "forcing files carry source, licence, label and hash in their # header lines"})
    print(len(manifest), "scenario specs written to", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
