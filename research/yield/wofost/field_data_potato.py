"""Parse the Raymundo et al. 2018 global potato set (AgMIP/DSSAT format, CC0, doi:10.7910/DVN/4KJ5ME).

Reads <raw>/x/experiments/*.xlsx and <raw>/x/weather/*.WTH (unpacked from 15813-Transcripts-20180425.7z).
Produces one record per treatment: site, dates, cultivar, irrigation flag, CO2 class [E decoding of the treatment code],
observed emergence date (PLDAE), tuber-initiation date (TDAT), harvest date (HDATE) and tuber dry weight at harvest
(UWAH, kg DM ha-1).  No model output is read here and the split (make_split.py) uses metadata only.
"""
from __future__ import annotations

import datetime as dt
import glob
import os
import pathlib
import re

import openpyxl


def _d(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    if isinstance(v, str) and re.match(r"^\d{4}-\d{2}-\d{2}", v):
        return v[:10]
    return None


def _num(v):
    if isinstance(v, (int, float)) and v > -98:
        return float(v)
    return None


def sections(ws):
    cur = None
    out = []
    for r in ws.iter_rows(values_only=True):
        r = list(r)
        while r and r[-1] is None:
            r.pop()
        if not r:
            continue
        if r[0] in ("%", "#"):
            cur = [r[0], [str(c).strip() if c is not None else "" for c in r[1:]], []]
            out.append(cur)
        elif cur is not None and r[0] is not None and not str(r[0]).startswith("!"):
            cur[2].append(r)
    return out


def co2_class(trt_name: str) -> str:
    """[E] decoding of the CHIP treatment code SYSTEM_<CO2 token>_<O3 token>_<yy>: a '+' in the CO2 token marks an
    elevated-CO2 treatment (Rapolano FACE_NF+ vs FACE_NF, OTC_NF+/NF++ vs OTC_NF; Raymundo et al. 2016 / potato-035 p. 25
    gives 370 vs 560 ppm at Rapolano).  Treatments without the code (non-CHIP experiments) are 'ambient'."""
    parts = trt_name.split("_")
    if parts[0] in ("OTC", "FACE") and len(parts) >= 3:
        return "elevated" if "+" in parts[1] else "ambient"
    return "ambient"


def parse_experiment(path) -> list[dict]:
    wb = openpyxl.load_workbook(path, data_only=True)
    recs = []
    for ws in wb:
        S = sections(ws)
        trt = [s for s in S if s[1][:1] == ["suite_name"]]
        plant = [s for s in S if s[1][:1] == ["PDATE"]]
        summ = [s for s in S if s[0] == "#" and s[1][:1] == ["PLDAE"]]
        irr = [s for s in S if s[1][:1] == ["idate"]]
        if not trt or not plant:
            continue
        P = {r[0]: dict(zip(plant[0][1], r[1:])) for r in plant[0][2]}
        U = {r[0]: dict(zip(summ[0][1], r[1:])) for r in summ[0][2]} if summ else {}
        irrigated = {r[0] for s in irr for r in s[2]}
        for r in trt[0][2]:
            t = dict(zip(trt[0][1], r[1:]))
            n = r[0]
            if not isinstance(n, (int, float)):
                continue
            p, u = P.get(n, {}), U.get(n, {})
            rec = {
                "file": pathlib.Path(path).name, "trt": int(n), "exname": t.get("EXNAME"), "id_field": t.get("ID_FIELD"),
                "trt_name": t.get("TRT_NAME"), "site_name": (t.get("SITE_NAME") or "").strip(),
                "lat": _num(t.get("fl_lat")), "lon": _num(t.get("fl_long")), "elev": _num(t.get("flele")),
                "wst_id": t.get("wst_id"), "soil_id": str(t.get("soil_id") or "").strip(), "cultivar": str(p.get("CUL_ID", "")).strip(),
                "plant_date": _d(p.get("PDATE")), "emerg_date_rec": _d(p.get("EDATE")), "harvest_date": _d(p.get("HADAT")),
                "plpop": _num(p.get("PLPOP")), "irrigated": n in irrigated,
                "obs_emergence": _d(u.get("PLDAE")), "obs_tuber_init": _d(u.get("TDAT")),
                "obs_harvest": _d(u.get("HDATE")),
                "obs_tuber_dw_kg_ha": _num(u.get("UWAH")),
                "co2_class": co2_class(str(t.get("TRT_NAME", ""))),
            }
            if rec["obs_emergence"] and rec["plant_date"] and rec["obs_emergence"] <= rec["plant_date"]:
                rec["obs_emergence"] = None  # equal to or before planting: not an observation (DIJY8101, SCDU8701 typo)
            recs.append(rec)
    return recs


def parse_all(raw_dir) -> list[dict]:
    recs = []
    for f in sorted(glob.glob(os.path.join(str(raw_dir), "x", "experiments", "*.xlsx"))):
        recs.extend(parse_experiment(f))
    return recs


def weather_path(raw_dir, wst_id: str, plant_date: str):
    yy = plant_date[2:4]
    p = pathlib.Path(raw_dir) / "x" / "weather" / f"{wst_id.strip()}{yy}01.WTH"
    return p if p.exists() else None


def qc(rec: dict) -> list[str]:
    """Metadata/observation QC flags (empty list = usable)."""
    f = []
    if not rec["plant_date"] or not rec["harvest_date"]:
        f.append("missing planting or harvest date")
    if rec["obs_tuber_dw_kg_ha"] is None:
        f.append("no tuber dry weight at harvest (UWAH)")
    if rec["plant_date"] and rec["harvest_date"] and rec["harvest_date"] <= rec["plant_date"]:
        f.append("harvest not after planting")
    return f
