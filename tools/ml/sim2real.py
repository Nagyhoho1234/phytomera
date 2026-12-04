"""Sim-to-real baseline (Track A4): DGCNN point segmenter trained on CropSim synthetic clouds, evaluated on real clouds.

usage: python -I -X utf8 sim2real.py --config CONFIG.json --crop tomato|maize --out results_<crop>.json

Experiments per crop and seed (all test on the held-out real plants; real data never touches the simulator):
  real_only_n{1,3,4}  train from scratch on n Pheno4D plants
  synth_only          train on synthetic clouds only
  synth_ft_n{1,3,4}   synthetic pretrain, then fine-tune on n Pheno4D plants
  synth_all_days      synthetic-only ablation trained on all synthetic days (not just the seedling stage)
Metrics: pooled confusion matrix over all test points -> per-class IoU, mIoU, OA; plant_miou excludes class 0 (other).
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASSES, IGNORE  # noqa: E402

DEV = torch.device("cuda")


# ---------------------------------------------------------------- model
def knn(x, k):
    # x: B,C,N -> idx B,N,k (squared distance via expansion, fp32)
    xt = x.transpose(1, 2).float()
    inner = -2 * torch.bmm(xt, xt.transpose(1, 2))
    sq = (xt ** 2).sum(-1, keepdim=True)
    d = -(sq + inner + sq.transpose(1, 2))
    return d.topk(k=k, dim=-1)[1]


def graph_feature(x, k, idx=None):
    B, C, N = x.shape
    if idx is None:
        idx = knn(x, k)
    base = torch.arange(B, device=x.device).view(-1, 1, 1) * N
    flat = (idx + base).view(-1)
    xt = x.transpose(1, 2).contiguous()
    nb = xt.view(B * N, C)[flat].view(B, N, k, C)
    xc = xt.unsqueeze(2).expand(-1, -1, k, -1)
    return torch.cat([nb - xc, xc], 3).permute(0, 3, 1, 2).contiguous()  # B,2C,N,k


class DGCNN(nn.Module):
    def __init__(self, n_cls, k=16, emb=512, width=64):
        super().__init__()
        self.k = k
        w = width

        def blk(i, o):
            return nn.Sequential(nn.Conv2d(i, o, 1, bias=False), nn.BatchNorm2d(o), nn.LeakyReLU(0.2))
        self.e1, self.e2, self.e3 = blk(6, w), blk(2 * w, w), blk(2 * w, 2 * w)
        self.agg = nn.Sequential(nn.Conv1d(4 * w, emb, 1, bias=False), nn.BatchNorm1d(emb), nn.LeakyReLU(0.2))
        self.head = nn.Sequential(
            nn.Conv1d(4 * w + emb, 256, 1, bias=False), nn.BatchNorm1d(256), nn.LeakyReLU(0.2), nn.Dropout(0.4),
            nn.Conv1d(256, 128, 1, bias=False), nn.BatchNorm1d(128), nn.LeakyReLU(0.2), nn.Conv1d(128, n_cls, 1))

    def forward(self, p):  # p: B,N,3
        x = p.transpose(1, 2)
        x1 = self.e1(graph_feature(x, self.k)).max(-1)[0]
        x2 = self.e2(graph_feature(x1, self.k)).max(-1)[0]
        x3 = self.e3(graph_feature(x2, self.k)).max(-1)[0]
        loc = torch.cat([x1, x2, x3], 1)
        g = self.agg(loc).max(-1, keepdim=True)[0].expand(-1, -1, loc.shape[2])
        return self.head(torch.cat([loc, g], 1))  # B,C,N


# ---------------------------------------------------------------- data
def augment(x, rng):
    """x: B,N,3 numpy float32. z-rotation, mirror, anisotropic scale, jitter (all in normalised units)."""
    B = len(x)
    a = rng.uniform(0, 2 * np.pi, B)
    c, s = np.cos(a), np.sin(a)
    R = np.zeros((B, 3, 3), np.float32)
    R[:, 0, 0], R[:, 0, 1], R[:, 1, 0], R[:, 1, 1], R[:, 2, 2] = c, -s, s, c, 1
    x = np.einsum("bij,bnj->bni", R, x)
    flip = rng.random(B) < 0.5
    x[flip, :, 0] *= -1
    sc = rng.uniform(0.85, 1.15, (B, 1, 3)).astype(np.float32)
    x = x * sc
    x = x + rng.normal(0, 0.003, x.shape).astype(np.float32)
    return x.astype(np.float32)


def evaluate(model, X, Y, n_cls, bs=16):
    model.eval()
    cm = np.zeros((n_cls, n_cls), np.int64)
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for i in range(0, len(X), bs):
            xb = torch.from_numpy(X[i:i + bs]).to(DEV)
            pr = model(xb).argmax(1).cpu().numpy()
            yb = Y[i:i + bs]
            m = yb != IGNORE
            cm += np.bincount(yb[m].astype(np.int64) * n_cls + pr[m], minlength=n_cls * n_cls).reshape(n_cls, n_cls)
    return cm


def metrics(cm):
    tp = np.diag(cm).astype(float)
    iou = tp / np.maximum(cm.sum(0) + cm.sum(1) - tp, 1)
    present = cm.sum(1) > 0
    out = {"iou": [float(v) for v in iou], "miou": float(iou[present].mean()), "oa": float(tp.sum() / max(cm.sum(), 1)),
           "plant_miou": float(iou[1:][present[1:]].mean()) if present[1:].any() else float("nan"),
           "support": [int(v) for v in cm.sum(1)]}
    return out


def train(model, X, Y, n_cls, steps, bs, lr, rng, seed, weights, log=None, pick=None):
    """Mini-batch AdamW with cosine schedule. X: M,(K,)N,3 ; pick(i) returns the array for sample i if X is a list."""
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps, pct_start=0.1)
    w = torch.tensor(weights, dtype=torch.float32, device=DEV)
    M = len(X)
    model.train()
    t0 = time.time()
    for it in range(steps):
        idx = rng.integers(0, M, bs)
        if X.ndim == 4:  # real: M,K,N,3 -> random subset per cloud
            kk = rng.integers(0, X.shape[1], bs)
            xb, yb = X[idx, kk], Y[idx, kk]
        else:
            xb, yb = X[idx], Y[idx]
        xb = torch.from_numpy(augment(xb.copy(), rng)).to(DEV)
        yb = torch.from_numpy(yb.astype(np.int64)).to(DEV)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            out = model(xb)
        loss = F.cross_entropy(out.float(), yb, weight=w, ignore_index=IGNORE)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()
        sched.step()
        if log and (it % 200 == 0 or it == steps - 1):
            log(f"  step {it}/{steps} loss {loss.item():.4f} ({time.time() - t0:.0f}s)")
    return model


def class_weights(Y, n_cls):
    cnt = np.bincount(Y[Y != IGNORE].astype(np.int64).ravel(), minlength=n_cls).astype(float) + 1
    w = (cnt.sum() / cnt) ** 0.5
    return (w / w.mean()).tolist()


# ---------------------------------------------------------------- driver
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--crop", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="", help="comma list of experiment names to run (default all)")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8-sig"))
    crop = a.crop
    cls = CLASSES[crop]
    n_cls = len(cls)
    d = Path(cfg["data_dir"])
    syn = np.load(d / f"synthetic_{crop}.npz")
    p4 = np.load(d / f"pheno4d_{crop}.npz")
    wur = np.load(d / "tomatowur_tomato.npz") if crop == "tomato" else None
    day_max = cfg["synthetic_early_max_day"][crop]
    tr_all = syn["split"] == "train"
    tr_early = tr_all & (syn["day"] <= day_max)
    te_syn = (syn["split"] == "test") & (syn["day"] <= day_max)
    test_plants = cfg["real_test_plants"]
    real_test = np.isin(p4["plant"], test_plants)
    Xt = p4["X"][real_test].reshape(-1, p4["X"].shape[2], 3)
    Yt = p4["Y"][real_test].reshape(-1, p4["X"].shape[2])
    Xs_te, Ys_te = syn["X"][te_syn], syn["Y"][te_syn]
    log_path = Path(a.out).with_suffix(".log")

    def log(msg):
        print(msg, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    log(f"crop {crop} classes {cls} synthetic train early {tr_early.sum()} all {tr_all.sum()} test-real clouds {real_test.sum()} (x{p4['X'].shape[1]} subsets)")
    results = json.loads(Path(a.out).read_text(encoding="utf-8")) if Path(a.out).exists() else {"runs": []}
    done = {(r["experiment"], r["seed"]) for r in results["runs"]}
    only = set(filter(None, a.only.split(",")))

    def real_eval(model):
        r = {"pheno4d_test": metrics(evaluate(model, Xt, Yt, n_cls))}
        if wur is not None:
            r["tomatowur_all"] = metrics(evaluate(model, wur["X"].reshape(-1, wur["X"].shape[2], 3), wur["Y"].reshape(-1, wur["X"].shape[2]), n_cls))
        return r

    def record(exp, seed, model, extra):
        r = {"experiment": exp, "seed": seed, "crop": crop, **extra, **real_eval(model)}
        r["synthetic_test"] = metrics(evaluate(model, Xs_te, Ys_te, n_cls))
        results["runs"].append(r)
        Path(a.out).write_text(json.dumps(results, indent=1), encoding="utf-8")
        log(f"[{exp} seed {seed}] pheno4d mIoU {r['pheno4d_test']['miou']:.3f} plant-mIoU {r['pheno4d_test']['plant_miou']:.3f} OA {r['pheno4d_test']['oa']:.3f}"
            + (f" | wur plant-mIoU {r['tomatowur_all']['plant_miou']:.3f}" if "tomatowur_all" in r else "")
            + f" | synth-test mIoU {r['synthetic_test']['miou']:.3f}")

    def want(exp, seed):
        return (exp, seed) not in done and (not only or exp in only)

    def real_train_set(n, seed):
        pool = cfg["real_train_plants"]
        plants = [pool[(seed + j) % len(pool)] for j in range(n)] if n < len(pool) else list(pool)
        m = np.isin(p4["plant"], plants)
        return p4["X"][m], p4["Y"][m], plants

    for seed in cfg["seeds"]:
        rng = np.random.default_rng(seed)
        # ---- synthetic pretraining (early / seedling-stage subset)
        for tag, mask in (("synth_only", tr_early), ("synth_all_days", tr_all)):
            if tag == "synth_all_days" and not cfg.get("run_all_days_ablation", True):
                continue
            need_ft = tag == "synth_only"
            fts = [f"synth_ft_n{n}" for n in cfg["finetune_n"]] + [f"synth_fteq_n{n}" for n in cfg.get("finetune_eq_n", [])]
            if not (want(tag, seed) or (need_ft and any(want(f, seed) for f in fts))):
                continue
            torch.manual_seed(seed)
            model = DGCNN(n_cls, k=cfg["knn"]).to(DEV)
            Xs, Ys = syn["X"][mask], syn["Y"][mask]
            t0 = time.time()
            log(f"== {tag} seed {seed}: {len(Xs)} clouds, {cfg['synth_steps']} steps")
            train(model, Xs, Ys, n_cls, cfg["synth_steps"], cfg["batch"], cfg["lr_synth"], rng, seed, class_weights(Ys, n_cls), log)
            if want(tag, seed):
                record(tag, seed, model, {"train_clouds": int(len(Xs)), "train_seconds": time.time() - t0})
            if need_ft:
                state = {k_: v.clone() for k_, v in model.state_dict().items()}
                for n in cfg["finetune_n"]:
                    exp = f"synth_ft_n{n}"
                    if not want(exp, seed):
                        continue
                    model.load_state_dict(state)
                    Xr, Yr, plants = real_train_set(n, seed)
                    t1 = time.time()
                    train(model, Xr, Yr, n_cls, cfg["ft_steps"], cfg["batch"], cfg["lr_ft"], np.random.default_rng(seed + 1000),
                          seed, class_weights(Yr, n_cls), log)
                    record(exp, seed, model, {"train_plants": [int(p) for p in plants], "train_clouds": int(len(Xr)),
                                              "train_seconds": time.time() - t1})
                for n in cfg.get("finetune_eq_n", []):
                    # equal-budget fine-tune: same steps and learning rate as the real-only baseline (fairness ablation)
                    exp = f"synth_fteq_n{n}"
                    if not want(exp, seed):
                        continue
                    model.load_state_dict(state)
                    Xr, Yr, plants = real_train_set(n, seed)
                    t1 = time.time()
                    train(model, Xr, Yr, n_cls, cfg["real_steps"], cfg["batch"], cfg["lr_real"], np.random.default_rng(seed + 3000),
                          seed, class_weights(Yr, n_cls), log)
                    record(exp, seed, model, {"train_plants": [int(p) for p in plants], "train_clouds": int(len(Xr)),
                                              "train_seconds": time.time() - t1})
            del model
            torch.cuda.empty_cache()
        # ---- real only
        for n in cfg["real_only_n"]:
            exp = f"real_only_n{n}"
            if not want(exp, seed):
                continue
            torch.manual_seed(seed)
            model = DGCNN(n_cls, k=cfg["knn"]).to(DEV)
            Xr, Yr, plants = real_train_set(n, seed)
            t1 = time.time()
            log(f"== {exp} seed {seed}: plants {plants}")
            train(model, Xr, Yr, n_cls, cfg["real_steps"], cfg["batch"], cfg["lr_real"], np.random.default_rng(seed + 2000), seed,
                  class_weights(Yr, n_cls), log)
            record(exp, seed, model, {"train_plants": [int(p) for p in plants], "train_clouds": int(len(Xr)),
                                      "train_seconds": time.time() - t1})
            del model
            torch.cuda.empty_cache()
    log("done")


if __name__ == "__main__":
    main()
