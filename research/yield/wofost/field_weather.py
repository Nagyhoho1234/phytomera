"""Daily field-weather format (cropsim daily field forcing CSV v1) and converters for the C6 calibration.

Format [D, YIELD_MODEL_Y_POTATO_MAIZE.md section 6] (read by the C++ loader read_forcing_csv):
  header lines "# key: value" (site, lat, lon, elev, source, licence, sha256, ...), then
  date, tmin_degC, tmax_degC, irrad_MJ_m2_d, vap_hPa, wind2m_m_s, rain_mm [, e0_mm, es0_mm, et0_mm] [, co2_ppm]
  consecutive days, no gaps.
This module is the Python twin of that loader (same validation rules, so a file that passes here loads in C++), plus
converters from the field datasets:
  * DSSAT .WTH (Raymundo 2018; SRAD MJ, TMAX, TMIN, RAIN; VAP and wind missing -> ERA5 fill [E])
  * Open-Meteo / ERA5 daily JSON (CC BY 4.0)
  * DROPS 1-Env_variables_daily.tab (T, RH, rain, Rad)
  * Welcker 2022 Exp_ijlm_dailyEnv_data.tab
Run its tests with research/yield/wofost/tests/test_field_weather.py.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
import pathlib

COLUMNS = ["date", "tmin_degC", "tmax_degC", "irrad_MJ_m2_d", "vap_hPa", "wind2m_m_s", "rain_mm"]
OPTIONAL = ["e0_mm", "es0_mm", "et0_mm", "co2_ppm"]


class ForcingError(ValueError):
    pass


def svp_hpa(t_c: float) -> float:
    """Saturation vapour pressure (hPa), Tetens/FAO-56 form."""
    return 6.108 * math.exp(17.27 * t_c / (t_c + 237.3))


def vap_from_dewpoint(td_c: float) -> float:
    return svp_hpa(td_c)


def vap_from_rh(tmin: float, tmax: float, rh_min=None, rh_max=None, rh_mean=None) -> float:
    """Actual vapour pressure (hPa): FAO-56 eq. 17 when RHmin/RHmax exist, else RHmean with mean saturation pressure."""
    if rh_min is not None and rh_max is not None:
        return (svp_hpa(tmin) * rh_max + svp_hpa(tmax) * rh_min) / 200.0
    return (svp_hpa(tmin) + svp_hpa(tmax)) / 2.0 * rh_mean / 100.0


def wind_to_2m(u10: float) -> float:
    """FAO-56 eq. 47 log profile, 10 m -> 2 m (factor 0.748) [E]."""
    return u10 * 4.87 / math.log(67.8 * 10.0 - 5.42)


class Forcing:
    def __init__(self, meta: dict, rows: list[dict]):
        self.meta = meta
        self.rows = rows

    @property
    def lat(self) -> float:
        return float(self.meta["lat"])

    def span(self):
        return self.rows[0]["date"], self.rows[-1]["date"]

    def to_csv(self) -> str:
        out = io.StringIO()
        for k, v in self.meta.items():
            out.write(f"# {k}: {v}\n")
        cols = COLUMNS + [c for c in OPTIONAL if any(c in r for r in self.rows)]
        out.write(",".join(cols) + "\n")
        for r in self.rows:
            out.write(",".join(r["date"] if c == "date" else repr(round(float(r[c]), 4)) for c in cols) + "\n")
        return out.getvalue()


def validate(rows: list[dict], label: str = "forcing") -> None:
    """Same rules as io.cpp parse_forcing_csv."""
    if not rows:
        raise ForcingError(f"{label}: no data rows")
    prev = None
    for r in rows:
        where = f"{label}:{r['date']}"
        d = dt.date.fromisoformat(r["date"])
        for c in COLUMNS[1:]:
            v = r[c]
            if v is None or (isinstance(v, float) and math.isnan(v)):
                raise ForcingError(f"{where}: NaN in {c}")
        if r["tmax_degC"] < r["tmin_degC"]:
            raise ForcingError(f"{where}: tmax below tmin")
        if min(r["irrad_MJ_m2_d"], r["rain_mm"], r["wind2m_m_s"], r["vap_hPa"]) < 0:
            raise ForcingError(f"{where}: negative radiation, rain, wind or vapour pressure")
        if r["tmin_degC"] < -60 or r["tmax_degC"] > 65:
            raise ForcingError(f"{where}: temperature outside -60..65 degC (wrong units?)")
        if r["irrad_MJ_m2_d"] > 45.0:
            raise ForcingError(f"{where}: radiation above 45 MJ m-2 d-1 (wrong units?)")
        if prev is not None and (d - prev).days != 1:
            raise ForcingError(f"{where}: dates must be consecutive days (gap or non-monotone)")
        prev = d


def parse_csv(text: str, label: str = "forcing") -> Forcing:
    meta, header, rows = {}, None, []
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            k, _, v = line[1:].partition(":")
            meta[k.strip()] = v.strip()
            continue
        parts = line.split(",")
        if header is None:
            header = parts
            for req in COLUMNS:
                if req not in header:
                    raise ForcingError(f"{label}: missing column '{req}' (units: degC, MJ m-2 d-1, hPa, m s-1 at 2 m, mm)")
            for c in header:
                if c not in COLUMNS + OPTIONAL:
                    raise ForcingError(f"{label}: unknown column '{c}'")
            continue
        if len(parts) != len(header):
            raise ForcingError(f"{label}:{ln}: expected {len(header)} fields")
        r = {"date": parts[header.index("date")]}
        for c in header:
            if c != "date":
                r[c] = float(parts[header.index(c)])
        rows.append(r)
    if header is None:
        raise ForcingError(f"{label}: no header row")
    if "lat" not in meta:
        raise ForcingError(f"{label}: header line '# lat: <value>' is required")
    validate(rows, label)
    return Forcing(meta, rows)


def load(path) -> Forcing:
    p = pathlib.Path(path)
    return parse_csv(p.read_text(encoding="utf-8"), str(p))


def write(path, fc: Forcing) -> str:
    validate(fc.rows, str(path))
    text = fc.to_csv()
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_text(text, encoding="utf-8", newline="\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---- converters ----------------------------------------------------------------------------------------------------
def read_dssat_wth(path) -> tuple[dict, dict[str, dict]]:
    """DSSAT .WTH: returns (site meta, {iso date: {srad, tmax, tmin, rain}}); -99 are missing values."""
    meta, rows, mode = {}, {}, None
    for line in pathlib.Path(path).read_text(encoding="latin-1").splitlines():
        if line.startswith("@ INSI"):
            mode = "site"
            continue
        if line.startswith("@DATE"):
            mode = "data"
            cols = line[1:].split()
            continue
        if not line.strip() or line.startswith(("!", "*")):
            continue
        f = line.split()
        if mode == "site":
            meta = {"insi": f[0], "lat": float(f[1]), "lon": float(f[2]), "elev": float(f[3])}
            mode = None
        elif mode == "data":
            vals = dict(zip(cols, f))
            ds = vals["DATE"]
            yy, doy = int(ds[:-3]), int(ds[-3:])
            year = 1900 + yy if yy >= 30 else 2000 + yy
            d = dt.date(year, 1, 1) + dt.timedelta(days=doy - 1)

            def num(k):
                v = float(vals[k])
                return None if v <= -98 else v

            rows[d.isoformat()] = {"srad": num("SRAD"), "tmax": num("TMAX"), "tmin": num("TMIN"), "rain": num("RAIN")}
    return meta, rows


def read_openmeteo_daily(path) -> dict[str, dict]:
    """Open-Meteo archive JSON (wind in m/s) -> {iso date: {...in forcing units...}}."""
    j = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    d = j["daily"]
    out = {}
    for i, day in enumerate(d["time"]):
        td = d["dew_point_2m_mean"][i]
        u = d["wind_speed_10m_mean"][i]
        out[day] = {
            "tmax": d["temperature_2m_max"][i], "tmin": d["temperature_2m_min"][i],
            "srad": d["shortwave_radiation_sum"][i], "rain": d["precipitation_sum"][i],
            "vap": None if td is None else vap_from_dewpoint(td),
            "wind2": None if u is None else wind_to_2m(u),
        }
    return out


def fill_gaps(rows: list[dict], max_gap: int = 3) -> list[str]:
    """Linearly interpolate short gaps of tmin/tmax/irrad/vap/wind (rain gaps -> 0); returns notes. Raises on long gaps."""
    notes = []
    keys = ["tmin_degC", "tmax_degC", "irrad_MJ_m2_d", "vap_hPa", "wind2m_m_s"]
    for k in keys:
        i = 0
        while i < len(rows):
            if rows[i][k] is None:
                j = i
                while j < len(rows) and rows[j][k] is None:
                    j += 1
                if j - i > max_gap or i == 0 or j == len(rows):
                    raise ForcingError(f"gap of {j - i} days in {k} at {rows[i]['date']}")
                a, b = rows[i - 1][k], rows[j][k]
                for n in range(i, j):
                    rows[n][k] = a + (b - a) * (n - i + 1) / (j - i + 1)
                notes.append(f"{k}: {j - i} d interpolated at {rows[i]['date']}")
                i = j
            i += 1
    for r in rows:
        if r["rain_mm"] is None:
            r["rain_mm"] = 0.0
            notes.append(f"rain_mm: missing at {r['date']} set to 0")
    return notes
