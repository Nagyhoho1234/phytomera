"""Sim-to-real experiment driver (Track A). Library code lives in trainer.py, sanity checks in preflight.py.

Two config styles (selected automatically):
  * legacy A4 config (no "arms" key, e.g. config_a4.json / config_a4_fteq.json): the original experiment grid
    (real_only_n*, synth_only, synth_all_days, synth_ft_n*, synth_fteq_n*), same RNG use and optimiser as the A4 run, so
    results stay reproducible. No preflight is required on this path.
  * A5 config ("arms" list, config_a5*.json): arms T0/S0/R/M/F/A of docs/TRACK_A_IMPROVEMENT_PLAN.md 4.2 with
    checkpoint/resume, pretrain artifact, guards, JSONL logs, status.json.

usage (python -I -X utf8):
  sim2real.py --config C.json --crop tomato --out results_tomato.json                 # run (A5: needs a passing --preflight)
  sim2real.py --config C.json --crop tomato --out results_tomato.json --preflight     # CPU checks + overfit + throughput gate
  sim2real.py --config C.json --crop tomato --out results_tomato.json --overfit | --bench | --smoke
Exit codes: 0 ok, 10 data sanity / stale preflight, 11 overfit, 12 smoke, 13 over budget or GPU busy, 14 hold-out violation,
20 divergence, 21 stall, 30 exception.
"""
import argparse
import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preflight as pf  # noqa: E402
import trainer as T  # noqa: E402
from common import CLASSES  # noqa: E402
from trainer import (DGCNN, EXIT_BUDGET, EXIT_DATA, EXIT_EXC, EXIT_HOLDOUT, EXIT_OVERFIT, EXIT_SMOKE, HarnessError, MixedSampler,  # noqa: E402
                     Progress, RunLog, SingleSampler, class_weights, metrics)

SELF = Path(__file__).resolve()
SMOKE_STEPS = 30


