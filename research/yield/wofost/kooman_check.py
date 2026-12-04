"""Reported-only independent PP check of potato cv. Bintje against Kooman 1995 Wageningen 1991/1992 (potato-033 Table 4.2/4.1).

Observed (potato-033 p. 78 Table 4.2, map section 'Tables 4.2 and 4.4'): Wageningen Bintje tuber DM 1.22 kg m-2 (12 200 kg ha-1),
total DM 1.52 kg m-2, planting-to-emergence 27.5 d.  Whether the table row is the 1991/92 mean or one season is unresolved [?]
(memo section 4), so the model is run for both seasons and compared with the one number.  Planting DOY 113 (Table 4.1, p. 72),
season length 183 d (1991) and 159 d (1992) ("max season d", Table 4.1) used as the harvest horizon [E].  ERA5 weather
[E].  Never fitted.  Appends its held-out accesses to the audit log and a block to the calibration report.
Run: python -I -X utf8 kooman_check.py --report <report.json> --om-cache D --om-manifest F
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calibrate_field as cf  # noqa: E402
import field_runner as fr  # noqa: E402
import field_weather as fw  # noqa: E402
import fetch_openmeteo as om  # noqa: E402

ROOT = fr.ROOT
LAT, LON, ELEV = 51.97, 5.66, 7.0
OBS = {"tuber_dm_kg_ha": 12200.0, "total_dm_kg_ha": 15200.0, "planting_to_emergence_d": 27.5}
SEASONS = {1991: 183, 1992: 159}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--om-cache", required=True)
    ap.add_argument("--om-manifest", required=True)
    a = ap.parse_args()
    rp = pathlib.Path(a.report)
    rep = json.loads(rp.read_text(encoding="utf-8"))
    crop = rep["crops"]["potato"]
    fitted = crop["fitted"]
    h = cf.canon_hash(fitted)
    if h != crop["fitted_sha256"]:
        raise SystemExit("fitted hash mismatch")
    out = {"observed": OBS, "source": "potato-033 Kooman 1995 Tables 4.1/4.2 (Bintje, Wageningen)", "mode": "pp",
           "planting_doy": 113, "seasons": {}, "status": "reported only, never fitted; row = mean of two seasons or one season [?]"}
    for year, ndays in SEASONS.items():
        plant = dt.date(year, 1, 1) + dt.timedelta(days=112)
        end = plant + dt.timedelta(days=ndays)
        era = fw.read_openmeteo_daily(om.fetch(LAT, LON, plant.isoformat(), end.isoformat(), a.om_cache, a.om_manifest))
        rows = [{"date": d, "tmin_degC": e["tmin"], "tmax_degC": e["tmax"], "irrad_MJ_m2_d": e["srad"], "vap_hPa": e["vap"],
                 "wind2m_m_s": e["wind2"], "rain_mm": e["rain"]} for d, e in sorted(era.items())]
        fw.fill_gaps(rows)
        fc = fw.Forcing({"site": f"Wageningen ERA5 {year}", "lat": LAT, "lon": LON, "elev": ELEV,
                         "source": "Open-Meteo ERA5 daily [E]", "licence": om.LICENCE}, rows)
        path = ROOT / f"data/weather/field/potato/kooman_wageningen_{year}.csv"
        fw.write(path, fc)
        case = {"id": f"kooman_{year}", "crop": "potato", "mode": "pp", "plant_date": plant.isoformat(), "harvest_date": end.isoformat(),
                "forcing": str(path.relative_to(ROOT)).replace("\\", "/"), "soil": None}
        res = {}
        for name, ov in (("default", {}), ("pheno_only", crop["overrides_pheno_only"]), ("calibrated", crop["overrides_calibrated"])):
            cf.LOGS.mkdir(parents=True, exist_ok=True)
            with open(cf.AUDIT, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "crop": "potato",
                                     "id": case["id"], "group": "kooman_reported_only", "fitted_sha256": h,
                                     "purpose": f"Kooman Wageningen PP check ({name})"}) + "\n")
            s = fr.run_case(case, ov, cf.SCRATCH, cf.LOGS)
            res[name] = {"twso_kg_ha": s["twso_kg_ha"], "tagp_kg_ha": s["tagp_kg_ha"], "laimax": s["laimax"], "hi": s["harvest_index"],
                         "emergence": s["date_emergence"], "days_to_emergence": (dt.date.fromisoformat(s["date_emergence"]) - plant).days,
                         "dvs1": s["date_anthesis"], "finish": s["finish_type"],
                         "rel_error_tuber_pct": 100 * (s["twso_kg_ha"] - OBS["tuber_dm_kg_ha"]) / OBS["tuber_dm_kg_ha"]}
        out["seasons"][str(year)] = res
    rep["kooman_reported_only"] = out
    rp.write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["seasons"], indent=1))


if __name__ == "__main__":
    main()
