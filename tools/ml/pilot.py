"""A5.7 pilot (docs/TRACK_A_IMPROVEMENT_PLAN.md 3.7): step budgets and the 2048-vs-4096 points decision.

Dev split: Pheno4D plant 4 held out (all days, all K subsets); training plants {1,2,3}. Pheno4D test plants (5..7) and TomatoWUR
are dropped from memory right after loading and are never evaluated. TomatoWUR is not even opened. The run records
`test_looks: 0` in the results JSON and asserts it.

Runs (tomato, one GPU job at a time, same optimiser/sampler/guards as the matrix via trainer.train_arm):
  curves    R (1 plant, plant 1) and S0 (synthetic early train) trained with one 1600-step OneCycle schedule, dev metric every 100 steps,
            at N=2048 and N=4096 (real: seeds 0,1; synthetic: seed 0)
  verify    full-schedule short runs at the candidate budgets (an intermediate point of a long OneCycle run is at a higher LR than
            the end of a short schedule, so the curve alone does not prove a short budget)

usage (python -I -X utf8): pilot.py --config pilot_config.json --out-dir <dir> --log-dir out/logs [--steps 1600] [--wait-min 120]
"""
import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import preflight as pf  # noqa: E402
import trainer as T  # noqa: E402
from trainer import DGCNN, RunLog, SingleSampler, class_weights, metrics  # noqa: E402

DEV_PLANT = 4
TRAIN_POOL = [1, 2, 3]
EVAL_EVERY = 100


class GpuSampler:
    """Samples nvidia-smi utilisation and memory every few seconds on a thread."""

    def __init__(self, every=5.0):
        self.every, self.util, self.mem, self._stop = every, [], [], threading.Event()
        self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self._stop.wait(self.every):
            try:
                o = T._smi(["--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"]).strip().splitlines()[0]
                u, m = [float(x) for x in o.split(",")]
                self.util.append(u)
                self.mem.append(m)
            except Exception:  # noqa: BLE001
                pass

    def start(self):
        self.t.start()

    def stop(self):
        self._stop.set()

    def summary(self):
        if not self.util:
            return {}
        return {"mean_util_pct": round(float(np.mean(self.util)), 1), "p10_util_pct": round(float(np.percentile(self.util, 10)), 1),
                "max_mem_used_mib": max(self.mem), "samples": len(self.util)}


def load_data(cfg, n):
    syn = dict(np.load(Path(cfg["data_dir"]) / "synthetic_tomato.npz"))
    p4 = dict(np.load(Path(cfg["data_dir"]) / "pheno4d_tomato.npz"))
    for d in (syn, p4):
        d["X"], d["Y"] = d["X"][..., :n, :], d["Y"][..., :n]
    keep = np.isin(p4["plant"], TRAIN_POOL + [DEV_PLANT])  # drop the test plants (5..7) from memory
    assert not np.isin(p4["plant"][keep], cfg["real_test_plants"]).any()
    p4 = {k: (v[keep] if hasattr(v, "shape") and len(v) == len(keep) else v) for k, v in p4.items()}
    return syn, p4


