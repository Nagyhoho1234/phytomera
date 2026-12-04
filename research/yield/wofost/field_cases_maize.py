"""Build maize cases from the DROPS network (doi:10.15454/IASSTN, CC BY-SA 4.0) and the Welcker 2022 panel
(doi:10.15454/KLD0GH, CC BY 4.0).

DROPS case = one experiment (Env + treatment W/R), observation = mean over hybrids/plots of grain yield (t ha-1 at 15 %
moisture -> x0.85 dry matter) and of anthesis (d20 = equivalent days at 20 C since emergence).  The dataset's own
D20cum.air clock converts the observed anthesis to a calendar date (first date with D20cum.air >= anthesis); emergence is
taken as the first date of the daily environment file [E] (D20cum.air restarts there; Kar12 starts at 7.1 d20, so its
emergence date is not recoverable and the case is excluded by rule).
Group rules (metadata only): Hungarian experiments (Deb11-13, Mar13, Mur13) -> heldout_hu; non-Hungarian watered -> train;
non-Hungarian rainfed -> heldout_rainfed; Welcker panel -> heldout_welcker.
"""
from __future__ import annotations

import csv
import datetime as dt
import statistics as st
import pathlib

import field_weather as fw
import fetch_openmeteo as om

HU_SITES = {"Debrecen", "Martonvasar", "Murony"}
EXCLUDE_ENV = {"Kar12": "D20cum.air is 7.1 d20 on the first environment row: emergence date not recoverable"}
YIELD_DM_FACTOR = 0.85  # 15 % grain moisture [dataset variable definition, 10-Info-ObservedVariable.tab]