# ---------------------------------------------------------------- config helpers
def load_config(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def log_prefix(cfg):
    """File-name prefix of the A5 logs (default a50; the engineering shakedown uses a5shake)."""
    return cfg.get("log_prefix", "a50")


def config_hash(cfg):
    return T.short_hash({k: v for k, v in cfg.items() if k != "notes"})


def is_a5(cfg):
    return "arms" in cfg


def arm_budgets(arm, crop):
    b = arm.get("budgets", [None])
    return b.get(crop, []) if isinstance(b, dict) else b


def expand_arms(cfg, crop):
    """A5 arm list -> ordered [{'exp','arm','budget'}] (per seed). Arms outside their `crops` are dropped."""
    out = []
    for arm in cfg["arms"]:
        if "crops" in arm and crop not in arm["crops"]:
            continue
        if arm["kind"] in ("trivial", "synth"):
            out.append({"exp": arm["name"], "arm": arm, "budget": None})
        else:
            for b in arm_budgets(arm, crop):
                out.append({"exp": f"{arm['name']}_{b}", "arm": arm, "budget": b})
    return out


def plan_steps(cfg, crop):
    """(steps per seed, trained arms per seed). Pretrain reuse is not discounted (upper bound)."""
    ex = expand_arms(cfg, crop)
    return sum(e["arm"].get("steps", 0) for e in ex), sum(1 for e in ex if e["arm"]["kind"] != "trivial")


def smoke_config(cfg, n_clouds=8):
    c = copy.deepcopy(cfg)
    c["seeds"] = c["seeds"][:1]
    for arm in c.get("arms", []):
        if "steps" in arm:
            arm["steps"] = SMOKE_STEPS
        arm.pop("plateau", None)
    for k in ("synth_steps", "ft_steps", "real_steps"):
        if k in c:
            c[k] = SMOKE_STEPS
    c["ckpt_every"] = 10
    c["store_cloud_cm"] = True
    c["smoke_test_clouds"] = n_clouds
    c["smoke"] = True
    return c


# ---------------------------------------------------------------- data bundle
class Data:
    def __init__(self, cfg, crop):
        self.cfg, self.crop = cfg, crop
        self.cls = CLASSES[crop]
        self.n_cls = len(self.cls)
        self.syn, self.p4, self.wur = pf.load_arrays(cfg, crop)
        s = self.syn
        self.tr_all, self.tr_early, self.val_early, te_syn = pf.synthetic_masks(cfg, crop, s)
        N = self.p4["X"].shape[2]
        real_test = np.isin(self.p4["plant"], cfg["real_test_plants"])
        self.Xt = self.p4["X"][real_test].reshape(-1, N, 3)
        self.Yt = self.p4["Y"][real_test].reshape(-1, N)
        self.Xs_te, self.Ys_te = s["X"][te_syn], s["Y"][te_syn]
        cap = cfg.get("synthetic_test_max_clouds")  # optional deterministic cap (evaluation cost); default: all
        if cap and len(self.Xs_te) > cap:
            keep = np.linspace(0, len(self.Xs_te) - 1, cap).round().astype(int)
            self.Xs_te, self.Ys_te = self.Xs_te[keep], self.Ys_te[keep]
        self.Xw = self.Yw = None
        if self.wur is not None:
            self.Xw = self.wur["X"].reshape(-1, N, 3)
            self.Yw = self.wur["Y"].reshape(-1, N)
        k = cfg.get("smoke_test_clouds")
        if k:
            self.Xt, self.Yt = self.Xt[:k], self.Yt[:k]
            self.Xs_te, self.Ys_te = self.Xs_te[:k], self.Ys_te[:k]
            if self.Xw is not None:
                self.Xw, self.Yw = self.Xw[:k], self.Yw[:k]
        self._alt = {}

    def synthetic(self, arm, smoke=False):
        """Synthetic arrays for an arm (own `synthetic_file` for the H3 ablations; smoke falls back to the default file)."""
        f = arm.get("synthetic_file")
        if not f:
            return self.syn, self.tr_early if arm.get("mask", "early") == "early" else self.tr_all
        if f not in self._alt:
            p = Path(self.cfg["data_dir"]) / f
            if not p.exists():
                if smoke:
                    return self.syn, self.tr_early
                raise HarnessError(f"synthetic cache {p} missing for arm {arm['name']}", EXIT_DATA)
            d = dict(np.load(p))
            n = self.cfg.get("n_points")
            if n:
                d["X"], d["Y"] = d["X"][..., :n, :], d["Y"][..., :n]
            self._alt[f] = d
        d = self._alt[f]
        m_all, m_early, _, _ = pf.synthetic_masks(self.cfg, self.crop, d)
        return d, m_early if arm.get("mask", "early") == "early" else m_all

    def real_train(self, budget, seed):
        """Real training clouds for a budget. Only Pheno4D train-pool plants can be selected; asserted here."""
        mask, plants = pf.select_real_train(self.p4["plant"], self.p4["day"], self.cfg["real_train_plants"], budget, seed)
        bad = set(plants) & set(self.cfg["real_test_plants"])
        if bad:
            raise HarnessError(f"hold-out violation: test plants {sorted(bad)} in training mask", EXIT_HOLDOUT)
        return self.p4["X"][mask], self.p4["Y"][mask], [int(p) for p in plants]


# ---------------------------------------------------------------- evaluation record
def real_eval(model, D, dev, cloud_cm=False):
    r = {}
    cm = T.evaluate(model, D.Xt, D.Yt, D.n_cls, dev, per_cloud=cloud_cm)
    if cloud_cm:
        cm, pc = cm
        r["pheno4d_test_cloud_cm"] = pc.tolist()
    r["pheno4d_test"] = metrics(cm)
    if D.Xw is not None:
        r["tomatowur_all"] = metrics(T.evaluate(model, D.Xw, D.Yw, D.n_cls, dev))
    return r


def fmt_result(r):
    return (f"[{r['experiment']} seed {r['seed']}] pheno4d mIoU {r['pheno4d_test']['miou']:.3f} plant-mIoU {r['pheno4d_test']['plant_miou']:.3f} "
            f"OA {r['pheno4d_test']['oa']:.3f}" + (f" | wur plant-mIoU {r['tomatowur_all']['plant_miou']:.3f}" if "tomatowur_all" in r else "")
            + (f" | synth-test mIoU {r['synthetic_test']['miou']:.3f}" if "synthetic_test" in r else ""))


# ================================================================= legacy A4 path
def run_legacy(cfg, crop, out, only, log, dev):
    D = Data(cfg, crop)
    n_cls, syn, p4 = D.n_cls, D.syn, D.p4
    log.text(f"crop {crop} classes {D.cls} synthetic train early {D.tr_early.sum()} all {D.tr_all.sum()} "
             f"test-real clouds {np.isin(p4['plant'], cfg['real_test_plants']).sum()} (x{p4['X'].shape[1]} subsets)")
    outp = Path(out)
    results = json.loads(outp.read_text(encoding="utf-8")) if outp.exists() else {"runs": []}
    done = {(r["experiment"], r["seed"]) for r in results["runs"]}

    def record(exp, seed, model, extra):
        r = {"experiment": exp, "seed": seed, "crop": crop, **extra, **real_eval(model, D, dev)}
        r["synthetic_test"] = metrics(T.evaluate(model, D.Xs_te, D.Ys_te, n_cls, dev))
        results["runs"].append(r)
        outp.write_text(json.dumps(results, indent=1), encoding="utf-8")
        log.text(fmt_result(r))

    def want(exp, seed):
        return (exp, seed) not in done and (not only or exp in only)

    def real_set(n, seed):
        X, Y, plants = D.real_train(n, seed)
        return X, Y, plants

    for seed in cfg["seeds"]:
        rng = np.random.default_rng(seed)
        for tag, mask in (("synth_only", D.tr_early), ("synth_all_days", D.tr_all)):
            if tag == "synth_all_days" and not cfg.get("run_all_days_ablation", True):
                continue
            need_ft = tag == "synth_only"
            fts = [f"synth_ft_n{n}" for n in cfg["finetune_n"]] + [f"synth_fteq_n{n}" for n in cfg.get("finetune_eq_n", [])]
            if not (want(tag, seed) or (need_ft and any(want(f, seed) for f in fts))):
                continue
            torch.manual_seed(seed)
            model = DGCNN(n_cls, k=cfg["knn"]).to(dev)
            Xs, Ys = syn["X"][mask], syn["Y"][mask]
            t0 = time.time()
            log.text(f"== {tag} seed {seed}: {len(Xs)} clouds, {cfg['synth_steps']} steps")
            T.train(model, Xs, Ys, n_cls, cfg["synth_steps"], cfg["batch"], cfg["lr_synth"], rng, seed, class_weights(Ys, n_cls), log.text, dev)
            if want(tag, seed):
                record(tag, seed, model, {"train_clouds": int(len(Xs)), "train_seconds": time.time() - t0})
            if need_ft:
                state = {k_: v.clone() for k_, v in model.state_dict().items()}
                for n in cfg["finetune_n"]:
                    exp = f"synth_ft_n{n}"
                    if not want(exp, seed):
                        continue
                    model.load_state_dict(state)
                    Xr, Yr, plants = real_set(n, seed)
                    t1 = time.time()
                    T.train(model, Xr, Yr, n_cls, cfg["ft_steps"], cfg["batch"], cfg["lr_ft"], np.random.default_rng(seed + 1000), seed,
                            class_weights(Yr, n_cls), log.text, dev)
                    record(exp, seed, model, {"train_plants": plants, "train_clouds": int(len(Xr)), "train_seconds": time.time() - t1})
                for n in cfg.get("finetune_eq_n", []):
                    exp = f"synth_fteq_n{n}"
                    if not want(exp, seed):
                        continue
                    model.load_state_dict(state)
                    Xr, Yr, plants = real_set(n, seed)
                    t1 = time.time()
                    T.train(model, Xr, Yr, n_cls, cfg["real_steps"], cfg["batch"], cfg["lr_real"], np.random.default_rng(seed + 3000), seed,
                            class_weights(Yr, n_cls), log.text, dev)
                    record(exp, seed, model, {"train_plants": plants, "train_clouds": int(len(Xr)), "train_seconds": time.time() - t1})
            del model
            if dev.type == "cuda":
                torch.cuda.empty_cache()
        for n in cfg["real_only_n"]:
            exp = f"real_only_n{n}"
            if not want(exp, seed):
                continue
            torch.manual_seed(seed)
            model = DGCNN(n_cls, k=cfg["knn"]).to(dev)
            Xr, Yr, plants = real_set(n, seed)
            t1 = time.time()
            log.text(f"== {exp} seed {seed}: plants {plants}")
            T.train(model, Xr, Yr, n_cls, cfg["real_steps"], cfg["batch"], cfg["lr_real"], np.random.default_rng(seed + 2000), seed,
                    class_weights(Yr, n_cls), log.text, dev)
            record(exp, seed, model, {"train_plants": plants, "train_clouds": int(len(Xr)), "train_seconds": time.time() - t1})
            del model
            if dev.type == "cuda":
                torch.cuda.empty_cache()
    log.text("done")


# ================================================================= A5 path
class Matrix:
    """Executes the expanded arm list with resume (results JSON, arm level; checkpoints, step level)."""

    def __init__(self, cfg, crop, out, log, dev, only=(), kill_after=0, kill_midarm=False, progress=None):
        self.cfg, self.crop, self.out, self.log, self.dev = cfg, crop, Path(out), log, dev
        self.D = Data(cfg, crop)
        self.only, self.kill_after, self.kill_midarm = set(only), kill_after, kill_midarm
        self.smoke = bool(cfg.get("smoke"))
        self.cache_hashes = cache_hashes(cfg, crop, self.out.parent)
        self.code = T.code_id()
        self.run_hash = T.short_hash({"cfg": {k: v for k, v in cfg.items() if k not in ("notes", "seeds")}, "caches": self.cache_hashes,
                                      "code": self.code, "crop": crop})
        self.ckpt_root = Path(cfg.get("ckpt_dir", self.out.parent / "ckpt"))
        self.results = json.loads(self.out.read_text(encoding="utf-8")) if self.out.exists() else {"runs": []}
        self.results["meta"] = {"config_hash": config_hash(cfg), "run_hash": self.run_hash, "cache_hashes": self.cache_hashes,
                                "code_id": self.code, "crop": crop, "smoke": self.smoke}
        self.done = {(r["experiment"], r["seed"]) for r in self.results["runs"]}
        self.recorded_now = 0
        self.progress = progress
        self.midarm_armed = False

    # -- paths / hashes
    def ckpt(self, exp, seed):
        return self.ckpt_root / self.run_hash / f"{exp}_s{seed}.pt"

    def pretrain_path(self, arm, seed):
        sf = arm.get("synthetic_file") or f"synthetic_{self.crop}.npz"
        sh = self.cache_hashes.get(sf) or self.cache_hashes[f"synthetic_{self.crop}.npz"]
        extra = {}  # only present when configured, so older checkpoint keys stay valid
        if self.cfg.get("synthetic_early_max_dse"):
            extra["dse_max"] = self.cfg["synthetic_early_max_dse"][self.crop]
        if self.cfg.get("synthetic_scanners"):
            extra["scanners"] = self.cfg["synthetic_scanners"]
        key = T.short_hash({"arm": {k: arm.get(k) for k in ("steps", "lr", "mask", "plateau", "pct_start")}, "knn": self.cfg["knn"],
                            "batch": self.cfg["batch"], "n_points": self.cfg.get("n_points"), "cache": sh, "seed": seed,
                            "day_max": self.cfg["synthetic_early_max_day"][self.crop], "v": T.TRAIN_VERSION, **extra})
        return self.ckpt_root / "pretrain" / f"{arm['name']}_{key}_s{seed}.pt"

    def new_model(self):
        return DGCNN(self.D.n_cls, k=self.cfg["knn"]).to(self.dev)

    # -- bookkeeping
    def record(self, exp, seed, model, extra, arm, budget, steps):
        r = {"experiment": exp, "seed": seed, "crop": self.crop, "arm": arm["name"], "kind": arm["kind"], "budget": budget,
             "steps": steps, **extra, **real_eval(model, self.D, self.dev, self.cfg.get("store_cloud_cm", False))}
        if arm["kind"] != "trivial":
            r["synthetic_test"] = metrics(T.evaluate(model, self.D.Xs_te, self.D.Ys_te, self.D.n_cls, self.dev))
        self.add(r)

    def add(self, r):
        self.results["runs"].append(r)
        self.done.add((r["experiment"], r["seed"]))
        T.atomic_write_json(self.out, self.results)
        self.log.text(fmt_result(r))
        self.log.event(phase="result", arm=r["experiment"], seed=r["seed"], plant_miou=r["pheno4d_test"]["plant_miou"],
                       miou=r["pheno4d_test"]["miou"])
        self.log.status(last_metric={"arm": r["experiment"], "seed": r["seed"], "plant_miou": r["pheno4d_test"]["plant_miou"]})
        if self.progress:
            self.progress.n_evals_left = max(0, self.progress.n_evals_left - 1)
        self.recorded_now += 1
        if self.kill_after and self.recorded_now >= self.kill_after:
            if self.kill_midarm:
                self.midarm_armed = True
            else:
                self.log.text(f"SMOKE-KILL after {self.recorded_now} recorded arms")
                os._exit(97)

    def hook(self):
        if not self.midarm_armed:
            return None

        def h(it):
            if it + 1 == SMOKE_STEPS // 2 + 5:  # past the step-10 checkpoint, before the arm ends
                self.log.text(f"SMOKE-KILL mid-arm at step {it + 1}")
                os._exit(97)
        return h

    def train_kwargs(self, exp, seed, arm, **kw):
        return dict(log=self.log, arm=exp, seed=seed, ckpt_path=self.ckpt(exp, seed), ckpt_every=self.cfg.get("ckpt_every", 200),
                    amp=self.cfg.get("amp", "bf16") == "bf16", progress=self.progress, hook=self.hook(), **kw)

    # -- arm kinds
    def pretrain(self, arm, seed):
        """Train (or load) the synthetic model of a `synth` arm. Returns (model, train_seconds, n_clouds, loaded)."""
        D = self.D
        syn, mask = D.synthetic(arm, self.smoke)
        Xs, Ys = syn["X"][mask], syn["Y"][mask]
        path = self.pretrain_path(arm, seed)
        torch.manual_seed(seed)
        model = self.new_model()
        steps = arm["steps"]
        if path.exists():
            ck = torch.load(path, map_location=self.dev, weights_only=False)
            if ck.get("step") == ck.get("steps"):
                model.load_state_dict(ck["model"])
                self.log.text(f"  pretrain artifact reused: {path.name}")
                self.log.event(phase="artifact", arm=arm["name"], seed=seed, path=str(path), reused=True)
                return model, 0.0, int(len(Xs)), True
        t0 = time.time()
        self.log.text(f"== {arm['name']} seed {seed}: {len(Xs)} clouds, {steps} steps")
        plateau = None
        pl = arm.get("plateau")
        if pl and self.D.val_early.any():
            vsel = np.flatnonzero(self.D.val_early)[:pl.get("val_clouds", 64)]
            Xv, Yv = D.syn["X"][vsel], D.syn["Y"][vsel]
            best = {"v": -1.0, "at": 0}

            def plateau(step):
                if step % pl["every"]:
                    return False
                v = metrics(T.evaluate(model, Xv, Yv, D.n_cls, self.dev))["miou"]
                model.train()
                self.log.event(phase="val", arm=arm["name"], seed=seed, step=step, val_miou=v)
                if v > best["v"] + pl["delta"]:
                    best.update(v=v, at=step)
                return step - best["at"] >= pl["patience"]
        T.train_arm(model, SingleSampler(Xs, Ys, self.cfg["batch"], np.random.default_rng(seed)), D.n_cls, steps, arm["lr"],
                    class_weights(Ys, D.n_cls), self.dev, phase="pretrain", plateau=plateau, pct_start=arm.get("pct_start", 0.1),
                    **{**self.train_kwargs(arm["name"], seed, arm), "ckpt_path": path})
        self.log.event(phase="artifact", arm=arm["name"], seed=seed, path=str(path), reused=False)
        return model, time.time() - t0, int(len(Xs)), False

    def run_one(self, e, seed):
        exp, arm, budget, kind = e["exp"], e["arm"], e["budget"], e["arm"]["kind"]
        D, cfg, dev = self.D, self.cfg, self.dev
        self.log.status(state="running", phase="arm", arm=exp, seed=seed)
        if kind == "trivial":
            res = {}
            Xtr, Ytr, _ = D.real_train(len(cfg["real_train_plants"]), seed)
            N = Xtr.shape[2]
            for name, (Xe, Ye) in (("pheno4d_test", (D.Xt, D.Yt)), ("tomatowur_all", (D.Xw, D.Yw))):
                if Xe is None:
                    continue
                tb = pf.trivial_baselines(Xtr.reshape(-1, N, 3), Ytr.reshape(-1, N), Xe, Ye, D.n_cls, metrics)["baselines"]
                res[name] = {k: {kk: vv for kk, vv in v.items() if kk != "rule"} for k, v in tb.items()}
            primary = res["pheno4d_test"]["height_radius"]
            r = {"experiment": exp, "seed": seed, "crop": self.crop, "arm": exp, "kind": kind, "budget": None, "steps": 0,
                 "pheno4d_test": primary, "trivial": res}
            if "tomatowur_all" in res:
                r["tomatowur_all"] = res["tomatowur_all"]["height_radius"]
            self.add(r)
            return
        if kind == "synth":
            model, secs, nc, _ = self.pretrain(arm, seed)
            self.record(exp, seed, model, {"train_clouds": nc, "train_seconds": secs}, arm, None, arm["steps"])
            return
        Xr, Yr, plants = D.real_train(budget, seed)
        cw = class_weights(Yr, D.n_cls)
        rng_real = np.random.default_rng(seed + 2000)
        t0 = time.time()
        torch.manual_seed(seed)
        extra = {"train_plants": plants, "train_clouds": int(len(Xr) * (Xr.shape[1] if Xr.ndim == 4 else 1))}
        if kind == "real":
            model = self.new_model()
            T.train_arm(model, SingleSampler(Xr, Yr, cfg["batch"], rng_real), D.n_cls, arm["steps"], arm["lr"], cw, dev,
                        **self.train_kwargs(exp, seed, arm))
        elif kind == "mixed":
            syn, mask = D.synthetic(arm, self.smoke)
            model = self.new_model()
            samp = MixedSampler(Xr, Yr, syn["X"][mask], syn["Y"][mask], cfg["batch"], rng_real, np.random.default_rng(seed + 4000),
                                syn_w=arm.get("syn_weight", 0.5), real_frac=arm.get("real_frac", 0.5))
            T.train_arm(model, samp, D.n_cls, arm["steps"], arm["lr"], cw, dev, **self.train_kwargs(exp, seed, arm))
            extra["synthetic_clouds"] = int(mask.sum())
        elif kind == "finetune":
            init = next(a for a in self.cfg["arms"] if a["name"] == arm["init"])
            model, _, _, _ = self.pretrain(init, seed)  # reuses the artifact, trains it only if missing
            bb, hd = T.backbone_head_params(model)
            steps = arm["steps"]
            T.train_arm(model, SingleSampler(Xr, Yr, cfg["batch"], rng_real), D.n_cls, steps, arm["lr_head"], cw, dev,
                        groups=[(bb, arm["lr_backbone"]), (hd, arm["lr_head"])], pct_start=arm.get("pct_start", 0.1),
                        freeze_bn_steps=int(arm.get("freeze_bn_frac", 0.25) * steps), **self.train_kwargs(exp, seed, arm))
            extra["init"] = arm["init"]
        else:
            raise HarnessError(f"unknown arm kind {kind}", EXIT_DATA)
        extra["train_seconds"] = time.time() - t0
        self.record(exp, seed, model, extra, arm, budget, arm["steps"])
        del model
        if dev.type == "cuda":
            torch.cuda.empty_cache()

    def run(self):
        ex = expand_arms(self.cfg, self.crop)
        todo = [(e, s) for s in self.cfg["seeds"] for e in ex
                if (e["exp"], s) not in self.done and (not self.only or e["exp"] in self.only)]
        spsd, _ = plan_steps(self.cfg, self.crop)
        if self.progress is None:
            self.progress = Progress(sum(e["arm"].get("steps", 0) for e, _ in todo), n_evals=len(todo))
        self.log.text(f"matrix {self.crop}: {len(todo)} arm-runs to do, {len(self.done)} already finished, "
                      f"{self.progress.total} steps planned")
        for e, s in todo:
            self.run_one(e, s)
        self.log.text("done")


# ---------------------------------------------------------------- hashes, preflight artefact
def cache_hashes(cfg, crop, out_dir):
    d = Path(cfg["data_dir"])
    names = [f"synthetic_{crop}.npz", f"pheno4d_{crop}.npz"] + (["tomatowur_tomato.npz"] if crop == "tomato" else [])
    for a in cfg.get("arms", []):
        if a.get("synthetic_file") and (d / a["synthetic_file"]).exists():
            names.append(a["synthetic_file"])
    cf = Path(out_dir) / "cache_hashes.json"
    return {n: T.cached_file_hash(d / n, cf) for n in dict.fromkeys(names)}


def preflight_path(out):
    return Path(out).with_suffix(".preflight.json")


def preflight_state(cfg, crop, out):
    return {"config_hash": config_hash(cfg), "cache_hashes": cache_hashes(cfg, crop, Path(out).parent), "code_id": T.code_id()}


def check_preflight(cfg, crop, out):
    p = preflight_path(out)
    if not p.exists():
        raise HarnessError(f"no preflight at {p}: run with --preflight first", EXIT_DATA)
    saved = json.loads(p.read_text(encoding="utf-8"))
    now = preflight_state(cfg, crop, out)
    diff = [k for k in now if saved.get(k) != now[k]]
    if diff or not saved.get("ok"):
        raise HarnessError(f"preflight stale or failed (differs: {diff}, ok={saved.get('ok')}); rerun --preflight", EXIT_DATA)


def gate_gpu(log, dev, force=False):
    if dev.type != "cuda":
        return
    pids = {os.getpid()} | {int(x) for x in os.environ.get("CROPSIM_GPU_PARENT", "").split(",") if x.isdigit()}
    reasons = T.gpu_busy(own_pid=pids)
    if reasons:
        log.text("GPU busy: " + "; ".join(reasons))
        if not force:
            raise HarnessError("GPU busy (one GPU job at a time): " + "; ".join(reasons), EXIT_BUDGET)


# ---------------------------------------------------------------- phases
def phase_overfit(cfg, crop, dev, log, D=None):
    D = D or Data(cfg, crop)
    res = {}
    cw_ok = True
    p4 = D.p4
    pool = np.isin(p4["plant"], cfg["real_train_plants"])
    Xr = p4["X"][pool][:, 0][:4]
    Yr = p4["Y"][pool][:, 0][:4]
    mk = lambda: DGCNN(D.n_cls, k=cfg["knn"])  # noqa: E731
    res["real"] = T.overfit_one_batch(mk, Xr, Yr, D.n_cls, dev, amp=cfg.get("amp", "bf16") == "bf16")
    Xs, Ys = D.syn["X"][D.tr_early][:4], D.syn["Y"][D.tr_early][:4]
    res["synthetic"] = T.overfit_one_batch(mk, Xs, Ys, D.n_cls, dev, amp=cfg.get("amp", "bf16") == "bf16")
    for k, v in res.items():
        log.text(f"overfit {k}: ok={v['ok']} mIoU {v['miou']} loss {v['loss0']:.3f} -> {v['loss']:.4f}")
        cw_ok &= v["ok"]
    return cw_ok, res


def phase_bench(cfg, crop, dev, log, D=None, allow_over=False):
    D = D or Data(cfg, crop)
    mk = lambda: DGCNN(D.n_cls, k=cfg["knn"])  # noqa: E731
    sps = T.bench_steps(mk, D.syn["X"][D.tr_early], D.syn["Y"][D.tr_early], D.n_cls, dev, cfg["batch"],
                        amp=cfg.get("amp", "bf16") == "bf16")
    model = mk().to(dev)
    t = time.time()
    T.evaluate(model, D.Xt, D.Yt, D.n_cls, dev)
    eval_s = (time.time() - t) + (0.0 if D.Xw is None else 0.0)
    if D.Xw is not None:
        t = time.time()
        T.evaluate(model, D.Xw, D.Yw, D.n_cls, dev)
        eval_s += time.time() - t
    t = time.time()
    T.evaluate(model, D.Xs_te, D.Ys_te, D.n_cls, dev)
    eval_s += time.time() - t
    ex = expand_arms(cfg, crop) if is_a5(cfg) else []
    steps_seed, _ = plan_steps(cfg, crop) if is_a5(cfg) else (0, 0)
    n_runs = len(cfg["seeds"]) * len(ex)
    total_steps = steps_seed * len(cfg["seeds"])
    eta_s = total_steps * sps + n_runs * eval_s
    per_phase = {}
    for e in ex:
        per_phase[e["arm"]["name"]] = per_phase.get(e["arm"]["name"], 0.0) + len(cfg["seeds"]) * (e["arm"].get("steps", 0) * sps + eval_s)
    budget = cfg.get("time_budget_min", 90)
    info = {"s_per_step": round(sps, 4), "clouds_per_s": round(cfg["batch"] / sps, 1), "eval_s": round(eval_s, 2), "total_steps": total_steps,
            "arm_runs": n_runs, "eta_min": round(eta_s / 60, 1), "budget_min": budget, "peak_gib": T.gpu_mem_gib(),
            "eta_by_arm_min": {k: round(v / 60, 1) for k, v in per_phase.items()}}
    log.text(f"throughput {info['s_per_step'] * 1000:.0f} ms/step ({info['clouds_per_s']} clouds/s), eval {eval_s:.1f}s, "
             f"ETA {info['eta_min']} min (budget {budget} min)")
    ok = allow_over or info["eta_min"] <= budget
    info["ok"] = bool(ok)
    return ok, info


def phase_preflight(cfg, crop, out, dev, log, allow_over=False, force_gpu=False):
    t0 = time.time()
    D = Data(cfg, crop)
    rep, code = pf.run_cpu_checks(cfg, crop, D.syn, D.p4, D.wur, log=log.text)
    log.event(phase="preflight_cpu", status=rep["status"], seconds=rep["seconds"])
    state = preflight_state(cfg, crop, out)
    result = {**state, "ok": False, "cpu": rep, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if code:
        T.atomic_write_json(preflight_path(out), result)
        raise HarnessError("data/label sanity failed (see preflight json)", code)
    gate_gpu(log, dev, force_gpu)
    ok, ov = phase_overfit(cfg, crop, dev, log, D)
    result["overfit"] = ov
    if not ok:
        T.atomic_write_json(preflight_path(out), result)
        raise HarnessError("overfit-one-batch failed", EXIT_OVERFIT)
    ok, bn = phase_bench(cfg, crop, dev, log, D, allow_over)
    result["bench"] = bn
    result["ok"] = bool(ok)
    result["seconds"] = round(time.time() - t0, 1)
    T.atomic_write_json(preflight_path(out), result)
    if not ok:
        raise HarnessError(f"ETA {bn['eta_min']} min exceeds budget {bn['budget_min']} min (use --allow-over-budget)", EXIT_BUDGET)
    log.text(f"preflight OK in {result['seconds']}s -> {preflight_path(out)}")


def phase_smoke(cfg, crop, out, log):
    """Full matrix path at 30 steps/arm, seed 0, 8 test clouds. Killed after 2 recorded arms plus mid-arm, then resumed;
    resume must skip finished arms and reproduce identical JSON entries. Also exercises the paired statistics."""
    t0 = time.time()
    sdir = Path(out).parent / f"smoke_{crop}"
    if sdir.exists():
        import shutil
        shutil.rmtree(sdir)
    sdir.mkdir(parents=True)
    scfg = smoke_config(cfg)
    cpath = sdir / "config_smoke.json"
    cpath.write_text(json.dumps(scfg, indent=1), encoding="utf-8")
    sout = sdir / f"results_{crop}.json"
    base = [sys.executable, "-I", "-X", "utf8", str(SELF), "--config", str(cpath), "--crop", crop, "--out", str(sout),
            "--log-dir", str(sdir), "--run"]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "CROPSIM_GPU_PARENT": str(os.getpid())}
    r1 = subprocess.run(base + ["--kill-after", "2", "--kill-midarm"], env=env, capture_output=True, text=True)
    log.text(f"smoke pass 1 exit {r1.returncode} (expected 97)")
    if r1.returncode != 97:
        raise HarnessError(f"smoke pass 1 did not stop at the kill point (exit {r1.returncode}): {r1.stdout[-600:]} {r1.stderr[-600:]}", EXIT_SMOKE)
    first = json.loads(sout.read_text(encoding="utf-8"))["runs"]
    r2 = subprocess.run(base, env=env, capture_output=True, text=True)
    log.text(f"smoke pass 2 exit {r2.returncode}")
    if r2.returncode != 0:
        raise HarnessError(f"smoke resume failed (exit {r2.returncode}): {r2.stdout[-800:]} {r2.stderr[-800:]}", EXIT_SMOKE)
    final = json.loads(sout.read_text(encoding="utf-8"))["runs"]
    problems = []
    if final[:len(first)] != first:
        problems.append("finished-arm entries changed after resume")
    names = [r["experiment"] for r in final]
    if len(names) != len(set(names)):
        problems.append("duplicate entries after resume")
    want = [e["exp"] for e in expand_arms(scfg, crop)]
    if sorted(names) != sorted(want):
        problems.append(f"entries {sorted(set(want) ^ set(names))} differ from the arm plan")
    ev = [json.loads(l) for l in Path(sdir / f"{log_prefix(cfg)}_{crop}_run.jsonl").read_text(encoding="utf-8").splitlines()]
    if not any(e.get("phase") == "resume" for e in ev):
        problems.append("no step-level resume event logged")
    if not any(e.get("phase") == "artifact" and e.get("reused") for e in ev):
        problems.append("pretrain artifact was not reused by a later arm")
    st = json.loads((sdir / f"{log_prefix(cfg)}_{crop}_run.status.json").read_text(encoding="utf-8"))
    if st.get("state") != "done":
        problems.append(f"status.json state {st.get('state')}")
    stats = {}
    byname = {r["experiment"]: r for r in final}
    for a, b in (("S0", "R_p4"), ("M_p1", "R_p1")):
        if a in byname and b in byname and "pheno4d_test_cloud_cm" in byname[a] and "pheno4d_test_cloud_cm" in byname[b]:
            stats[f"{a}-{b}"] = T.paired_bootstrap(byname[a]["pheno4d_test_cloud_cm"], byname[b]["pheno4d_test_cloud_cm"], n_boot=200)
    if not stats:
        problems.append("paired statistics could not run (missing arms or per-cloud confusion)")
    (sdir / "smoke_summary.json").write_text(json.dumps({"problems": problems, "paired": stats, "arms": names}, indent=1), encoding="utf-8")
    secs = time.time() - t0
    log.text(f"smoke {'FAILED ' + str(problems) if problems else 'OK'} in {secs:.0f}s ({len(final)} arm-runs); paired {stats}")
    if problems:
        raise HarnessError("smoke failed: " + "; ".join(problems), EXIT_SMOKE)
    if secs > 180:
        log.text(f"WARNING: smoke took {secs:.0f}s > 180s budget")


# ---------------------------------------------------------------- main
def main():
    T.suppress_error_dialogs()
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--crop", required=True)
    ap.add_argument("--out", required=True, help="results JSON")
    ap.add_argument("--only", default="", help="comma list of experiment names to run (default all)")
    ap.add_argument("--log-dir", default=None, help="A5 logs a50_<crop>_<phase>.{log,jsonl,status.json}; default <out dir>")
    ap.add_argument("--n-points", type=int, default=None, help="override config n_points (first N of the cached points)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--run", action="store_true")
    g.add_argument("--preflight", action="store_true")
    g.add_argument("--overfit", action="store_true")
    g.add_argument("--bench", action="store_true")
    g.add_argument("--smoke", action="store_true")
    ap.add_argument("--allow-over-budget", action="store_true")
    ap.add_argument("--force-gpu", action="store_true", help="run although another GPU job is detected (not for queued runs)")
    ap.add_argument("--skip-preflight-check", action="store_true")
    ap.add_argument("--kill-after", type=int, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--kill-midarm", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    cfg = load_config(a.config)
    if a.n_points:
        cfg["n_points"] = a.n_points
    T.set_determinism(bool(cfg.get("deterministic", False)))
    crop = a.crop
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    a5 = is_a5(cfg)
    phase = "preflight" if a.preflight else "overfit" if a.overfit else "bench" if a.bench else "smoke" if a.smoke else "run"
    if a5:
        ld = Path(a.log_dir) if a.log_dir else out.parent
        log = RunLog(ld / f"{log_prefix(cfg)}_{crop}_{phase}", stall_s=cfg.get("stall_s", 120))
    else:
        log = RunLog(out)  # legacy: <out>.log as in A4
    dev = T.get_device()
    code = 0
    try:
        log.header(config=a.config, config_hash=config_hash(cfg), crop=crop, run_phase=phase, code_id=T.code_id(), python=sys.version.split()[0])
        log.status(state="running", phase=phase)
        if phase in ("run", "overfit", "bench", "preflight") and dev.type == "cuda" and not a.preflight:
            gate_gpu(log, dev, a.force_gpu)
        if phase == "run" and not a5:
            run_legacy(cfg, crop, out, set(filter(None, a.only.split(","))), log, dev)
        elif phase == "run":
            if not a.skip_preflight_check and not cfg.get("smoke"):
                check_preflight(cfg, crop, out)
            log.start_watchdog()
            Matrix(cfg, crop, out, log, dev, set(filter(None, a.only.split(","))), a.kill_after, a.kill_midarm).run()
        elif phase == "preflight":
            phase_preflight(cfg, crop, out, dev, log, a.allow_over_budget, a.force_gpu)
        elif phase == "overfit":
            ok, _ = phase_overfit(cfg, crop, dev, log)
            code = 0 if ok else EXIT_OVERFIT
        elif phase == "bench":
            ok, _ = phase_bench(cfg, crop, dev, log, allow_over=a.allow_over_budget)
            code = 0 if ok else EXIT_BUDGET
        elif phase == "smoke":
            gate_gpu(log, dev, a.force_gpu)
            phase_smoke(cfg, crop, out, log)
        log.status(state="done" if code == 0 else "failed", exit_code=code, pct=100.0 if code == 0 else None)
    except HarnessError as e:
        code = e.code
        log.text(f"ERROR (exit {code}): {e}")
        log.event(phase="error", exit_code=code, message=str(e))
        log.status(state="failed", exit_code=code, message=str(e))
    except Exception as e:  # noqa: BLE001
        code = EXIT_EXC
        log.text(f"UNEXPECTED EXCEPTION (exit {code}):\n{T.format_exc()}")
        log.event(phase="error", exit_code=code, message=repr(e))
        log.status(state="failed", exit_code=code, message=repr(e))
    log.stop()
    sys.exit(code)


if __name__ == "__main__":
    main()