def main():
    T.suppress_error_dialogs()
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--log-dir", default="out/logs")
    ap.add_argument("--steps", type=int, default=1600)
    ap.add_argument("--wait-min", type=float, default=120)
    ap.add_argument("--plan", default="full", choices=["full", "quick"])
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8-sig"))
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    res_path = out_dir / "pilot_results.json"
    log = RunLog(Path(a.log_dir) / "a57pilot_pilot", stall_s=300)
    dev = T.get_device()
    log.header(config=a.config, run_phase="pilot", code_id=T.code_id(), dev_plant=DEV_PLANT, train_pool=TRAIN_POOL)
    code = 0
    gpu = GpuSampler()
    try:
        # one GPU job at a time
        deadline = time.time() + a.wait_min * 60
        while True:
            busy = T.gpu_busy(own_pid=os.getpid())
            if not busy:
                break
            log.text("GPU busy: " + "; ".join(busy))
            log.status(state="waiting", message="; ".join(busy))
            if time.time() > deadline:
                raise T.HarnessError("GPU stayed busy beyond --wait-min", T.EXIT_BUDGET)
            time.sleep(30)
        res = json.loads(res_path.read_text(encoding="utf-8")) if res_path.exists() else {"runs": []}
        res["meta"] = {"dev_plant": DEV_PLANT, "train_pool": TRAIN_POOL, "test_looks": 0, "tomatowur_opened": False,
                       "code_id": T.code_id(), "config": a.config, "steps_curve": a.steps, "eval_every": EVAL_EVERY}
        done = {r["name"] for r in res["runs"]}
        full = a.steps
        plan = []  # (name, kind, n, steps, seed)
        for seed in (0, 1):
            for n in (2048, 4096):
                plan.append((f"R_N{n}_s{seed}_curve{full}", "real", n, full, seed))
            if seed == 0:
                for n in (2048, 4096):
                    plan.append((f"S0_N{n}_s0_curve{full}", "synth", n, full, 0))
        for st in (200, 400, 800):
            plan.append((f"R_N2048_s0_steps{st}", "real", 2048, st, 0))
        for st in (400, 800):
            plan.append((f"S0_N2048_s0_steps{st}", "synth", 2048, st, 0))
        todo = [p for p in plan if p[0] not in done]
        total = sum(p[3] for p in todo)
        prog = T.Progress(total, n_evals=0)
        log.text(f"pilot: {len(todo)} runs, {total} steps")
        log.start_watchdog()
        gpu.start()
        t_all = time.time()
        cache = {}
        for name, kind, n, steps, seed in todo:
            if n not in cache:
                cache[n] = load_data(cfg, n)
            syn, p4 = cache[n]
            dmask = p4["plant"] == DEV_PLANT
            Xd = p4["X"][dmask].reshape(-1, n, 3)
            Yd = p4["Y"][dmask].reshape(-1, n)
            day_max = cfg["synthetic_early_max_day"]["tomato"]
            s_tr = (syn["split"] == "train") & (syn["day"] <= day_max)
            s_va = np.flatnonzero((syn["split"] == "val") & (syn["day"] <= day_max))[:64]
            if kind == "real":
                mask, plants = pf.select_real_train(p4["plant"], p4["day"], TRAIN_POOL, "p1", seed)
                assert DEV_PLANT not in plants and not set(plants) & set(cfg["real_test_plants"])
                Xr, Yr = p4["X"][mask], p4["Y"][mask]
                sampler = SingleSampler(Xr, Yr, cfg["batch"], np.random.default_rng(seed + 2000))
                cw = class_weights(Yr, 3)
                train_clouds = int(len(Xr) * Xr.shape[1])
            else:
                plants = []
                Xs, Ys = syn["X"][s_tr], syn["Y"][s_tr]
                sampler = SingleSampler(Xs, Ys, cfg["batch"], np.random.default_rng(seed))
                cw = class_weights(Ys, 3)
                train_clouds = int(len(Xs))
            torch.manual_seed(seed)
            model = DGCNN(3, k=cfg["knn"]).to(dev)
            curve = []
            t0 = time.time()
            n_ev = [0]

            def cb(step, model=model, name=name, Xd=Xd, Yd=Yd, s_va=s_va, syn=syn, curve=curve):
                if step % EVAL_EVERY and step != steps:
                    return False
                m = metrics(T.evaluate(model, Xd, Yd, 3, dev))
                row = {"step": step, "dev_miou": m["miou"], "dev_plant_miou": m["plant_miou"], "dev_oa": m["oa"], "dev_iou": m["iou"]}
                if kind == "synth" and len(s_va):
                    row["synth_val_miou"] = metrics(T.evaluate(model, syn["X"][s_va], syn["Y"][s_va], 3, dev))["miou"]
                curve.append(row)
                log.event(phase="dev", arm=name, seed=seed, **row)
                log.text(f"  dev {name} step {step}: miou {m['miou']:.3f} plant {m['plant_miou']:.3f}")
                log.beat()
                model.train()
                return False

            log.text(f"== {name}: {kind} N={n} steps={steps} seed={seed} plants={plants} train clouds={train_clouds}")
            T.train_arm(model, sampler, 3, steps, 2e-3, cw, dev, log=log, arm=name, seed=seed, phase="pilot",
                        ckpt_path=out_dir / "ckpt" / f"{name}.pt", ckpt_every=cfg.get("ckpt_every", 200),
                        amp=cfg.get("amp", "bf16") == "bf16", progress=prog, plateau=cb, pct_start=0.1)
            secs = time.time() - t0
            if not curve or curve[-1]["step"] != steps:
                cb(steps)
            res["runs"].append({"name": name, "kind": kind, "n_points": n, "steps": steps, "seed": seed, "train_plants": plants,
                                "train_clouds": train_clouds, "train_seconds": round(secs, 1),
                                "s_per_step": round(secs / steps, 4), "curve": curve})
            res["runs"] = [r for r in res["runs"]]
            T.atomic_write_json(res_path, res)
            del model
            torch.cuda.empty_cache()
        res["wall_s"] = round(time.time() - t_all, 1)
        res["gpu"] = gpu.summary()
        assert res["meta"]["test_looks"] == 0
        T.atomic_write_json(res_path, res)
        log.status(state="done", exit_code=0, pct=100.0)
    except T.HarnessError as e:
        code = e.code
        log.text(f"ERROR (exit {code}): {e}")
        log.status(state="failed", exit_code=code, message=str(e))
    except Exception as e:  # noqa: BLE001
        code = T.EXIT_EXC
        log.text(f"UNEXPECTED EXCEPTION:\n{T.format_exc()}")
        log.status(state="failed", exit_code=code, message=repr(e))
    gpu.stop()
    log.stop()
    sys.exit(code)


if __name__ == "__main__":
    main()
