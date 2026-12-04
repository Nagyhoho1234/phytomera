"""Fetch SoilGrids 2.0 layer means (data, CC BY 4.0) for the rainfed DROPS sites and the Hungarian scenario sites (rule SITE_SOIL_RULE_v1).

Sites come from metadata only: DROPS 11-Info-Study.tab (coordinates of every study with a rainfed treatment in the written split)
and the two scenario sites of hungary_scenarios.py.  Raw responses are kept under data/params/yield/wofost/soils/soilgrids_raw/,
URL + retrieval time + SHA-256 + licence go to soils/SOILGRIDS_MANIFEST.json, and the resolved per-site profile (median over valid
pixels of the first valid ring) to soils/site_profiles/<site>.json.  ISRIC allows about 5 calls per minute: calls are spaced.
Run: python -I -X utf8 fetch_soilgrids.py --drops <DROPS_maize dir>
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import pathlib
import time
import urllib.error
import urllib.request

import site_soil as ss

ROOT = pathlib.Path(__file__).resolve().parents[3]
SOILS = ROOT / "data/params/yield/wofost/soils"
RAW = SOILS / "soilgrids_raw"
PROFILES = SOILS / "site_profiles"
MANIFEST = SOILS / "SOILGRIDS_MANIFEST.json"
BASE = "https://rest.isric.org/soilgrids/v2.0/properties/query"
LICENCE = "CC BY 4.0 (ISRIC SoilGrids 2.0; Poggio et al. 2021, SOIL 7:217-240, doi:10.5194/soil-7-217-2021)"
SPACING_S = 13.0
STEP_DEG = 0.0025
MAX_RING = 12
SCENARIO_SITES = {"debrecen_scenario": (47.53, 21.63), "martonvasar_scenario": (47.31, 18.78)}


def url_for(lat: float, lon: float) -> str:
    q = "&".join([f"lon={lon:.4f}", f"lat={lat:.4f}"] + [f"property={p}" for p in ("clay", "sand", "silt", "bdod", "soc", "cfvo")]
                 + [f"depth={t}-{b}cm" for t, b in ss.LAYERS] + ["value=mean"])
    return f"{BASE}?{q}"


class Fetcher:
    def __init__(self):
        RAW.mkdir(parents=True, exist_ok=True)
        self.manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {"queries": {}}
        self.last = 0.0

    def get(self, lat: float, lon: float) -> dict:
        name = f"sg_{lat:.4f}_{lon:.4f}.json".replace("-", "m")
        path = RAW / name
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        url = url_for(lat, lon)
        for attempt in range(6):
            wait = SPACING_S - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "cropsim-data-fetch"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    blob = r.read()
                break
            except urllib.error.HTTPError as e:
                print(f"  HTTP {e.code} for {lat},{lon}, retry {attempt}", flush=True)
                time.sleep(30 * (attempt + 1))
        else:
            raise RuntimeError(f"SoilGrids query failed for {lat},{lon}")
        path.write_bytes(blob)
        self.manifest["queries"][name] = {"url": url, "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                          "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob), "licence": LICENCE}
        MANIFEST.write_text(json.dumps(self.manifest, indent=1), encoding="utf-8")
        return json.loads(blob)


def resolve(f: Fetcher, lat: float, lon: float) -> dict:
    lat, lon = round(lat, 4), round(lon, 4)
    p = ss.parse_soilgrids(f.get(lat, lon))
    if ss.is_valid(p):
        return {"status": "centre pixel", "ring": 0, "n_pixels": 1, "profile": p, "queries": [[lat, lon]]}
    qs = [[lat, lon]]
    for k in range(1, MAX_RING + 1):
        ok = []
        for dy in (-k, 0, k):
            for dx in (-k, 0, k):
                if (abs(dy) != k and abs(dx) != k):
                    continue
                la, lo = round(lat + dy * STEP_DEG, 4), round(lon + dx * STEP_DEG, 4)
                qs.append([la, lo])
                pp = ss.parse_soilgrids(f.get(la, lo))
                if ss.is_valid(pp):
                    ok.append(pp)
        if ok:
            return {"status": f"centre pixel has no data; median of {len(ok)} valid pixel(s) in ring {k} (+/-{k * STEP_DEG} deg)", "ring": k,
                    "n_pixels": len(ok), "profile": ss.median_profile(ok), "queries": qs}
    return {"status": "unresolved: no valid pixel within ring 4; generic soil kept [E]", "ring": None, "n_pixels": 0, "profile": None, "queries": qs}


def drops_sites(drops_dir: pathlib.Path, split: dict) -> dict:
    """Rainfed (R) DROPS studies in the written split, coordinates from 11-Info-Study.tab only."""
    envs = {r["StudyUniqueID"]: r for r in csv.DictReader(open(drops_dir / "11-Info-Study.tab", encoding="utf-8"), delimiter="\t")}
    rainfed = {cid[len("mz_drops_"):-1] for g in split["groups"]["maize"].values() for cid in g if cid.startswith("mz_drops_") and cid.endswith("R")}
    out = {}
    for e in sorted(rainfed):
        r = envs.get(e)
        if r:
            key = r["ExperimentalSiteName"].strip().lower().replace(" ", "_")
            out.setdefault(key, (float(r["GeographicLocationLatitude"]), float(r["GeographicLocationLongitude"]), r["GeographicLocationCountry"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--drops", required=True)
    a = ap.parse_args()
    split = json.loads((ROOT / "data/params/yield/wofost/field_split_v1.json").read_text(encoding="utf-8"))
    sites = {k: (la, lo) for k, (la, lo, _) in drops_sites(pathlib.Path(a.drops), split).items()}
    sites.update(SCENARIO_SITES)
    PROFILES.mkdir(parents=True, exist_ok=True)
    f = Fetcher()
    for key, (lat, lon) in sites.items():
        print("site", key, lat, lon, flush=True)
        res = resolve(f, lat, lon)
        res.update({"site": key, "lat": lat, "lon": lon, "source": "ISRIC SoilGrids 2.0 REST, value=mean", "licence": LICENCE})
        (PROFILES / f"{key}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("  ", res["status"], flush=True)


if __name__ == "__main__":
    main()
