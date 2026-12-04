"""Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0) daily weather, cached with a manifest.

Raw JSON goes to <cache_dir>/<key>.json (outside the repo, data_external); manifest rows (URL, retrieval UTC, SHA-256,
licence) are appended to <manifest>.  Daily variables: Tmax, Tmin, shortwave radiation sum (MJ m-2), precipitation sum,
10 m mean wind (m s-1), mean dew point.  Retries with back-off on HTTP 429.  Use fetch() from other scripts or the CLI:
  python -I -X utf8 fetch_openmeteo.py --cache <dir> --manifest <json> --site NAME LAT LON START END
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import time
import urllib.error
import urllib.request

API = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_max,temperature_2m_min,shortwave_radiation_sum,precipitation_sum,wind_speed_10m_mean,dew_point_2m_mean"
LICENCE = "CC BY 4.0 (Open-Meteo.com; contains modified Copernicus ERA5 data)"


def key_for(lat: float, lon: float, start: str, end: str) -> str:
    return f"om_{lat:.3f}_{lon:.3f}_{start}_{end}".replace("-", "m").replace(".", "p")


def fetch(lat: float, lon: float, start: str, end: str, cache_dir, manifest) -> pathlib.Path:
    cache = pathlib.Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (key_for(lat, lon, start, end) + ".json")
    if path.exists():
        return path
    url = (f"{API}?latitude={lat}&longitude={lon}&start_date={start}&end_date={end}&daily={DAILY}"
           f"&wind_speed_unit=ms&models=era5&timezone=GMT")
    blob = None
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "cropsim-data-fetch"})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                time.sleep(15 * (attempt + 1))
                continue
            raise RuntimeError(f"Open-Meteo HTTP {e.code} for {url}: {e.read()[:300]!r}") from e
    if blob is None:
        raise RuntimeError(f"Open-Meteo: no response after retries for {url}")
    j = json.loads(blob)
    if "daily" not in j:
        raise RuntimeError(f"Open-Meteo returned no daily block for {url}: {blob[:300]!r}")
    path.write_bytes(blob)
    row = {"file": path.name, "url": url, "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(), "licence": LICENCE,
           "lat": lat, "lon": lon, "start": start, "end": end}
    mp = pathlib.Path(manifest)
    rows = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else []
    rows.append(row)
    mp.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    time.sleep(1.0)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--site", nargs=5, metavar=("NAME", "LAT", "LON", "START", "END"), required=True)
    a = ap.parse_args()
    n, lat, lon, s, e = a.site
    print(n, fetch(float(lat), float(lon), s, e, a.cache, a.manifest))


if __name__ == "__main__":
    main()
