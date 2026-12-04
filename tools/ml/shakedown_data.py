"""ENGINEERING SHAKEDOWN data builder. Not a result, not scientific data.

Builds a self-contained data_dir for a shakedown of the A5 pipeline that never touches the held-out real clouds (Pheno4D,
TomatoWUR). From the synthetic cache only it writes:
  * synthetic_<crop>.npz (+ the H3 ablation names synthetic_tomato_v1/_v1L/_v1LD.npz) as hard links or copies;
  * pheno4d_<crop>.npz and tomatowur_tomato.npz STAND-INS: synthetic *val* clouds regrouped as "plants" (one stand-in plant =
    one (synthetic seed, variant) pair, K clouds per day), so every code path that reads the real caches (Data, preflight,
    R/M/F arms, T0 baselines, per-cloud confusion, paired bootstrap) is exercised on synthetic val only.
Every npz carries `standin_note`; <out>/ENGINEERING_SHAKEDOWN.json states: engineering shakedown, v1-model data, not a result.

usage: python -I -X utf8 shakedown_data.py --src C:/cropsim_work/ml-cache-v2 --out C:/cropsim_work/a5_shakedown/data
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

NOTE = "engineering shakedown, v1-model data, not a result"
REFUSE = ("pheno4d", "tomatowur")  # held-out real data: never opened by this tool


def _link_or_copy(src, dst):
    dst = Path(dst)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def make_standin(syn, groups, k, max_days, seed=0):
    """Regroup synthetic clouds into stand-in 'plants'. syn: dict of arrays (needs split, seed, variant, day, X, Y, H, nvox).
    groups: list of (synthetic seed, variant) pairs, one per stand-in plant (ids 1..len). Only split == 'val' is used.
    Returns dict with X (M,K,N,3), Y, plant, day, H, nvox, npts, standin_note."""
    rng = np.random.default_rng(seed)
    val = syn["split"] == "val"
    xs, ys, plant, day, H, nv = [], [], [], [], [], []
    for pid, (s, v) in enumerate(groups, 1):
        g = val & (syn["seed"] == s) & (syn["variant"] == v)
        days = [d for d in np.unique(syn["day"][g]) if (g & (syn["day"] == d)).sum() >= k]
        if len(days) > max_days:
            days = [days[i] for i in np.linspace(0, len(days) - 1, max_days).round().astype(int)]
        for d in days:
            idx = np.flatnonzero(g & (syn["day"] == d))
            idx = np.sort(rng.choice(idx, k, replace=False))
            xs.append(syn["X"][idx]); ys.append(syn["Y"][idx])
            plant.append(pid); day.append(int(d)); H.append(float(syn["H"][idx].mean())); nv.append(int(syn["nvox"][idx].min()))
    if not xs:
        raise ValueError("no stand-in clouds could be formed")
    return {"X": np.stack(xs), "Y": np.stack(ys), "plant": np.array(plant), "day": np.array(day), "H": np.array(H),
            "nvox": np.array(nv), "npts": np.array(nv), "standin_note": np.array(NOTE)}


def build(src, out, crops=("tomato", "maize"), k=4, max_days=10):
    src, out = Path(src), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for crop in crops:
        f = src / f"synthetic_{crop}.npz"
        if any(r in f.name.lower() for r in REFUSE):
            raise ValueError(f"refusing {f}")
        _link_or_copy(f, out / f.name)
        made.append(f.name)
        if crop == "tomato":
            for extra in ("v1", "v1L", "v1LD"):
                _link_or_copy(f, out / f"synthetic_tomato_{extra}.npz")
                made.append(f"synthetic_tomato_{extra}.npz")
        syn = dict(np.load(f))
        pairs = sorted({(int(s), str(v)) for s, v, sp in zip(syn["seed"], syn["variant"], syn["split"]) if sp == "val"})
        if len(pairs) < 11:
            raise ValueError(f"{crop}: only {len(pairs)} (seed, variant) val groups, need 11")
        rng = np.random.default_rng(1)
        pairs = [pairs[i] for i in rng.permutation(len(pairs))]
        p4 = make_standin(syn, pairs[:7], k, max_days)
        np.savez(out / f"pheno4d_{crop}.npz", **p4)
        made.append(f"pheno4d_{crop}.npz")
        if crop == "tomato":
            wur = make_standin(syn, pairs[7:11], k, 2)
            np.savez(out / "tomatowur_tomato.npz", **wur)
            made.append("tomatowur_tomato.npz")
    (out / "ENGINEERING_SHAKEDOWN.json").write_text(json.dumps(
        {"label": NOTE, "src": str(src), "files": made,
         "note": "pheno4d_*/tomatowur_* are synthetic-val stand-ins; no held-out real data was read."}, indent=1), encoding="utf-8")
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--crops", default="tomato,maize")
    a = ap.parse_args()
    print(NOTE)
    print(build(a.src, a.out, tuple(a.crops.split(","))))


if __name__ == "__main__":
    sys.exit(main())
