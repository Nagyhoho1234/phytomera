"""Build the Raymundo-2018 potato cases: group assignment (metadata only), forcing CSVs, soil files, observations.

Group rules (declared in make_split.py, applied here to metadata only; no yield value is read to assign a group):
  train                CHIP ambient-CO2 Bintje at Jokioinen FI, Gothenburg SE, Carlow IE, Sutton Bonington UK, plus
                       Bintje at Jyndevad and Tylstrup DK
  heldout_central_eu   CHIP ambient-CO2 Bintje at Tervuren BE and Rapolano IT (Giessen DE has no planting date in the set)
  heldout_cultivar     Maris Piper at Dundee (UK) and the non-Bintje Danish cultivars: cultivar-transfer test
  heldout_elevated_co2 all elevated-CO2 CHIP treatments (needs co2_mode and the CO2 level [?]; listed, not scored)
  unused               everything else (tropical/Andean, other continents, other cultivars), with the reason
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re

import field_data_potato as fp
import field_weather as fw
import fetch_openmeteo as om

BINTJE = {"bintje"}
TRAIN_SITES = {"CHFI", "CHSE", "CHIE", "CHUK"}  # CHIP file prefix = site (FI, SE, IE, UK)
HELDOUT_SITES = {"CHBE", "CHIT"}


def file_key(rec):
    return rec["file"][:4]


def assign_group(rec: dict) -> tuple[str, str]:
    cult = rec["cultivar"].lower()
    k = file_key(rec)
    if k in TRAIN_SITES | HELDOUT_SITES | {"CHGR"}:
        if rec["co2_class"] == "elevated":
            return "heldout_elevated_co2", "CHIP elevated-CO2 treatment (needs co2_mode, level [?])"
        if k in TRAIN_SITES:
            return "train", "CHIP ambient-CO2 Bintje, northern/western Europe"
        return "heldout_central_eu", "CHIP ambient-CO2 Bintje, central Europe"
    if k in {"DIJY", "DITY"}:
        if cult in BINTJE:
            return "train", "Danish Bintje (Jyndevad, Tylstrup)"
        return "heldout_cultivar", "Danish non-Bintje cultivar (cultivar-transfer test)"
    if k == "SCDU":
        return "heldout_cultivar", "Maris Piper, Dundee (cultivar and site transfer)"
    return "unused", "outside the stated domain: tropical/Andean/other-continent site or non-Bintje, non-Danish cultivar"


def read_sol(raw, soil_id: str):
    """Return [(depth_base_cm, LL, DUL, SAT)] for a DSSAT soil id from the unpacked *.SOL files."""
    for f in sorted((pathlib.Path(raw) / "x" / "soils").glob("*.[sS][oO][lL]")):
        lines = f.read_text(encoding="latin-1").splitlines()
        for i, ln in enumerate(lines):
            if ln.startswith("*" + soil_id):
                rows, hdr = [], None
                for ln2 in lines[i + 1:]:
                    if ln2.startswith("*") and not ln2.startswith("*SOILS"):
                        break
                    if ln2.startswith("@  SLB") or ln2.startswith("@ SLB"):
                        hdr = ln2[1:].split()
                        continue
                    if hdr and ln2.strip() and not ln2.startswith("@"):
                        v = dict(zip(hdr, ln2.split()))
                        rows.append((float(v["SLB"]), float(v["SLLL"]), float(v["SDUL"]), float(v["SSAT"])))
                if rows:
                    return rows
    return None


def soil_yaml(soil_id: str, layers, src: str) -> str:
    top, prev, w = 100.0, 0.0, 0.0
    ll = dul = sat = 0.0
    for base, a, b, c in layers:
        th = max(0.0, min(base, top) - prev)
        ll += a * th; dul += b * th; sat += c * th; w += th
        prev = base
        if prev >= top:
            break
    ll, dul, sat = ll / w, dul / w, sat / w
    e = lambda v, u, s: f'{{v: {v:.4f}, unit: "{u}", conf: E, src: "{s}"}}'
    note = f"DSSAT soil {soil_id} ({src}) 0-{w:.0f} cm thickness-weighted mean [E: single-layer reduction]"
    return "\n".join([
        f"# Field soil for the Raymundo 2018 case set: {note}",
        "format: cropsim-wofost72-params-1", f"id: field_{soil_id}", 'crop: ""', "params:",
        f"  SMW:    {e(ll, 'cm3 cm-3', note + ', SLLL')}",
        f"  SMFCF:  {e(dul, 'cm3 cm-3', note + ', SDUL')}",
        f"  SM0:    {e(sat, 'cm3 cm-3', note + ', SSAT')}",
        f"  SMLIM:  {e(sat, 'cm3 cm-3', 'initial soil moisture limit set equal to SM0 [E]')}",
        '  CRAIRC: {v: 0.06, unit: "cm3 cm-3", conf: E, src: "pcse DummySoilDataProvider default"}',
        '  SOPE:   {v: 10.0, unit: "cm d-1", conf: E, src: "pcse DummySoilDataProvider default"}',
        '  KSUB:   {v: 10.0, unit: "cm d-1", conf: E, src: "pcse DummySoilDataProvider default"}',
        '  K0:     {v: 10.0, unit: "cm d-1", conf: E, src: "pcse DummySoilDataProvider default"}',
        '  RDMSOL: {v: 100.0, unit: "cm", conf: E, src: "rooting depth limited to the top 100 cm profile used for the soil mean [E]"}',
        '  IFUNRN: {v: 0.0, unit: "-", conf: D, src: "no intensity-dependent non-infiltrating rain [D]"}',
        '  NOTINF: {v: 0.0, unit: "-", conf: D, src: "all rain infiltrates [D]"}',
        '  SSMAX:  {v: 0.0, unit: "cm", conf: D, src: "no surface storage [D]"}',
        '  SSI:    {v: 0.0, unit: "cm", conf: D, src: "no initial surface storage [D]"}',
        f"  WAV:    {e(10.0, 'cm', 'initial available water in the root zone [E]')}",
        ""])


def case_key(r):
    return (r["file"], r["wst_id"].strip(), r["plant_date"], r["harvest_date"] or r["obs_harvest"], r["cultivar"].lower(),
            r["irrigated"], r["co2_class"])


def collect(raw_dir) -> list[dict]:
    """Metadata-level cases (no weather yet).  Treatments sharing weather and management are merged (observations averaged)."""
    recs = fp.parse_all(raw_dir)
    cases, skipped = {}, []
    for r in recs:
        flags = fp.qc(r)
        if r["obs_harvest"]:
            r["harvest_date"] = r["obs_harvest"]
        if not r["harvest_date"]:
            flags = [f for f in flags if "harvest" not in f] + ["no harvest date"]
        group, reason = assign_group(r)
        if flags:
            skipped.append({"file": r["file"], "trt": r["trt"], "trt_name": r["trt_name"], "group": group, "excluded": flags})
            continue
        k = case_key(r)
        c = cases.setdefault(k, {"r": r, "obs": [], "trts": [], "group": group, "reason": reason})
        c["obs"].append(r)
        c["trts"].append(f"{r['file'][:-5]}#{r['trt']}:{r['trt_name']}")
    out = []
    for k, c in sorted(cases.items(), key=lambda kv: (kv[1]["group"], kv[0][0], kv[0][2], kv[0][1])):
        r = c["r"]
        if c["group"] == "unused":
            continue
        cid = "pot_" + re.sub(r"[^A-Za-z0-9]+", "", r["file"][:-5]) + "_" + r["wst_id"].strip() + "_" + r["plant_date"].replace("-", "")
        cid += "_" + re.sub(r"[^a-z0-9]+", "", r["cultivar"].lower()) + ("_irr" if r["irrigated"] else "_rf")
        if r["co2_class"] == "elevated":
            cid += "_eco2"
        out.append({"id": cid, "crop": "potato", "group": c["group"], "group_reason": c["reason"], "file": r["file"],
                    "site": r["site_name"], "lat": r["lat"], "lon": r["lon"], "elev": r["elev"] or 0.0,
                    "wst_id": r["wst_id"].strip(), "soil_id": r["soil_id"], "cultivar": r["cultivar"],
                    "plant_date": r["plant_date"], "harvest_date": r["harvest_date"], "irrigated": r["irrigated"],
                    "co2_class": r["co2_class"], "treatments": c["trts"], "_obs_recs": c["obs"], "_rec": r})
    # unique ids
    seen = {}
    for c in out:
        n = seen.get(c["id"], 0)
        seen[c["id"]] = n + 1
        if n:
            c["id"] += f"_{n + 1}"
    return out, skipped


def mean_or_none(vals):
    v = [x for x in vals if x is not None]
    return sum(v) / len(v) if v else None


def mean_date(dates):
    d = [dt.date.fromisoformat(x) for x in dates if x]
    if not d:
        return None
    return dt.date.fromordinal(round(sum(x.toordinal() for x in d) / len(d))).isoformat()


def build_forcing(case, raw_dir, om_cache, om_manifest):
    """Merge DSSAT observed weather (SRAD, Tmax, Tmin, rain) with ERA5 vapour pressure and wind [E]; returns Forcing."""
    r = case["_rec"]
    wp = fp.weather_path(raw_dir, r["wst_id"], r["plant_date"])
    if wp is None:
        raise fw.ForcingError(f"no weather file for {r['wst_id']} {r['plant_date']}")
    meta, obs = fw.read_dssat_wth(wp)
    d0 = dt.date.fromisoformat(r["plant_date"])
    d1 = dt.date.fromisoformat(r["harvest_date"])
    j = om.fetch(round(meta["lat"], 3), round(meta["lon"], 3), d0.isoformat(), d1.isoformat(), om_cache, om_manifest)
    era = fw.read_openmeteo_daily(j)
    rows, notes = [], []
    n = (d1 - d0).days + 1
    for i in range(n):
        d = (d0 + dt.timedelta(days=i)).isoformat()
        o, e = obs.get(d), era.get(d)
        if o is None or o["srad"] is None or o["tmax"] is None or o["tmin"] is None:
            # observed record missing: fall back to ERA5 for this day, noted
            if e is None or e["srad"] is None:
                raise fw.ForcingError(f"{wp.name}: neither station nor ERA5 data for {d}")
            o = {"srad": e["srad"], "tmax": e["tmax"], "tmin": e["tmin"], "rain": e["rain"]}
            notes.append(f"{d}: station gap filled with ERA5 (T, radiation, rain)")
        rows.append({"date": d, "tmin_degC": o["tmin"], "tmax_degC": o["tmax"], "irrad_MJ_m2_d": o["srad"],
                     "vap_hPa": e["vap"] if e else None, "wind2m_m_s": e["wind2"] if e else None,
                     "rain_mm": o["rain"] if o["rain"] is not None else (e["rain"] if e else None)})
    notes += fw.fill_gaps(rows)
    if len(notes) > 10:
        raise fw.ForcingError(f"{wp.name}: {len(notes)} weather gaps/fills, case unusable")
    elev = r["elev"] or meta["elev"] or 0.0
    hdr = {"site": f"{case['site']} ({r['wst_id']}) {r['plant_date'][:4]}", "lat": meta["lat"], "lon": meta["lon"], "elev": elev,
           "source": f"{wp.name} (Raymundo 2018, doi:10.7910/DVN/4KJ5ME, CC0): SRAD, TMAX, TMIN, RAIN; VAP and wind from ERA5 via "
                     f"Open-Meteo (CC BY 4.0) [E: dew point -> VAP, 10 m wind -> 2 m by FAO-56 log law]",
           "licence": "CC0 1.0 (station) + CC BY 4.0 (ERA5 fill)", "notes": "; ".join(notes) if notes else "none"}
    return fw.Forcing(hdr, rows)
