"""Data, label, class-histogram and leakage sanity (docs/TRACK_A_IMPROVEMENT_PLAN.md 3.1). CPU only, target < 2 min.

usage: python -I -X utf8 preflight.py --config CONFIG.json --crop tomato|maize [--out DIR]
Writes <out>/preflight_<crop>.json. Exit 0 ok; 10 data sanity failure; 14 hold-out violation.

Every check function is pure (arrays in, dict out) so it can be unit-tested on tiny arrays. A check returns
{"status": "pass"|"warn"|"fail"|"info", ...}. Statuses of "fail" in leakage checks map to exit 14, others to exit 10.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASSES, IGNORE, N_POINTS  # noqa: E402

MIN_CLASS_SHARE = 0.005
DUP_FAIL = 0.05
DENSITY_WARN, DENSITY_FAIL = 0.20, 0.50
SIG_RATIO = (0.5, 2.0)


# ---------------------------------------------------------------- shared selection helpers (used by the driver too)
def select_real_train(plant, day, pool, budget, seed):
    """Boolean mask over real clouds for a label budget. budget: int n or 'pN' -> n plants (rotated by seed, all of `pool`
    when n >= len(pool)); 'cN' -> N clouds (days) of one plant rotated by seed. Returns (mask, plants)."""
    plant, day, pool = np.asarray(plant), np.asarray(day), list(pool)
    if isinstance(budget, str) and budget.startswith("c"):
        n = int(budget[1:])
        p = pool[seed % len(pool)]
        days = np.unique(day[plant == p])
        pick = [days[(seed * 3 + j) % len(days)] for j in range(n)]
        return (plant == p) & np.isin(day, pick), [p]
    n = int(budget[1:]) if isinstance(budget, str) else int(budget)
    plants = [pool[(seed + j) % len(pool)] for j in range(n)] if n < len(pool) else pool
    return np.isin(plant, plants), plants


def array_hashes(X):
    """One content hash per cloud (leading axes flattened to clouds)."""
    X = np.ascontiguousarray(X)
    per = X.reshape(-1, *X.shape[-2:])
    return [hashlib.sha1(c.tobytes()).hexdigest() for c in per]


# ---------------------------------------------------------------- 3.1.1 class histograms
def class_histograms(Y, groups, n_cls, min_share=MIN_CLASS_SHARE):
    """Y: M,N labels. groups: dict name -> boolean/int index selecting rows. Share is over non-ignored points.
    Fails when a class present anywhere in the data has share < min_share in a group."""
    flat = Y.astype(np.int64)
    present = np.bincount(flat[flat != IGNORE].ravel(), minlength=n_cls) > 0
    rows, bad = {}, []
    for g, sel in groups.items():
        y = flat[sel]
        if y.size == 0:
            continue
        valid = y != IGNORE
        cnt = np.bincount(y[valid].ravel(), minlength=n_cls)[:n_cls].astype(float)
        share = cnt / max(cnt.sum(), 1)
        rows[g] = {"share": [round(float(s), 5) for s in share], "ignore_share": round(float(1 - valid.mean()), 5), "clouds": int(len(y))}
        for c in range(n_cls):
            if present[c] and share[c] < min_share:
                bad.append(f"{g}: class {c} share {share[c]:.4f} < {min_share}")
    return {"status": "fail" if bad else "pass", "groups": rows, "violations": bad}


# ---------------------------------------------------------------- 3.1.2 geometric signature
def class_signature(X, Y, n_cls):
    """Per class: z and radial (xy) p10/p50/p90 over all points of X: M,N,3 (normalised units)."""
    x = X.reshape(-1, 3)
    y = Y.reshape(-1)
    z, r = x[:, 2], np.hypot(x[:, 0], x[:, 1])
    out = {}
    for c in range(n_cls):
        m = y == c
        if m.sum() < 10:
            out[c] = None
            continue
        out[c] = {"z": [float(v) for v in np.percentile(z[m], [10, 50, 90])],
                  "r": [float(v) for v in np.percentile(r[m], [10, 50, 90])], "n": int(m.sum())}
    return out


def compare_signatures(sig_syn, sig_real, lo=SIG_RATIO[0], hi=SIG_RATIO[1]):
    """Warn when the p50 ratio synthetic/real is outside [lo, hi] for z or r."""
    warns, rows = [], {}
    for c in sig_syn:
        a, b = sig_syn[c], sig_real.get(c)
        if a is None or b is None:
            continue
        for ax in ("z", "r"):
            ratio = (a[ax][1] + 1e-6) / (b[ax][1] + 1e-6)
            rows[f"class{c}_{ax}_p50_ratio"] = round(float(ratio), 3)
            if not lo <= ratio <= hi:
                warns.append(f"class {c} {ax} p50 ratio {ratio:.2f} (syn {a[ax][1]:.3f} vs real {b[ax][1]:.3f})")
    return {"status": "warn" if warns else "pass", "ratios": rows, "warnings": warns}


# ---------------------------------------------------------------- 3.1.3 leakage
def leakage_checks(syn_seed, syn_split, p4_plant, test_plants, pool, budgets, seeds, p4_day,
                   train_hash_sets, test_hash_sets):
    """train_hash_sets/test_hash_sets: dict name -> iterable of cloud hashes. Returns fail on any overlap."""
    issues = []
    seeds_by = {s: set(np.asarray(syn_seed)[np.asarray(syn_split) == s].tolist()) for s in set(syn_split.tolist())}
    names = sorted(seeds_by)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if seeds_by[a] & seeds_by[b]:
                issues.append(f"synthetic seed overlap between splits {a}/{b}: {sorted(seeds_by[a] & seeds_by[b])[:5]}")
    if set(test_plants) & set(pool):
        issues.append(f"real test plants {sorted(set(test_plants) & set(pool))} are in the train pool")
    for b in budgets:
        for s in seeds:
            _, plants = select_real_train(p4_plant, p4_day, pool, b, s)
            if set(plants) & set(test_plants):
                issues.append(f"budget {b} seed {s} selects test plants {sorted(set(plants) & set(test_plants))}")
    for tn, th in train_hash_sets.items():
        th = set(th)
        for en, eh in test_hash_sets.items():
            ov = th & set(eh)
            if ov:
                issues.append(f"{len(ov)} cloud hashes of training set '{tn}' also in held-out '{en}'")
    return {"status": "fail" if issues else "pass", "issues": issues}


# ---------------------------------------------------------------- 3.1.4 duplicates, 3.1.5 density
def duplicate_rate(X):
    h = array_hashes(X)
    return 1.0 - len(set(h)) / max(len(h), 1)


def duplicates_check(domains, dedup=False, fail_at=DUP_FAIL):
    """domains: dict name -> X. Fails above fail_at unless dedup is configured."""
    rates = {k: round(duplicate_rate(v), 5) for k, v in domains.items()}
    bad = [k for k, v in rates.items() if v > fail_at]
    return {"status": "fail" if bad and not dedup else ("warn" if bad else "pass"), "rates": rates, "dedup": dedup}


def density_check(nvox_by_domain, n_points=N_POINTS, allow_sparse=()):
    """Share of clouds whose occupied voxels < n_points (the cloud is padded by replication)."""
    rows, status = {}, "pass"
    for k, nv in nvox_by_domain.items():
        share = float((np.asarray(nv) < n_points).mean()) if len(nv) else 0.0
        rows[k] = round(share, 4)
        if share > DENSITY_FAIL and k not in allow_sparse:
            status = "fail"
        elif share > DENSITY_WARN and status != "fail":
            status = "warn"
    return {"status": status, "share_below_n_points": rows, "allow_sparse": list(allow_sparse)}


# ---------------------------------------------------------------- 3.1.6 normalisation summary
def normalisation_summary(H_by_domain, X_by_domain, Y_by_domain):
    out = {}
    for k in H_by_domain:
        H = np.asarray(H_by_domain[k])
        row = {"H_p10_p50_p90": [round(float(v), 4) for v in np.percentile(H, [10, 50, 90])]}
        X, Y = X_by_domain.get(k), Y_by_domain.get(k)
        if X is not None:
            x = X.reshape(-1, 3)[:: max(1, X.reshape(-1, 3).shape[0] // 400000)]
            y = Y.reshape(-1)[:: max(1, Y.reshape(-1).shape[0] // 400000)]
            soil = y == 0
            row["soil_radial_p99"] = round(float(np.percentile(np.hypot(x[soil, 0], x[soil, 1]), 99)), 4) if soil.sum() > 10 else None
            row["z_max_p99"] = round(float(np.percentile(x[:, 2], 99)), 4)
        out[k] = row
    return {"status": "info", "domains": out, "note": "pre-crop point counts are not stored in the caches; crop share not reported"}


# ---------------------------------------------------------------- 3.1.7 trivial baselines
def _features(X, kind):
    x = X.reshape(-1, 3)
    z = x[:, 2]
    return z[:, None] if kind == "height" else np.stack([z, np.hypot(x[:, 0], x[:, 1])], 1)


def fit_rule(F, y, n_cls, depth, nbins=64, max_pts=300000, seed=0):
    """Tiny axis-aligned decision tree (Gini, quantile thresholds) = height / height+radius rule. Returns nested dict."""
    rng = np.random.default_rng(seed)
    if len(y) > max_pts:
        sel = rng.choice(len(y), max_pts, replace=False)
        F, y = F[sel], y[sel]

    def leaf(yy):
        return {"cls": int(np.bincount(yy, minlength=n_cls).argmax())}

    def gini(yy):
        if len(yy) == 0:
            return 0.0
        p = np.bincount(yy, minlength=n_cls) / len(yy)
        return 1 - (p ** 2).sum()

    def grow(Fi, yy, d):
        if d == 0 or len(yy) < 50 or gini(yy) < 1e-6:
            return leaf(yy)
        best = None
        for f in range(Fi.shape[1]):
            for t in np.unique(np.quantile(Fi[:, f], np.linspace(0.02, 0.98, nbins))):
                m = Fi[:, f] <= t
                if m.all() or not m.any():
                    continue
                g = (m.sum() * gini(yy[m]) + (~m).sum() * gini(yy[~m])) / len(yy)
                if best is None or g < best[0]:
                    best = (g, f, float(t))
        if best is None:
            return leaf(yy)
        _, f, t = best
        m = Fi[:, f] <= t
        return {"f": f, "t": t, "lo": grow(Fi[m], yy[m], d - 1), "hi": grow(Fi[~m], yy[~m], d - 1)}
    return grow(F, y.astype(np.int64), depth)


def apply_rule(tree, F):
    out = np.zeros(len(F), np.int64)

    def rec(node, idx):
        if "cls" in node:
            out[idx] = node["cls"]
            return
        m = F[idx, node["f"]] <= node["t"]
        rec(node["lo"], idx[m])
        rec(node["hi"], idx[~m])
    rec(tree, np.arange(len(F)))
    return out


def trivial_baselines(Xtr, Ytr, Xte, Yte, n_cls, metrics_fn):
    """Height-threshold and height+radius rules fitted on real train clouds; metrics on real test clouds (the learned-arm floor)."""
    res = {}
    ytr = Ytr.reshape(-1)
    keep = ytr != IGNORE
    yte = Yte.reshape(-1)
    km = yte != IGNORE
    for kind, depth in (("height", n_cls - 1), ("height_radius", n_cls)):
        tree = fit_rule(_features(Xtr, kind)[keep], ytr[keep], n_cls, depth)
        pred = apply_rule(tree, _features(Xte, kind)[km])
        cm = np.bincount(yte[km].astype(np.int64) * n_cls + pred, minlength=n_cls * n_cls).reshape(n_cls, n_cls)
        res[kind] = {**metrics_fn(cm), "rule": tree}
    return {"status": "info", "baselines": res}


# ---------------------------------------------------------------- synthetic masks (diagnosis F4a/F4b)
def synthetic_masks(cfg, crop, syn):
    """Boolean masks (train_all, train_early, val_early, test_early) over the synthetic cache.

    - Scanner: only the scanners named in cfg["synthetic_scanners"] (default: all) are used. Pheno4D-matched training
      uses `tri_matched` only; TLS clouds are reported separately (D9).
    - Early window: by days since emergence (cfg["synthetic_early_max_dse"], from the 21- and 13-day Pheno4D periods,
      P01 p5 and p9) when configured; otherwise the legacy simulation-day mask cfg["synthetic_early_max_day"].
    """
    ok = np.ones(len(syn["split"]), bool)
    if cfg.get("synthetic_scanners"):
        ok &= np.isin(syn["scanner"], cfg["synthetic_scanners"])
    if cfg.get("synthetic_early_max_dse"):
        if "dse" not in syn:
            raise KeyError("synthetic cache lacks `dse`; rebuild it with prep.py (F4a)")
        early = syn["dse"] <= cfg["synthetic_early_max_dse"][crop]
    else:
        early = syn["day"] <= cfg["synthetic_early_max_day"][crop]
    split = syn["split"]
    return (ok & (split == "train"), ok & (split == "train") & early, ok & (split == "val") & early,
            ok & (split == "test") & early)


# ---------------------------------------------------------------- orchestration
def run_cpu_checks(cfg, crop, syn, p4, wur, log=print):
    """Runs all 3.1 checks. syn/p4/wur: dict-like of arrays (already N-point sliced). Returns (report, exit_code)."""
    from trainer import metrics  # local: keeps preflight importable for pure-array tests without a GPU
    t0 = time.time()
    n_cls = len(CLASSES[crop])
    tr_all, tr_early, _, _ = synthetic_masks(cfg, crop, syn)
    test_plants = cfg["real_test_plants"]
    pool = cfg["real_train_plants"]
    real_tr = np.isin(p4["plant"], pool)
    real_te = np.isin(p4["plant"], test_plants)
    report = {"crop": crop, "checks": {}}
    C = report["checks"]

    # 1 histograms: (variant, scanner) groups pooled over days are hard-fail; per day shown as info
    groups, per_day = {}, {}
    for v in sorted(set(syn["variant"][tr_early].tolist())):
        for s in sorted(set(syn["scanner"][tr_early].tolist())):
            groups[f"synthetic/{v}/{s}"] = tr_early & (syn["variant"] == v) & (syn["scanner"] == s)
    for d in sorted(set(syn["day"][tr_early].tolist())):
        per_day[f"synthetic/day{d}"] = tr_early & (syn["day"] == d)
    C["class_histograms"] = class_histograms(syn["Y"], groups, n_cls)
    ytr_real = p4["Y"][real_tr].reshape(-1, p4["Y"].shape[-1])
    ptr = np.repeat(np.asarray(p4["plant"])[real_tr], p4["Y"].shape[1])
    h2 = class_histograms(ytr_real, {f"pheno4d/plant{p}": ptr == p for p in pool}, n_cls)
    C["class_histograms"]["groups"].update(h2["groups"])
    C["class_histograms"]["violations"] += h2["violations"]
    if C["class_histograms"]["violations"]:
        C["class_histograms"]["status"] = "fail"
    C["class_histograms"]["per_day_info"] = class_histograms(syn["Y"], per_day, n_cls)["groups"]

    # 2 signature
    sig_s = class_signature(syn["X"][tr_early], syn["Y"][tr_early], n_cls)
    sig_r = class_signature(p4["X"][real_tr].reshape(-1, *p4["X"].shape[-2:]), p4["Y"][real_tr].reshape(-1, p4["Y"].shape[-1]), n_cls)
    C["signature"] = {**compare_signatures(sig_s, sig_r), "synthetic": sig_s, "real_train": sig_r}

    # 3 leakage
    budgets = set()
    for a in cfg.get("arms", []):
        if "crops" in a and crop not in a["crops"]:
            continue
        b = a.get("budgets", [])
        budgets |= set(b.get(crop, []) if isinstance(b, dict) else b)
    for k in ("real_only_n", "finetune_n", "finetune_eq_n"):
        budgets |= set(cfg.get(k, []))
    budgets = sorted(budgets, key=str) or [1]
    th = {"synthetic_train": array_hashes(syn["X"][tr_all]),
          "pheno4d_train": array_hashes(p4["X"][real_tr])}
    eh = {"pheno4d_test": array_hashes(p4["X"][real_te]), "synthetic_test": array_hashes(syn["X"][syn["split"] == "test"])}
    if wur is not None:
        eh["tomatowur"] = array_hashes(wur["X"])
    C["leakage"] = leakage_checks(syn["seed"], syn["split"], p4["plant"], test_plants, pool, budgets, cfg["seeds"], p4["day"], th, eh)

    # 4 duplicates
    C["duplicates"] = duplicates_check({"synthetic_train": syn["X"][tr_all], "pheno4d": p4["X"].reshape(-1, *p4["X"].shape[-2:])},
                                       dedup=cfg.get("dedup", False))
    # 5 density
    nv = {"synthetic_train_early": syn["nvox"][tr_early], "pheno4d": p4["nvox"]}
    if wur is not None:
        nv["tomatowur"] = wur["nvox"]
    C["density"] = density_check(nv, allow_sparse=cfg.get("allow_sparse_density", []))
    # 6 normalisation
    C["normalisation"] = normalisation_summary(
        {"synthetic": syn["H"][tr_early], "pheno4d": p4["H"], **({"tomatowur": wur["H"]} if wur is not None else {})},
        {"synthetic": syn["X"][tr_early][:200], "pheno4d": p4["X"][real_tr].reshape(-1, *p4["X"].shape[-2:])},
        {"synthetic": syn["Y"][tr_early][:200], "pheno4d": p4["Y"][real_tr].reshape(-1, p4["Y"].shape[-1])})
    # 7 trivial baselines (fitted on real train plants, scored on real test)
    C["trivial_baselines"] = trivial_baselines(
        p4["X"][real_tr].reshape(-1, *p4["X"].shape[-2:]), p4["Y"][real_tr].reshape(-1, p4["Y"].shape[-1]),
        p4["X"][real_te].reshape(-1, *p4["X"].shape[-2:]), p4["Y"][real_te].reshape(-1, p4["Y"].shape[-1]), n_cls, metrics)
    # ignore share per domain
    C["ignore_share"] = {"status": "info", "synthetic_train_early": round(float((syn["Y"][tr_early] == IGNORE).mean()), 5),
                         "pheno4d": round(float((p4["Y"] == IGNORE).mean()), 5)}

    for k in cfg.get("waive", []):  # explicit, recorded waivers (never for leakage)
        if k in C and k != "leakage" and C[k]["status"] == "fail":
            C[k]["status"], C[k]["waived"] = "warn", True
    code = 0
    if C["leakage"]["status"] == "fail":
        code = 14
    elif any(v["status"] == "fail" for v in C.values()):
        code = 10
    report["exit_code"] = code
    report["status"] = "pass" if code == 0 else "fail"
    report["seconds"] = round(time.time() - t0, 1)
    for k, v in C.items():
        log(f"  [{v['status']:>4}] {k}" + (f" {v.get('violations') or v.get('issues') or v.get('warnings') or ''}" if v["status"] in ("fail", "warn") else ""))
    return report, code


def load_arrays(cfg, crop):
    d = Path(cfg["data_dir"])
    syn_f = cfg.get("synthetic_file", {}).get(crop) if isinstance(cfg.get("synthetic_file"), dict) else None
    syn = dict(np.load(d / (syn_f or f"synthetic_{crop}.npz")))
    p4 = dict(np.load(d / f"pheno4d_{crop}.npz"))
    wur = dict(np.load(d / "tomatowur_tomato.npz")) if crop == "tomato" else None
    n = cfg.get("n_points")
    if n:
        for dct in (syn, p4, wur):
            if dct is not None:
                dct["X"], dct["Y"] = dct["X"][..., :n, :], dct["Y"][..., :n]
    return syn, p4, wur


def main():
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--crop", required=True)
    ap.add_argument("--out", default="out/a50")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8-sig"))
    syn, p4, wur = load_arrays(cfg, a.crop)
    report, code = run_cpu_checks(cfg, a.crop, syn, p4, wur)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"preflight_{a.crop}_cpu.json"
    p.write_text(json.dumps(report, indent=1, default=float), encoding="utf-8")
    print(f"preflight cpu {report['status']} in {report['seconds']}s -> {p}")
    sys.exit(code)


if __name__ == "__main__":
    main()
