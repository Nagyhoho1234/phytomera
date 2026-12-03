"""Generate the C2 verification forcings and run specs for the Vanthoor yield model Y.

Writes into examples/yield/: forcing/*.csv (hourly forcing CSV v1) and run-spec JSON files for
  * Adams chambers (M02 p. 69, 73): adams_{14,18,22,26}C.json
  * diurnal scenarios (M02 pp. 69-70, Fig. 3.4): diurnal_<family>_<id>_{460,920}.json
  * synthetic spring greenhouse demonstrations (not data, [E]): greenhouse_spring*.json
Deterministic: no RNG.  Run:  python -I -X utf8 make_scenarios.py [--out <examples/yield dir>]
Paper content is data; every choice not printed in the thesis is marked [D].
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent.parent.parent / "examples" / "yield"

PARAMS_REL = "../../data/params/yield/tomato/vanthoor2011.yaml"
TEMPLATE_REL = "../../data/crops/tomato/tomato.yaml"
HEADER = "datetime_local,t_canopy_degC,par_above_canopy_umol_m2_s,co2_ppm\n"

# Fig. 3.4 trajectories [M02 p. 70]: (family, id, reference T, day max D, night min N)
DIURNAL = (
    [("tnight", f"D25N{n:02d}", 20.0, 25.0, float(n)) for n in (20, 15, 10, 5, 0)]
    + [("tday", f"D{d}N15", 20.0, float(d), 15.0) for d in (25, 30, 35, 40)]
    + [("tmean", f"M{m}", float(m), m + 3.0, m - 3.0) for m in (14, 18, 22, 26)]
    + [("tdif", f"D{d}N{n:02d}", 20.0, float(d), float(n)) for d, n in ((15, 25), (20, 20), (25, 15), (30, 10), (35, 5))]
)


def sine_phase(hour: float) -> float:
    """s in [-1, 1]; positive 06:00-18:00 (day), negative at night [D: day = 12 h centred on noon]."""
    return math.sin(2.0 * math.pi * (hour - 6.0) / 24.0)


def temp_traj(hour: float, ref: float, d: float, n: float) -> float:
    s = sine_phase(hour)
    return ref + (d - ref) * s if s >= 0 else ref + (ref - n) * s


def write_cycle_csv(path: Path, rows, par_absorbed: bool, note: str) -> None:
    col = "par_canopy_absorbed_umol_m2_s" if par_absorbed else "par_above_canopy_umol_m2_s"
    lines = [
        f"# source: {note}",
        "# licence: synthetic, CC0",
        "# tz: none (idealised day)",
        "# cycle: true",
        f"datetime_local,t_canopy_degC,{col},co2_ppm",
    ]
    base = dt.datetime(2000, 1, 1)
    for minutes, t, par, co2 in rows:
        ts = base + dt.timedelta(minutes=minutes)
        lines.append(f"{ts.isoformat()},{t:.6f},{par:.6f},{co2:g}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def spec(name: str, forcing: str, days: int, n_plants: float, lai_max: float, initial: dict, cycle: bool, note: str) -> dict:
    return {
        "run_spec_version": 2,
        "template": TEMPLATE_REL,
        "model_profile": {"id": "yield-vanthoor", "version": 1},
        "scenario_info": {"name": name, "note": note},
        "hourly_weather_file": f"forcing/{forcing}",
        "yield": {
            "coupling": "standalone",
            "params": PARAMS_REL,
            "n_plants_m2": n_plants,
            "lai_max": lai_max,
            "days": days,
            "cycle_forcing": cycle,
            "initial": initial,
        },
    }


def write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8", newline="\n")


def adams(out: Path) -> list[str]:
    names = []
    for temp in (14, 18, 22, 26):
        rows = []
        for h in range(24):  # 12 h light 315 umol m-2 s-1 above canopy, constant T, 1000 ppm [M02 p. 69]
            rows.append((h * 60, float(temp), 315.0 if 6 <= h < 18 else 0.0, 1000))
        write_cycle_csv(out / "forcing" / f"adams_{temp}C.csv", rows, False, "Adams et al. 2001 chamber set-points as printed in M02 p. 69")
        name = f"adams_{temp}C"
        write_json(
            out / f"{name}.json",
            spec(
                name, f"adams_{temp}C.csv", 161, 2.2, 2.5,
                {"c_leaf_mg_m2": 3800.0, "c_stem_mg_m2": 2500.0, "t_can_sum_degC_d": -550.0},
                True,
                "V1: Adams chamber 21 d after sowing to week 26 (161 d); LAI0 0.1, C_Leaf0 3.8e3, C_Stem0 2.5e3, "
                "T_CanSum0 -550 [M02 p. 69]; n_Plants 2.2 is a [D] choice (simulation density not printed)",
            ),
        )
        names.append(name)
    return names


def diurnal(out: Path) -> list[str]:
    names = []
    step = 10  # minutes; value at mid-interval, held over the interval
    for family, tid, ref, d, n in DIURNAL:
        for amp in (460, 920):
            rows = []
            for k in range(0, 24 * 60, step):
                hour = (k + step / 2) / 60.0
                par = amp * math.sin(math.pi * (hour - 6.0) / 12.0) if 6.0 <= hour <= 18.0 else 0.0
                rows.append((k, temp_traj(hour, ref, d, n), max(par, 0.0), 370))
            fname = f"diurnal_{family}_{tid}_{amp}"
            write_cycle_csv(
                out / "forcing" / f"{fname}.csv", rows, True,
                f"Fig. 3.4 trajectory {family} {tid} (ref {ref:g}, D {d:g}, N {n:g}), 12 h sine PAR amplitude {amp}, 370 ppm; M02 pp. 69-70",
            )
            write_json(
                out / f"{fname}.json",
                spec(
                    fname, f"{fname}.csv", 100, 2.5, 2.5,
                    {"c_leaf_mg_m2": 40000.0, "c_stem_mg_m2": 30000.0, "t_can_sum_degC_d": 1035.0},
                    True,
                    "V2: 100 d fully generative; harvest rate = DM_Har(day 100) - DM_Har(day 93); PAR_Can fed as absorbed [D]; "
                    "T_CanSum0 1035 and Grower A pools are [D] (not printed) [M02 pp. 68-70]",
                ),
            )
            names.append(fname)
    return names


def greenhouse(out: Path) -> list[str]:
    """Synthetic 120-day spring greenhouse, outside global radiation x tau_Gh 0.78 (Eq. 9.19).  [E] demonstration only."""
    names = []
    start = dt.datetime(2026, 3, 1)
    for name, shift in (("greenhouse_spring", 0.0), ("greenhouse_spring_cooler", -4.0)):
        lines = [
            "# source: synthetic spring weather for a demonstration run [E], not measured data",
            "# licence: synthetic, CC0",
            "# tz: Europe/Budapest (informational)",
            "# transmission: 0.78",
            "datetime_local,t_air_degC,global_rad_out_w_m2,co2_ppm",
        ]
        for day in range(120):
            peak = 350.0 + 450.0 * day / 119.0  # W m-2 noon global radiation, rising March -> June
            tmean_out = 6.0 + 12.0 * day / 119.0
            for h in range(24):
                ts = start + dt.timedelta(days=day, hours=h)
                s = max(0.0, math.sin(math.pi * (h + 0.5 - 6.0) / 12.0)) if 6 <= h < 18 else 0.0
                rad = peak * s
                # prescribed setpoint band: heating floor / ventilation ceiling around a daily sine [D]
                t_out = tmean_out + 5.0 * math.sin(2 * math.pi * (h + 0.5 - 9.0) / 24.0)
                t_in = min(max(t_out + 6.0 * (rad / 800.0) + 8.0, 18.0), 26.0) + shift
                lines.append(f"{ts.isoformat()},{t_in:.4f},{rad:.4f},800")
        (out / "forcing" / f"{name}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        write_json(
            out / f"{name}.json",
            spec(
                name, f"{name}.csv", 120, 2.5, 3.0,
                {"c_leaf_mg_m2": 40000.0, "c_stem_mg_m2": 30000.0, "t_can_sum_degC_d": -300.0},
                False,
                "Synthetic demonstration [E]: spring greenhouse 120 d, T clamped to a setpoint band (18-26 degC"
                + (", shifted -4 degC" if shift else "")
                + "), 800 ppm CO2; not a validation case",
            ),
        )
        names.append(name)
    return names


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    out = args.out
    (out / "forcing").mkdir(parents=True, exist_ok=True)
    made = adams(out) + diurnal(out) + greenhouse(out)
    print(f"wrote {len(made)} scenarios into {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