def tab(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def fnum(x):
    try:
        v = float(x)
        return v
    except (TypeError, ValueError):
        return None


def study_info(raw):
    out = {}
    for r in tab(pathlib.Path(raw) / "11-Info-Study.tab"):
        out[r["StudyUniqueID"]] = r
    return out


def drops_cases(raw, om_cache, om_manifest):
    raw = pathlib.Path(raw)
    info = study_info(raw)
    env = {}
    for r in tab(raw / "1-Env_variables_daily.tab"):
        env.setdefault(r["Env"], []).append(r)
    plots = {}
    for r in tab(raw / "2a-GrainYield_components_Plot_level.tab"):
        plots.setdefault(r["Experiment"], []).append(r)
    cases, skipped = [], []
    for exp, rows in sorted(plots.items()):
        envid = exp[:-1]
        treat = rows[0]["treatment"]
        gid_site = rows[0]["Site"]
        if envid not in env or envid not in info:
            skipped.append({"id": exp, "excluded": "no daily environment or study record"})
            continue
        st_ = info[envid]
        hu = st_["GeographicLocationCountry"] == "HU"
        if hu:
            group, reason = "heldout_hu", "Hungarian DROPS experiment (all held out)"
        elif treat == "watered":
            group, reason = "train", "non-Hungarian watered DROPS experiment"
        else:
            group, reason = "heldout_rainfed", "non-Hungarian rainfed DROPS experiment (held out)"
        cid = f"mz_drops_{exp}"
        if envid in EXCLUDE_ENV:
            skipped.append({"id": cid, "group": group, "excluded": EXCLUDE_ENV[envid]})
            continue
        ys = [fnum(r["grain.yield"]) for r in rows if fnum(r["grain.yield"]) is not None]
        an = [fnum(r["anthesis"]) for r in rows if fnum(r["anthesis"]) is not None]
        sk = [fnum(r["silking"]) for r in rows if fnum(r["silking"]) is not None]
        e = env[envid]
        cases.append({
            "id": cid, "crop": "maize", "group": group, "group_reason": reason, "dataset": "DROPS", "env": envid,
            "site": gid_site, "country": st_["GeographicLocationCountry"], "lat": float(st_["GeographicLocationLatitude"]),
            "lon": float(st_["GeographicLocationLongitude"]), "elev": float(st_["GeographicLocationAltitude"]),
            "treatment": treat, "mode": "pp" if treat == "watered" else "wlp_fd", "sowing_date": st_["StartDateOfStudy"].replace("/", "-"),
            "emergence_date_assumed": e[0]["Date"], "last_env_date": e[-1]["Date"], "n_plots": len(ys), "n_plots_anthesis": len(an),
            "_obs": {"yield_t_ha_15pct": st.mean(ys), "anthesis_d20": st.mean(an) if an else None,
                     "silking_d20": st.mean(sk) if sk else None},
            "_env": e})
    return cases, skipped


def date_from_d20(env_rows, d20):
    for r in env_rows:
        v = fnum(r["D20cum.air"])
        if v is not None and v >= d20:
            return r["Date"]
    return None


def drops_forcing(case, om_cache, om_manifest):
    e = case["_env"]
    d0, d1 = dt.date.fromisoformat(e[0]["Date"]), dt.date.fromisoformat(e[-1]["Date"])
    era = fw.read_openmeteo_daily(om.fetch(round(case["lat"], 3), round(case["lon"], 3), d0.isoformat(), d1.isoformat(), om_cache, om_manifest))
    by = {r["Date"]: r for r in e}
    rows, notes = [], []
    for i in range((d1 - d0).days + 1):
        d = (d0 + dt.timedelta(days=i)).isoformat()
        r = by.get(d)
        ee = era.get(d)
        tmin, tmax = (fnum(r["Tmin.air"]), fnum(r["Tmax.air"])) if r else (None, None)
        rad = fnum(r["Rad"]) if r else None
        rhmin, rhmax = (fnum(r["RHmin.air"]), fnum(r["RHmax.air"])) if r else (None, None)
        rain = fnum(r["Raincum"]) if r else None
        vap = fw.vap_from_rh(tmin, tmax, rhmin, rhmax) if None not in (tmin, tmax, rhmin, rhmax) else None
        rows.append({"date": d, "tmin_degC": tmin, "tmax_degC": tmax, "irrad_MJ_m2_d": rad, "vap_hPa": vap,
                     "wind2m_m_s": ee["wind2"] if ee else None, "rain_mm": rain})
    ratio = None
    pairs = [(r["irrad_MJ_m2_d"], era[r["date"]]["srad"]) for r in rows
             if r["irrad_MJ_m2_d"] is not None and era.get(r["date"]) and era[r["date"]]["srad"]]
    if pairs:
        ratio = sum(a for a, _ in pairs) / sum(b for _, b in pairs)
    # radiation gaps longer than the interpolation limit: ERA5 shortwave scaled by the file's own station/ERA5 ratio [E]
    gap = [r for r in rows if r["irrad_MJ_m2_d"] is None and era.get(r["date"]) and era[r["date"]]["srad"] is not None]
    if gap and ratio:
        for r in gap:
            r["irrad_MJ_m2_d"] = era[r["date"]]["srad"] * ratio
        notes.append(f"irradiance: {len(gap)} missing days filled from ERA5 x {ratio:.3f}")
    notes += fw.fill_gaps(rows)
    hdr = {"site": f"DROPS {case['env']} {case['site']}", "lat": case["lat"], "lon": case["lon"], "elev": case["elev"],
           "source": "1-Env_variables_daily.tab (DROPS, doi:10.15454/IASSTN): Tmin.air, Tmax.air, Rad, RHmin/RHmax -> VAP, Raincum; "
                     "wind from ERA5 via Open-Meteo [E]",
           "licence": "CC BY-SA 4.0 (DROPS; derived file inherits share-alike) + CC BY 4.0 (ERA5 wind)",
           "notes": "; ".join(notes) if notes else "none", "rad_over_era5_ratio": f"{ratio:.3f}" if ratio else "n/a"}
    return fw.Forcing(hdr, rows), ratio


# ---- Welcker 2022 ---------------------------------------------------------------------------------------------------
WELCKER_LAT = 44.0   # [?] site identities are not given in the deposit files; southern-France band assumed [E]
WELCKER_ELEV = 100.0  # [?]


def welcker_cases(raw):
    raw = pathlib.Path(raw)
    env = {}
    for r in tab(raw / "Exp_ijlm_dailyEnv_data.tab"):
        env.setdefault(r["Experiment_label"], []).append(r)
    yp = {}
    for r in tab(raw / "Exp_ijlm_YieldPhenology_data.tab"):
        yp.setdefault(r["Experiment_label"], []).append(r)
    cases, skipped = [], []
    for lab in sorted(env, key=lambda s: (s[0], int(s[1:]))):
        rows = env[lab]
        y = yp.get(lab)
        if not y:
            skipped.append({"id": f"mz_welcker_{lab}", "excluded": "no yield record"})
            continue
        ys = [fnum(r["Yield"]) for r in y if fnum(r["Yield"]) is not None]
        ys_mod = [fnum(r["Yield"]) for r in y if fnum(r["Yield"]) is not None and int(r["Year_Release"]) >= 1990]
        sw = rows[0]["Soil water status"]
        dts = [dt.datetime.strptime(r["Date"], "%d/%m/%Y").date() for r in rows]
        cases.append({"id": f"mz_welcker_{lab}", "crop": "maize", "group": "heldout_welcker", "group_reason": "Welcker 2022 panel (held out)",
                      "dataset": "Welcker2022", "env": lab, "site": "unknown [?]", "lat": WELCKER_LAT, "lon": 0.0, "elev": WELCKER_ELEV,
                      "treatment": "watered" if sw == "ww" else "water-deficit", "mode": "pp" if sw == "ww" else "wlp_fd",
                      "emergence_date_assumed": dts[0].isoformat(), "last_env_date": dts[-1].isoformat(),
                      "n_hybrids": len(ys), "_obs": {"yield_t_ha_mean": st.mean(ys), "yield_t_ha_modern_mean": st.mean(ys_mod) if ys_mod else None,
                                                     "n_modern": len(ys_mod)},
                      "_env": rows, "_dates": dts})
    return cases, skipped


def welcker_forcing(case):
    by = {d: r for r, d in zip(case["_env"], case["_dates"])}
    d0, d1 = case["_dates"][0], case["_dates"][-1]
    rows = []
    for i in range((d1 - d0).days + 1):
        d = d0 + dt.timedelta(days=i)
        r = by.get(d)
        if r is None:
            rows.append({"date": d.isoformat(), "tmin_degC": None, "tmax_degC": None, "irrad_MJ_m2_d": None, "vap_hPa": None,
                         "wind2m_m_s": None, "rain_mm": None})
            continue
        tmin, tmax = fnum(r["Tmin"]), fnum(r["Tmax"])
        rh = fnum(r["RH"])
        rows.append({"date": d.isoformat(), "tmin_degC": tmin, "tmax_degC": tmax, "irrad_MJ_m2_d": fnum(r["Incident_rad"]),
                     "vap_hPa": fw.vap_from_rh(tmin, tmax, rh_mean=rh) if None not in (tmin, tmax, rh) else None,
                     "wind2m_m_s": fnum(r["Windspeed"]), "rain_mm": fnum(r["Rainfall"])})
    notes = fw.fill_gaps(rows)
    hdr = {"site": f"Welcker 2022 panel {case['env']} (identity unknown [?])", "lat": case["lat"], "lon": case["lon"], "elev": case["elev"],
           "source": "Exp_ijlm_dailyEnv_data.tab (doi:10.15454/KLD0GH): Tmin, Tmax, Incident_rad (read as MJ m-2 d-1 [E]), RH -> VAP, "
                     "Windspeed (read as 2 m [E]), Rainfall. Latitude assumed [?]",
           "licence": "CC BY 4.0", "notes": "; ".join(notes) if notes else "none"}
    return fw.Forcing(hdr, rows)
