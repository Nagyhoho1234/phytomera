"""Analyse pilot_results.json (pilot.py) into pilot_summary.json: budgets (first step within 0.005 of the curve max) and the
2048-vs-4096 comparison (threshold 0.01 validation mIoU, plan 3.7).

usage: pilot_analyze.py pilot_results.json pilot_summary.json
"""
import json
import sys
from pathlib import Path

import numpy as np


def first_within(curve, key, tol=0.005):
    vals = [(c["step"], c[key]) for c in curve]
    mx = max(v for _, v in vals)
    return next(s for s, v in vals if v >= mx - tol), mx


def main():
    res = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    runs = {r["name"]: r for r in res["runs"]}
    out = {"meta": res["meta"], "wall_s": res.get("wall_s"), "gpu": res.get("gpu")}
    full = res["meta"]["steps_curve"]
    # budgets from the long curves
    budgets = {}
    for name, r in runs.items():
        if "curve" in name and "curve" in r["name"]:
            c = r["curve"]
            b_plant, mx_plant = first_within(c, "dev_plant_miou")
            b_miou, mx_miou = first_within(c, "dev_miou")
            tail = c[-3:]
            budgets[name] = {"budget_plant_miou": b_plant, "max_plant_miou": round(mx_plant, 4), "budget_miou": b_miou,
                             "max_miou": round(mx_miou, 4), "final_plant_miou": round(c[-1]["dev_plant_miou"], 4),
                             "final_miou": round(c[-1]["dev_miou"], 4), "last3_plant_miou": [round(t["dev_plant_miou"], 4) for t in tail],
                             "s_per_step": r["s_per_step"]}
            if "synth_val_miou" in c[0]:
                b_sv, mx_sv = first_within(c, "synth_val_miou")
                budgets[name].update(budget_synth_val=b_sv, max_synth_val=round(mx_sv, 4))
    out["budgets_from_curves"] = budgets
    # 2048 vs 4096
    cmp_ = {}
    for crop_arm in ("R", "S0"):
        for s in (0, 1):
            a, b = runs.get(f"{crop_arm}_N2048_s{s}_curve{full}"), runs.get(f"{crop_arm}_N4096_s{s}_curve{full}")
            if not (a and b):
                continue
            ca, cb = a["curve"], b["curve"]
            d = {}
            for key in ("dev_miou", "dev_plant_miou"):
                va = np.array([c[key] for c in ca])
                vb = np.array([c[key] for c in cb])
                d[key] = {"final_2048": round(float(va[-1]), 4), "final_4096": round(float(vb[-1]), 4),
                          "final_diff_4096_minus_2048": round(float(vb[-1] - va[-1]), 4),
                          "max_2048": round(float(va.max()), 4), "max_4096": round(float(vb.max()), 4),
                          "max_diff": round(float(vb.max() - va.max()), 4),
                          "mean_last5_diff": round(float((vb[-5:] - va[-5:]).mean()), 4),
                          "mean_curve_diff": round(float((vb - va).mean()), 4)}
            cmp_[f"{crop_arm}_s{s}"] = d
    out["n2048_vs_n4096"] = cmp_
    real_diffs = [v["dev_miou"]["final_diff_4096_minus_2048"] for k, v in cmp_.items() if k.startswith("R")]
    syn_diffs = [v["dev_miou"]["final_diff_4096_minus_2048"] for k, v in cmp_.items() if k.startswith("S0")]
    out["parity"] = {"threshold_miou": 0.01,
                     "real_mean_final_diff": round(float(np.mean(real_diffs)), 4) if real_diffs else None,
                     "real_worst_final_diff": round(float(max(real_diffs)), 4) if real_diffs else None,
                     "synth_final_diff": round(float(np.mean(syn_diffs)), 4) if syn_diffs else None,
                     "within_threshold_real": bool(real_diffs and max(real_diffs) <= 0.01),
                     "within_threshold_synth": bool(syn_diffs and max(syn_diffs) <= 0.01)}
    # short full-schedule verification
    ver = {}
    for name, r in runs.items():
        if "_steps" in name:
            c = r["curve"][-1]
            ver[name] = {"steps": r["steps"], "dev_miou": round(c["dev_miou"], 4), "dev_plant_miou": round(c["dev_plant_miou"], 4)}
    out["short_schedule_verification"] = ver
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
