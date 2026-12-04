"""Dwarf tomato chamber calibration (Righini 2026 protocol) and held-out evaluation for yield model Y.

Protocol [D, mirrors A2-030 pp. 8-9 with five fitted parameters per cultivar]:
  stage 1  folder 1 only:    rg_fruit, T_Sum^Final          (Righini: best fit on dataset 1)
  stage 2  folders 1-4:      T_Base_24, T_Opt2_24, T_Max_24 (Righini: 24 h cardinals fitted to datasets 1-4;
                              T_Opt1_24 = 18 stays as published)
Fixed [M] from Righini Table 4/5: development coefficients (Righini derived them from the FGP of folders 1-4), T_sum^Need,
SLA, LAI_max, density and initial states.  Optimiser: scipy differential evolution, fixed seeds, deferred updating.
Objective: mean over folders of RRMSE of cumulative dry fruit yield at the harvest dates inside the climate record.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import differential_evolution

from . import dwarf_data as D
from .common import OUT_DIR, PARAM_DIR, find_exe, metrics, run_model
from .protocol import FitData, freeze, log_heldout_look, require_frozen

SEED = 20261204
BOUNDS = {  # [D] rg_fruit spans Vanthoor 0.328 .. 2x Righini; cardinals: Vanthoor Fig. 3.3 and Righini Table 4 widened by ~4 degC
    "rg_fruit": (0.15, 1.20),
    "t_sum_final": (900.0, 2400.0),
    "t_base_24": (9.0, 17.0),
    "t_opt2_24": (19.0, 28.0),
    "t_max_24": (27.0, 36.0),
}
STAGE1 = ("rg_fruit", "t_sum_final")
STAGE2 = ("t_base_24", "t_opt2_24", "t_max_24")
FORCING_DIR = OUT_DIR / "forcing"


class Runner:
    """Model runs for dwarf folders; hourly forcing files are written once per (folder, cultivar)."""

    def __init__(self, workers: int = 8):
        self.exe = find_exe()
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self.custody = D.verify_custody()
        self.factor = D.par_factor()  # from calibration folders 1-4 only
        self._cache: dict = {}
        FORCING_DIR.mkdir(parents=True, exist_ok=True)

    def case(self, dataset: str, color: str) -> dict:
        key = (dataset, color)
        if key not in self._cache:
            s = D.build_series(dataset, color, self.factor)
            fp = FORCING_DIR / f"dwarf_{dataset}_{color}.csv"
            D.write_forcing_csv(s, fp, {
                "site": "WUR Bleiswijk vertical-farm chamber (Righini et al. 2026)",
                "source": f"4TU doi 10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c folder Dataset{dataset}_{D.FOLDER_COLOR[color]}",
                "licence": "CC BY 4.0 (4TU.ResearchData); derived hourly forcing",
                "par_factor": f"{self.factor:.4f} umol PAR per W m-2 of Rad_in [D] (nominal DLI of folders 1-4)",
                "gap_fill": "linear interpolation of missing hourly values",
            })
            s["forcing"] = fp
            self._cache[key] = s
        return self._cache[key]

    @staticmethod
    def initial(color: str, t_can_sum: float | None = None) -> dict:
        i = D.INITIAL[color]
        return {"c_leaf_mg_m2": i["c_leaf"], "c_stem_mg_m2": i["c_stem"],
                "t_can_sum_degC_d": i["t_can_sum"] if t_can_sum is None else t_can_sum}

    def simulate(self, case: dict, params_yaml: Path, overrides: dict | None = None, init: dict | None = None,
                 n_plants: float = D.DENSITY, lai_max: float = D.LAI_MAX) -> list[dict]:
        return run_model(self.exe, params_yaml, case["forcing"], case["n_days"], n_plants, lai_max,
                         init or self.initial(case["color"]), overrides)

    @staticmethod
    def cum_dm(frames: list[dict]) -> np.ndarray:
        return np.array([f["DM_Har_g_m2"] for f in frames]) / 1000.0  # kg DM m-2, per model day

    @staticmethod
    def score(case: dict, sim_cum: np.ndarray, obs_key: str = "obs_cum_dm") -> dict:
        return metrics(case[obs_key], sim_cum[case["obs_day_index"] - 1])


def set_path(color: str, kind: str = "righini2026") -> Path:
    return PARAM_DIR / f"{kind}_{D.CULTIVAR[color].lower()}.yaml"


def make_objective(run: Runner, fd: FitData, color: str, base_yaml: Path, ids, free: tuple[str, ...], fixed: dict):
    for i in ids:  # guard + audit trail: only calibration ids may be requested
        fd.get(i)
    cases = {i: run.case(i, color) for i in ids}

    def obj(x):
        ov = {**fixed, **dict(zip(free, map(float, x)))}
        if "t_max_24" in ov and "t_opt2_24" in ov and ov["t_max_24"] < ov["t_opt2_24"] + 2.0:
            return 1e3 + (ov["t_opt2_24"] + 2.0 - ov["t_max_24"])  # keeps the trapezoid valid (plateau/ramp order)
        tot = []
        for i in ids:
            m = run.score(cases[i], run.cum_dm(run.simulate(cases[i], base_yaml, ov)))
            tot.append(m["rrmse_pct"] if np.isfinite(m["rrmse_pct"]) else 1e3)
        return float(np.mean(tot))

    return obj


def de_fit(obj, free, seed, pool, maxiter, popsize) -> dict:
    t0 = time.time()
    res = differential_evolution(obj, [BOUNDS[n] for n in free], seed=seed, maxiter=maxiter, popsize=popsize,
                                 tol=1e-4, atol=1e-3, updating="deferred", workers=pool.map, polish=False,
                                 init="sobol", mutation=(0.5, 1.0), recombination=0.7)
    return {"x": dict(zip(free, map(float, res.x))), "rrmse_mean_pct": float(res.fun), "nfev": int(res.nfev),
            "nit": int(res.nit), "message": str(res.message), "seconds": round(time.time() - t0, 1)}


def calibrate_cultivar(run: Runner, color: str, maxiter: int, popsize: int) -> dict:
    fd = FitData("dwarf", D.CAL_IDS, D.HOLDOUT_IDS, loader=lambda i: i)
    cv = D.CULTIVAR[color]
    base = set_path(color)
    r1 = de_fit(make_objective(run, fd, color, base, ("1",), STAGE1, {}), STAGE1, SEED, run.pool, maxiter, popsize)
    r2 = de_fit(make_objective(run, fd, color, base, D.CAL_IDS, STAGE2, dict(r1["x"])), STAGE2, SEED + 1, run.pool,
                maxiter, popsize)
    fitted = {**r1["x"], **r2["x"]}
    return freeze("dwarf", cv, fitted, fd, {
        "optimiser": "scipy.optimize.differential_evolution (init=sobol, deferred updating, polish off)", "seed": SEED,
        "bounds": {k: list(v) for k, v in BOUNDS.items()}, "maxiter": maxiter, "popsize": popsize,
        "stage1": {"ids": ["1"], "params": list(STAGE1), **r1},
        "stage2": {"ids": list(D.CAL_IDS), "params": list(STAGE2), **r2},
        "objective": "mean over folders of RRMSE (%) of cumulative dry fruit yield at harvest dates inside the climate record",
        "n_fitted_parameters": len(fitted), "par_factor_umol_per_W": run.factor,
        "custody_archive_sha256": run.custody["archive_sha256"],
    })


def evaluate(run: Runner, color: str, params_yaml: Path, ids, overrides=None, obs_key="obs_cum_dm", init=None) -> dict:
    out = {}
    for i in ids:
        c = run.case(i, color)
        sim = run.cum_dm(run.simulate(c, params_yaml, overrides, init))
        m = run.score(c, sim, obs_key)
        m["sim_series_kg_m2"] = [float(x) for x in sim[c["obs_day_index"] - 1]]
        m["sim_daily_kg_m2"] = [round(float(x), 5) for x in sim]
        m["obs_day_index"] = [int(k) for k in c["obs_day_index"]]
        m["obs_series_kg_m2"] = [float(x) for x in c[obs_key]]
        m["obs_dates"] = [d.isoformat() for d in c["obs_dates"]]
        m["n_obs_total"] = c["n_obs_total"]
        m["n_days_climate"] = c["n_days"]
        out[i] = m
    return out


def evaluate_heldout(run: Runner, record: dict, color: str, params_yaml: Path, fitted_now: dict, ids=D.HOLDOUT_IDS) -> dict:
    require_frozen(record, fitted_now)  # refuses if the parameters changed after the freeze
    log_heldout_look(record, ids)
    return evaluate(run, color, params_yaml, ids)
