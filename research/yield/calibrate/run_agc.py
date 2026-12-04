"""AGC indeterminate-tomato test: calibrate on the Reference compartment, test on the team compartments.

    python -I -X utf8 research/yield/calibrate/run_agc.py --stage cal      [--variant fixed_lai|free_lai]
    python -I -X utf8 research/yield/calibrate/run_agc.py --stage heldout

Primary variant `fixed_lai` fits two parameters [C]: rg_fruit and T_CanSum0 (generative phase at planting).  LAI_max is fixed
at 3.0 [E] (Vanthoor's validations 2.85-3.5, M02 Table 3.3 p. 68; unobserved in the AGC files).  Reason, recorded BEFORE the
held-out compartments were scored: the first three-parameter fit (rg_fruit, LAI_max, T_CanSum0) drove LAI_max and T_CanSum0 to
their bounds (LAI_max 1.51, T_CanSum0 -300) to cancel a 45 % over-prediction of the default set, i.e. it used canopy size to absorb
an error that is not about canopy size.  That fit is kept as the `free_lai` sensitivity variant (LAI_max in 1.5-4.5).
Other fixed values: every other Vanthoor 2011 value [M]; initial pools [E] (LAI0 0.4, stem = 0.66 leaf as in M02 p. 69); stems m-2
by date from CropParameters (forcing column n_plants_m2); fruit DMC = measured compartment mean [D].
Hold-out compartments AICU, Automatoes, Digilog, IUACAAS; TheAutomators is comparison-only (Fink 2023), never fitted.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from scipy.optimize import differential_evolution  # noqa: E402

from calibrate import agc_data as A  # noqa: E402
from calibrate.common import (BASE_PARAMS, OUT_DIR, PARAM_DIR, find_exe, load_base_params, metrics, node, run_model,  # noqa: E402
                              sha256_file, write_param_set)
from calibrate.protocol import FitData, freeze, log_heldout_look, require_frozen  # noqa: E402

SEED = 20261205
BOUNDS = {"rg_fruit": (0.15, 1.2), "lai_max": (1.5, 4.5), "t_can_sum0": (-900.0, 600.0)}
LAI_MAX_FIXED = 3.0
LAI0, SLA = 0.4, 2.66e-5
DATASET = "AGC2-Axiany-Reference (CC0, Bleiswijk 2019-20)"
FORCING_DIR = OUT_DIR / "forcing"
FINK = {"TheAutomators_final_fw_kg_m2_read_off": 14.0, "reduced_TOMGRO_minus_data_kg_m2": 2.0,
        "SIMPLE_minus_data_kg_m2": -4.0, "source": "M01 Fink 2023 Fig. 1 (p. 4), figure read-off; no RMSE printed"}
VARIANTS = {
    "fixed_lai": {"names": ("rg_fruit", "t_can_sum0"), "yaml": "agc_axiany_reference_c4.yaml", "json": "agc_calibration.json"},
    "free_lai": {"names": ("rg_fruit", "lai_max", "t_can_sum0"), "yaml": "agc_axiany_reference_c4_freelai.yaml",
                 "json": "agc_calibration_freelai.json"},
}


class AgcRunner:
    def __init__(self, workers=10):
        self.exe = find_exe()
        self.pool = ThreadPoolExecutor(max_workers=workers)
        self._c = {}
        FORCING_DIR.mkdir(parents=True, exist_ok=True)

    def case(self, comp):
        if comp not in self._c:
            s = A.build(comp)
            fp = FORCING_DIR / f"agc_{comp}.csv"
            A.write_forcing_csv(s, fp)
            s["forcing"] = fp
            self._c[comp] = s
        return self._c[comp]

    def simulate(self, comp, params_yaml, overrides=None, lai_max=LAI_MAX_FIXED, t_can_sum0=0.0):
        c = self.case(comp)
        init = {"c_leaf_mg_m2": LAI0 / SLA, "c_stem_mg_m2": 0.66 * LAI0 / SLA, "t_can_sum_degC_d": t_can_sum0}
        fr = run_model(self.exe, params_yaml, c["forcing"], c["n_days"], 2.5, lai_max, init, overrides)
        return np.array([f["DM_Har_g_m2"] for f in fr]) / 1000.0

    def score(self, comp, sim):
        c = self.case(comp)
        m = metrics(c["obs_cum_dm"], sim[c["obs_day_index"] - 1])
        m["sim_series_kg_m2"] = [float(x) for x in sim[c["obs_day_index"] - 1]]
        m["obs_series_kg_m2"] = [float(x) for x in c["obs_cum_dm"]]
        m["obs_day_index"] = [int(k) for k in c["obs_day_index"]]
        m["sim_daily_kg_m2"] = [round(float(x), 5) for x in sim]
        m["dmc"] = c["dmc"]
        m["obs_final_fw_kg_m2"] = float(c["obs_cum_fw"][-1])
        m["sim_final_fw_kg_m2"] = float(sim[c["obs_day_index"][-1] - 1] / c["dmc"])
        return m


def stage_cal(args) -> int:
    var = VARIANTS[args.variant]
    names = var["names"]
    run = AgcRunner(args.workers)
    fd = FitData("agc", A.CAL, A.HOLDOUT + A.COMPARISON_ONLY, loader=lambda i: i)
    fd.get("Reference")
    run.case("Reference")

    def unpack(x):
        v = dict(zip(names, map(float, x)))
        return v["rg_fruit"], v.get("lai_max", LAI_MAX_FIXED), v["t_can_sum0"]

    def obj(x):
        rg, lai, ts0 = unpack(x)
        m = run.score("Reference", run.simulate("Reference", BASE_PARAMS, {"rg_fruit": rg}, lai, ts0))
        return m["rrmse_pct"] if np.isfinite(m["rrmse_pct"]) else 1e3

    t0 = time.time()
    res = differential_evolution(obj, [BOUNDS[n] for n in names], seed=SEED, maxiter=args.maxiter, popsize=args.popsize,
                                 tol=1e-4, atol=1e-3, updating="deferred", workers=run.pool.map, polish=False, init="sobol")
    fitted = dict(zip(names, map(float, res.x)))
    at_bound = [n for n in names if min(abs(fitted[n] - BOUNDS[n][0]), abs(fitted[n] - BOUNDS[n][1])) < 0.01 * (BOUNDS[n][1] - BOUNDS[n][0])]
    rec = freeze("agc", f"Axiany-Reference-{args.variant}", fitted, fd, {
        "variant": args.variant, "optimiser": "scipy.optimize.differential_evolution (init=sobol, deferred updating, polish off)",
        "seed": SEED, "bounds": {k: list(BOUNDS[k]) for k in names}, "rrmse_reference_pct": float(res.fun), "nfev": int(res.nfev),
        "params_at_bound": at_bound, "lai_max_fixed": None if "lai_max" in names else LAI_MAX_FIXED,
        "seconds": round(time.time() - t0, 1), "initial_states": {"lai0": LAI0, "c_stem_over_c_leaf": 0.66, "conf": "E"},
        "objective": "RRMSE (%) of cumulative harvested dry matter of the Reference compartment at the harvest dates",
        "file_sha256": run.case("Reference")["file_sha256"]})
    rg, lai, ts0 = unpack([fitted[n] for n in names])
    _, base = load_base_params()
    n = dict(base)
    n["rg_fruit"] = node(rg, "mg CH2O m-2 s-1", "C", DATASET, None, "Reference compartment only; seeded DE research/yield/calibrate/run_agc.py; Vanthoor 0.328 [M]")
    if "lai_max" in names:
        n["lai_max"] = node(lai, "m2 m-2", "C", DATASET, None, "free_lai SENSITIVITY variant, Reference compartment only; may sit at a bound")
    else:
        n["lai_max"] = node(LAI_MAX_FIXED, "m2 m-2", "E", "M02", 68, "[E] management input, unobserved in the AGC files; Vanthoor's grower validations use 2.85-3.5 (M02 Table 3.3 p. 68)")
    n["n_plants"] = node(2.5, "plants m-2", "D", "AGC CropParameters", None, "default only; stems m-2 are supplied by the forcing column n_plants_m2 [D]")
    hdr = [f"C4 calibrated indeterminate (Axiany) set, variant {args.variant}, AGC 2nd edition Reference compartment only [C].",
           f"T_CanSum0 = {ts0:.1f} degC d ([C], initial state) belongs in the run spec: see examples/yield/scenarios/dutch_agc_reference_*.json.",
           "Held-out compartments AICU, Automatoes, Digilog, IUACAAS and comparison-only TheAutomators were never used in fitting."]
    ypath = PARAM_DIR / var["yaml"]
    rec["params_file"] = f"data/params/yield/tomato/{var['yaml']}"
    rec["params_file_sha256"] = write_param_set(ypath, "vanthoor2011-agc-axiany", hdr, n)
    rec["reference_metrics"] = run.score("Reference", run.simulate("Reference", ypath, None, lai, ts0))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / var["json"]).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    print(args.variant, fitted, "RRMSE Reference", res.fun, "at bound:", at_bound)
    return 0


def stage_heldout(args) -> int:
    run = AgcRunner(args.workers)
    out = {"calibrated": {}, "free_lai": {}, "vanthoor_default": {}, "fink2023": FINK}
    for key, vname in (("calibrated", "fixed_lai"), ("free_lai", "free_lai")):
        var = VARIANTS[vname]
        rec = json.loads((OUT_DIR / var["json"]).read_text(encoding="utf-8"))
        ypath = PARAM_DIR / var["yaml"]
        if sha256_file(ypath) != rec["params_file_sha256"]:
            raise SystemExit(f"{ypath.name} changed after calibration; refusing the held-out evaluation")
        fitted = rec["fitted"]
        require_frozen(rec, fitted)
        log_heldout_look(rec, A.HOLDOUT + A.COMPARISON_ONLY)
        lai = fitted.get("lai_max", LAI_MAX_FIXED)
        for comp in A.CAL + A.HOLDOUT + A.COMPARISON_ONLY:
            out[key][comp] = run.score(comp, run.simulate(comp, ypath, None, lai, fitted["t_can_sum0"]))
        out[f"{key}_fitted"] = fitted
        out[f"{key}_at_bound"] = rec["params_at_bound"]
    for comp in A.CAL + A.HOLDOUT + A.COMPARISON_ONLY:
        out["vanthoor_default"][comp] = run.score(comp, run.simulate(comp, BASE_PARAMS, None, LAI_MAX_FIXED, 0.0))
    out["fitted"] = out["calibrated_fitted"]
    (OUT_DIR / "agc_results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for comp, m in out["calibrated"].items():
        print(comp, round(m["rrmse_pct"], 1), round(m["re_final_pct"], 1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["cal", "heldout"], required=True)
    ap.add_argument("--variant", choices=list(VARIANTS), default="fixed_lai")
    ap.add_argument("--maxiter", type=int, default=40)
    ap.add_argument("--popsize", type=int, default=15)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args(argv)
    return stage_cal(a) if a.stage == "cal" else stage_heldout(a)


if __name__ == "__main__":
    raise SystemExit(main())
