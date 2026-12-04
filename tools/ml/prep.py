"""Build the cached fixed-size training/test arrays (npz) for the sim-to-real baseline.

usage: python -I -X utf8 prep.py {synthetic|pheno4d|tomatowur} --out DIR [--synthetic DIR --pheno4d ZIP --tomatowur ZIP]
"""
import argparse
import json
import re
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import IGNORE, normalise, pheno4d_labels, synth_map, tomatowur_labels, voxel_sample  # noqa: E402

DT = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("i", "<f4"), ("id", "<u4"), ("c", "<u2"), ("d", "<u2")])
K_REAL = 4  # independent fixed-size subsets per real cloud


def synth_task(a):
    root, s, crop = a
    f = next(f["path"] for f in s["files"] if f["path"].endswith(".ply"))
    data = Path(root, f).read_bytes()
    end = data.index(b"end_header\n") + len(b"end_header\n")
    arr = np.frombuffer(data, dtype=DT, offset=end)
    xyz = np.stack([arr["x"], arr["y"], arr["z"]], 1)
    lab = synth_map(crop)[np.minimum(arr["c"], 31)]
    p, l, H = normalise(xyz, lab, True)
    rng = np.random.default_rng(int(s["seed"]) * 1000 + int(s["day"]))
    r = voxel_sample(p, l, rng, 1)
    if r is None:
        return None
    dse = s.get("days_since_emergence")
    if dse is None:  # manifests written before F4a: read the sample JSON (ground_truth.days_since_emergence)
        dse = json.loads(Path(root, s["json"]).read_text(encoding="utf-8"))["ground_truth"]["days_since_emergence"]
    return r[0][0], r[1][0], (s["seed"], s["day"], s["split"], s["scanner"], s["variant"], s["scenario"], H, r[2], int(dse))


def real_pheno(a):
    zp, name, crop, plant, day = a
    with zipfile.ZipFile(zp) as z, z.open(name) as f:
        d = pd.read_csv(f, sep=" ", header=None, engine="c").to_numpy()
    lab = pheno4d_labels(crop, d)
    p, l, H = normalise(d[:, :3], lab, True)
    rng = np.random.default_rng(plant * 100 + day)
    r = voxel_sample(p, l, rng, K_REAL)
    return r[0], r[1], (plant, day, H, len(d), r[2])


def real_wur(a):
    zp, plant = a
    with zipfile.ZipFile(zp) as z:
        pc = pd.read_csv(z.open(f"TomatoWUR/point_clouds/{plant}.csv"), engine="c")
        lb = pd.read_csv(z.open(f"TomatoWUR/ann_versions/0-paper-2Dto3D/annotations/{plant}/{plant}_labels.csv"), engine="c")
    assert len(pc) == len(lb), plant
    xyz = pc[["x", "y", "z"]].to_numpy(np.float32) * 1000.0
    lab = tomatowur_labels(lb["semantic"].to_numpy())
    p, l, H = normalise(xyz, lab, False)
    rng = np.random.default_rng(sum(map(ord, plant)))
    r = voxel_sample(p, l, rng, K_REAL)
    return r[0], r[1], (plant, 0, H, len(pc), r[2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what")
    ap.add_argument("--out", required=True)
    ap.add_argument("--synthetic")
    ap.add_argument("--pheno4d")
    ap.add_argument("--tomatowur")
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.what == "synthetic":
        man = json.loads(Path(a.synthetic, "manifest.json").read_text(encoding="utf-8"))
        for crop in ("tomato", "maize"):
            ss = [s for s in man["samples"] if s["crop"] == crop]
            with Pool(a.procs) as pool:
                res = pool.map(synth_task, [(a.synthetic, s, crop) for s in ss], chunksize=16)
            res = [r for r in res if r is not None]
            X = np.stack([r[0] for r in res])
            Y = np.stack([r[1] for r in res])
            m = [r[2] for r in res]
            np.savez_compressed(out / f"synthetic_{crop}.npz", X=X, Y=Y, seed=np.array([q[0] for q in m]),
                                day=np.array([q[1] for q in m]), split=np.array([q[2] for q in m]),
                                scanner=np.array([q[3] for q in m]), variant=np.array([q[4] for q in m]),
                                scenario=np.array([q[5] for q in m]), H=np.array([q[6] for q in m]),
                                nvox=np.array([q[7] for q in m]), dse=np.array([q[8] for q in m]))
            print(crop, X.shape, "ignored frac", float((Y == IGNORE).mean()), flush=True)
    elif a.what == "pheno4d":
        tasks = {"tomato": [], "maize": []}
        with zipfile.ZipFile(a.pheno4d) as z:
            for name in sorted(z.namelist()):
                m = re.match(r"(Tomato|Maize)(\d+)/[TM]\d+_(\d{4})_a\.txt$", name)
                if m:
                    crop = m.group(1).lower()
                    first = 305 if crop == "tomato" else 313
                    tasks[crop].append((a.pheno4d, name, crop, int(m.group(2)), int(m.group(3)) - first + 1))
        for crop, t in tasks.items():
            with Pool(a.procs) as pool:
                res = pool.map(real_pheno, t, chunksize=1)
            np.savez_compressed(out / f"pheno4d_{crop}.npz", X=np.stack([r[0] for r in res]), Y=np.stack([r[1] for r in res]),
                                plant=np.array([r[2][0] for r in res]), day=np.array([r[2][1] for r in res]),
                                H=np.array([r[2][2] for r in res]), npts=np.array([r[2][3] for r in res]),
                                nvox=np.array([r[2][4] for r in res]))
            print(crop, len(res), flush=True)
    else:
        with zipfile.ZipFile(a.tomatowur) as z:
            plants = sorted(Path(n).stem for n in z.namelist() if re.match(r"TomatoWUR/point_clouds/.*\.csv$", n))
        with Pool(min(a.procs, 2)) as pool:
            res = pool.map(real_wur, [(a.tomatowur, p) for p in plants], chunksize=1)
        np.savez_compressed(out / "tomatowur_tomato.npz", X=np.stack([r[0] for r in res]), Y=np.stack([r[1] for r in res]),
                            plant=np.array(plants), H=np.array([r[2][2] for r in res]), npts=np.array([r[2][3] for r in res]),
                            nvox=np.array([r[2][4] for r in res]))
        print("tomatowur", len(res))


if __name__ == "__main__":
    main()
