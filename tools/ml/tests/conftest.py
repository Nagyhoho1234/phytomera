import os
import sys
from pathlib import Path

import numpy as np
import pytest

os.environ.setdefault("CROPSIM_DEVICE", "cpu")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
torch = pytest.importorskip("torch")
torch.set_num_threads(2)

N = 64


def make_cloud(rng, n=N):
    """Tiny plant-like cloud: soil disc (class 0), thin stem (1), leaf blobs higher up (2)."""
    soil = np.c_[rng.uniform(-1, 1, (n // 4, 2)), rng.normal(0, 0.01, n // 4)]
    stem = np.c_[rng.normal(0, 0.02, (n // 4, 2)), rng.uniform(0, 0.6, n // 4)]
    leaf = np.c_[rng.normal(0, 0.4, (n - 2 * (n // 4), 2)), rng.uniform(0.3, 0.9, n - 2 * (n // 4))]
    X = np.concatenate([soil, stem, leaf]).astype(np.float32)
    Y = np.r_[np.zeros(len(soil)), np.ones(len(stem)), np.full(len(leaf), 2)].astype(np.uint8)
    return X, Y


def make_set(rng, m, k=None):
    xs, ys = zip(*[make_cloud(rng) for _ in range(m * (k or 1))])
    X, Y = np.stack(xs), np.stack(ys)
    if k:
        X, Y = X.reshape(m, k, N, 3), Y.reshape(m, k, N)
    return X, Y


@pytest.fixture
def tiny_data(tmp_path):
    """Write synthetic/pheno4d/tomatowur npz caches shaped like the real ones, tiny and CPU friendly."""
    rng = np.random.default_rng(0)
    d = tmp_path / "data"
    d.mkdir()
    ns = 48
    X, Y = make_set(rng, ns)
    split = np.array(["train"] * 28 + ["val"] * 10 + ["test"] * 10)
    np.savez(d / "synthetic_tomato.npz", X=X, Y=Y, seed=np.arange(ns) // 4, day=np.tile([10, 14, 18, 22], ns // 4), split=split,
             scanner=np.array(["tls", "tri"] * (ns // 2)), variant=np.array(["F", "B", "S", "F"] * (ns // 4)),
             scenario=np.array(["s"] * ns), H=np.full(ns, 0.3), nvox=np.full(ns, 9000))
    # make seeds disjoint across splits
    z = np.load(d / "synthetic_tomato.npz")
    seeds = np.where(split == "train", np.arange(ns), np.where(split == "val", 1000 + np.arange(ns), 2000 + np.arange(ns)))
    np.savez(d / "synthetic_tomato.npz", **{k: z[k] for k in z.files if k != "seed"}, seed=seeds)
    plants, days = zip(*[(p, dd) for p in range(1, 8) for dd in (1, 5, 9)])
    Xp, Yp = make_set(rng, len(plants), 4)
    np.savez(d / "pheno4d_tomato.npz", X=Xp, Y=Yp, plant=np.array(plants), day=np.array(days), H=np.full(len(plants), 0.3),
             npts=np.full(len(plants), 90000), nvox=np.full(len(plants), 9000))
    Xw, Yw = make_set(rng, 4, 4)
    np.savez(d / "tomatowur_tomato.npz", X=Xw, Y=Yw, plant=np.array(list("abcd")), H=np.full(4, 0.3), npts=np.full(4, 90000),
             nvox=np.full(4, 9000))
    return d


def tiny_cfg(data_dir, a5=True):
    cfg = {"data_dir": str(data_dir), "seeds": [0], "knn": 4, "batch": 4, "amp": "off", "ckpt_every": 10, "stall_s": 120,
           "synthetic_early_max_day": {"tomato": 22, "maize": 20}, "real_test_plants": [5, 6, 7], "real_train_plants": [1, 2, 3, 4]}
    if a5:
        cfg["arms"] = [
            {"name": "T0", "kind": "trivial"},
            {"name": "S0", "kind": "synth", "mask": "early", "steps": 30, "lr": 0.002},
            {"name": "R", "kind": "real", "budgets": ["c1", "p1"], "steps": 30, "lr": 0.002},
            {"name": "M", "kind": "mixed", "budgets": ["p1"], "steps": 30, "lr": 0.002},
            {"name": "F", "kind": "finetune", "budgets": ["p1"], "init": "S0", "steps": 30, "lr_backbone": 0.0002, "lr_head": 0.001},
        ]
    else:
        cfg.update({"real_only_n": [1], "finetune_n": [1], "synth_steps": 20, "ft_steps": 20, "real_steps": 20, "lr_synth": 0.002,
                    "lr_ft": 0.0005, "lr_real": 0.002, "run_all_days_ablation": False})
    return cfg
