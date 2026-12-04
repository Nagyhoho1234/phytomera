"""Driver tests on tiny CPU caches: arm expansion, hold-out guards, end-to-end smoke with kill-and-resume, legacy path."""
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import sim2real as S
import trainer as T
from conftest import tiny_cfg

ML = Path(S.__file__).resolve().parent


def test_expand_arms_matches_plan_for_shipped_configs():
    cfg = S.load_config(ML / "config_a5.json")
    names = [e["exp"] for e in S.expand_arms(cfg, "tomato")]
    assert names == ["T0", "S0", "R_c1", "R_p1", "R_p4", "M_c1", "M_p1", "M_p4", "F_p1", "A-v1", "A-L", "A-LD"]
    spp, trained = S.plan_steps(cfg, "tomato")
    assert trained == 11 and spp == 800 + 3 * 400 + 3 * 400 + 400 + 3 * 800  # plan 4.2: 11 trained arms per seed
    assert [e["exp"] for e in S.expand_arms(cfg, "maize")] == ["T0", "S0", "R_p1"]
    v1 = S.load_config(ML / "config_a5_v1.json")
    assert not any(e["exp"].startswith("A-") for e in S.expand_arms(v1, "tomato"))


def test_legacy_configs_are_detected():
    assert not S.is_a5(S.load_config(ML / "config_a4.json"))
    assert not S.is_a5(S.load_config(ML / "config_a4_fteq.json"))
    assert S.is_a5(S.load_config(ML / "config_a5.json"))


def test_smoke_config_shrinks_everything():
    s = S.smoke_config(S.load_config(ML / "config_a5.json"))
    assert s["seeds"] == [0] and all(a.get("steps", 30) == 30 for a in s["arms"]) and s["smoke_test_clouds"] == 8
    assert not any("plateau" in a for a in s["arms"])


def test_holdout_assertion_blocks_test_plants(tiny_data):
    cfg = tiny_cfg(tiny_data)
    D = S.Data(cfg, "tomato")
    X, Y, plants = D.real_train("p4", 0)
    assert set(plants) == {1, 2, 3, 4}
    D.cfg = dict(cfg, real_train_plants=[1, 2, 5, 6])  # misconfigured pool containing test plants
    with pytest.raises(T.HarnessError) as e:
        D.real_train("p4", 0)
    assert e.value.code == 14


def test_training_set_builders_never_touch_tomatowur():
    src = inspect.getsource(S.Data.real_train) + inspect.getsource(S.Data.synthetic) + inspect.getsource(S.Matrix.run_one)
    assert "wur" not in src.replace("Xw", "").replace("tomatowur_all", "").replace("self.wur", "")
    # the only users of the TomatoWUR arrays are the evaluation helpers
    assert "D.Xw" in inspect.getsource(S.real_eval)


def run_cli(args, env=None):
    e = {**os.environ, "CROPSIM_DEVICE": "cpu", "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", **(env or {})}  # no thread oversubscription on a busy host
    return subprocess.run([sys.executable, "-X", "utf8", str(ML / "sim2real.py"), *args], capture_output=True, text=True, env=e, timeout=900)


def test_smoke_kill_and_resume_end_to_end_cpu(tiny_data, tmp_path):
    cfg = tiny_cfg(tiny_data)
    cfg["arms"].append({"name": "R4", "kind": "real", "budgets": ["p4"], "steps": 30, "lr": 0.002})
    cp = tmp_path / "cfg.json"
    cp.write_text(json.dumps(cfg))
    out = tmp_path / "o" / "results_tomato.json"
    r = run_cli(["--config", str(cp), "--crop", "tomato", "--out", str(out), "--log-dir", str(tmp_path / "logs"), "--smoke"])
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    sd = out.parent / "smoke_tomato"
    summ = json.loads((sd / "smoke_summary.json").read_text())
    assert summ["problems"] == []
    runs = json.loads((sd / "results_tomato.json").read_text())["runs"]
    assert {r["experiment"] for r in runs} == {"T0", "S0", "R_c1", "R_p1", "M_p1", "F_p1", "R4_p4"}
    st = json.loads((sd / "a50_tomato_run.status.json").read_text())
    assert st["state"] == "done" and st["exit_code"] == 0
    t0 = next(r for r in runs if r["experiment"] == "T0")
    assert "trivial" in t0 and "pheno4d_test" in t0  # floor recorded
    first = (sd / "a50_tomato_run.jsonl").read_text().splitlines()[0]
    assert json.loads(first)["phase"] == "header" and "config_hash" in first


def test_preflight_required_for_run_and_stale_detection(tiny_data, tmp_path):
    cfg = tiny_cfg(tiny_data)
    cp = tmp_path / "cfg.json"
    cp.write_text(json.dumps(cfg))
    out = tmp_path / "o" / "results_tomato.json"
    args = ["--config", str(cp), "--crop", "tomato", "--out", str(out)]
    r = run_cli(args + ["--run"])
    assert r.returncode == 10 and "preflight" in (r.stdout + r.stderr)
    r = run_cli(args + ["--preflight"])
    assert r.returncode in (0, 11), r.stdout[-1500:]  # CPU overfit of 150 steps may or may not reach the bar; checked elsewhere
    pj = json.loads(S.preflight_path(out).read_text())
    assert pj["cpu"]["status"] == "pass" and {"config_hash", "cache_hashes", "code_id"} <= set(pj)
    if r.returncode == 0:
        cfg["knn"] = 3  # changed config -> stale preflight
        cp.write_text(json.dumps(cfg))
        r = run_cli(args + ["--run"])
        assert r.returncode == 10 and "stale" in (r.stdout + r.stderr)


def test_legacy_path_runs_and_keeps_experiment_names(tiny_data, tmp_path):
    cfg = tiny_cfg(tiny_data, a5=False)
    cfg["knn"] = 4
    cp = tmp_path / "cfg.json"
    cp.write_text(json.dumps(cfg))
    out = tmp_path / "o" / "results_tomato.json"
    r = run_cli(["--config", str(cp), "--crop", "tomato", "--out", str(out)])
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    runs = json.loads(out.read_text())["runs"]
    assert [x["experiment"] for x in runs] == ["synth_only", "synth_ft_n1", "real_only_n1"]
    assert {"pheno4d_test", "tomatowur_all", "synthetic_test", "train_plants"} <= set(runs[1])
    assert out.with_suffix(".log").exists()
    # rerun skips finished experiments (arm-level resume)
    r = run_cli(["--config", str(cp), "--crop", "tomato", "--out", str(out)])
    assert r.returncode == 0 and len(json.loads(out.read_text())["runs"]) == 3


def test_divergence_exit_code_20_from_cli(tiny_data, tmp_path):
    cfg = tiny_cfg(tiny_data, a5=False)
    d = Path(cfg["data_dir"])
    z = dict(np.load(d / "synthetic_tomato.npz"))
    z["X"][:] = np.nan
    np.savez(d / "synthetic_tomato.npz", **z)
    cp = tmp_path / "cfg.json"
    cp.write_text(json.dumps(cfg))
    r = run_cli(["--config", str(cp), "--crop", "tomato", "--out", str(tmp_path / "o" / "r.json")])
    assert r.returncode == 20, r.stdout[-1500:]
