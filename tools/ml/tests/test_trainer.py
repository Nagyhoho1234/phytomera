import json
import time

import numpy as np
import pytest
import torch
import torch.nn.functional as F

import trainer as T
from conftest import N, make_set

DEV = torch.device("cpu")


def mk():
    return T.DGCNN(3, k=4, emb=32, width=16)


class Quiet:
    """RunLog stand-in recording events."""

    def __init__(self):
        self.events, self.lines = [], []

    def text(self, m):
        self.lines.append(m)

    def event(self, **k):
        self.events.append(k)

    def status(self, **k):
        pass

    def beat(self):
        pass


def test_overfit_one_batch_passes_and_detects_broken_labels():
    rng = np.random.default_rng(0)
    X, Y = make_set(rng, 4)
    r = T.overfit_one_batch(mk, X, Y, 3, DEV, steps=150, amp=False)
    assert r["ok"], r
    Ybad = np.random.default_rng(1).integers(0, 3, Y.shape).astype(np.uint8)  # labels unrelated to geometry, per-point random
    assert not T.overfit_one_batch(mk, X, Ybad, 3, DEV, steps=60, amp=False)["ok"]


def _train(steps, ckpt, hook=None, seed=0, every=5, sampler=None, **kw):
    rng = np.random.default_rng(seed)
    X, Y = make_set(np.random.default_rng(5), 8)
    torch.manual_seed(seed)
    m = mk()
    s = sampler or T.SingleSampler(X, Y, 4, rng)
    T.train_arm(m, s, 3, steps, 2e-3, [1, 1, 1], DEV, ckpt_path=ckpt, ckpt_every=every, hook=hook, amp=False, **kw)
    return m


def test_step_level_resume_is_bit_identical(tmp_path):
    ref = _train(12, tmp_path / "ref.pt")

    class Crash(Exception):
        pass

    def boom(it):
        if it == 7:
            raise Crash

    ck = tmp_path / "a.pt"
    with pytest.raises(Crash):
        _train(12, ck, hook=boom)
    assert torch.load(ck, weights_only=False)["step"] == 5  # last periodic checkpoint
    log = Quiet()
    res = _train(12, ck, log=log)
    assert any(e.get("phase") == "resume" and e["step"] == 5 for e in log.events)
    for (k, a), (_, b) in zip(ref.state_dict().items(), res.state_dict().items()):
        assert torch.equal(a, b), k
    assert torch.load(ck, weights_only=False)["step"] == 12


def test_nan_guard_raises_divergence_20_and_saves_last_good(tmp_path):
    X, Y = make_set(np.random.default_rng(5), 8)
    X[:] = np.nan
    ck = tmp_path / "n.pt"
    with pytest.raises(T.Divergence) as e:
        _train(10, ck, sampler=T.SingleSampler(X, Y, 4, np.random.default_rng(0)))
    assert e.value.code == 20
    assert (tmp_path / "n.lastgood.pt").exists()


def test_loss_blowup_guard(tmp_path):
    X, Y = make_set(np.random.default_rng(5), 4)

    class Flip(T.SingleSampler):
        def batch(self, it):
            x, y, sw = super().batch(it)
            if it >= 40:  # labels become unrelated to the input -> loss climbs
                y = np.random.default_rng(it).integers(0, 3, y.shape).astype(np.int64)
            return x, y, sw
    with pytest.raises(T.Divergence) as e:
        _train(160, tmp_path / "b.pt", sampler=Flip(X, Y, 4, np.random.default_rng(0)), every=0)
    assert e.value.code == 20 and "50 steps" in str(e.value)


def test_weighted_loss_matches_cross_entropy_and_downweights():
    torch.manual_seed(0)
    out = torch.randn(4, 3, 10)
    y = torch.randint(0, 3, (4, 10))
    y[0, :3] = 255
    w = torch.tensor([1.0, 2.0, 0.5])
    ref = F.cross_entropy(out, y, weight=w, ignore_index=255)
    assert torch.allclose(T.weighted_loss(out, y, w), ref)
    assert torch.allclose(T.weighted_loss(out, y, w, torch.ones(4)), ref, atol=1e-6)
    sw = torch.tensor([1.0, 1.0, 0.5, 0.5])
    assert not torch.allclose(T.weighted_loss(out, y, w, sw), ref)


def test_mixed_sampler_composition_and_weights():
    rng = np.random.default_rng(0)
    Xr, Yr = make_set(rng, 3, 4)
    Xs, Ys = make_set(rng, 10)
    s = T.MixedSampler(Xr, Yr, Xs, Ys, 8, np.random.default_rng(1), np.random.default_rng(2), syn_w=0.5)
    x, y, sw = s.batch(0)
    assert x.shape == (8, N, 3) and y.shape == (8, N) and y.dtype == np.int64
    assert sw.tolist() == [1.0] * 4 + [0.5] * 4
    st = s.get_state()
    a = s.batch(1)[0]
    s.set_state(st)
    assert np.array_equal(a, s.batch(1)[0])  # RNG state round-trips (needed for resume)


def test_layerwise_lr_groups_and_bn_freeze(tmp_path):
    m = mk()
    bb, hd = T.backbone_head_params(m)
    ids_b, ids_h = {id(p) for p in bb}, {id(p) for p in hd}
    assert not ids_b & ids_h and ids_b | ids_h == {id(p) for p in m.parameters()} and hd
    m = mk()
    bb, hd = T.backbone_head_params(m)
    before = {k: v.clone() for k, v in m.state_dict().items() if "running_mean" in k}
    X, Y = make_set(np.random.default_rng(5), 8)
    T.train_arm(m, T.SingleSampler(X, Y, 4, np.random.default_rng(0)), 3, 20, 1e-3, [1, 1, 1], DEV, groups=[(bb, 2e-4), (hd, 1e-3)],
                freeze_bn_steps=20, amp=False)
    after = m.state_dict()
    assert all(torch.equal(before[k], after[k]) for k in before)  # BN statistics frozen
    m2 = mk()
    T.train_arm(m2, T.SingleSampler(X, Y, 4, np.random.default_rng(0)), 3, 20, 1e-3, [1, 1, 1], DEV, amp=False)
    assert not all(torch.equal(before[k], m2.state_dict()[k]) for k in before)


def test_peak_lr_follows_groups():
    m = mk()
    bb, hd = T.backbone_head_params(m)
    opt = torch.optim.AdamW([{"params": bb, "lr": 2e-4}, {"params": hd, "lr": 1e-3}])
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=[2e-4, 1e-3], total_steps=100, pct_start=0.1)
    lrs = []
    for _ in range(11):
        lrs.append([g["lr"] for g in opt.param_groups])
        opt.step()
        sch.step()
    assert lrs[-1][0] == pytest.approx(2e-4, rel=0.05) and lrs[-1][1] == pytest.approx(1e-3, rel=0.05)


def test_stall_watchdog_fires(tmp_path):
    log = T.RunLog(tmp_path / "w", stall_s=0.6, heartbeat_s=0.3, quiet=True)
    fired = []
    log.on_stall = lambda: fired.append(1)
    log.start_watchdog()
    time.sleep(2.0)
    log.stop()
    assert fired
    ev = [json.loads(l) for l in (tmp_path / "w.jsonl").read_text().splitlines()]
    assert any(e["phase"] == "heartbeat" for e in ev) and any(e["phase"] == "stall" for e in ev)
    assert json.loads((tmp_path / "w.status.json").read_text())["exit_code"] == 21


def test_status_is_atomic_json_with_required_keys(tmp_path):
    log = T.RunLog(tmp_path / "s", quiet=True)
    log.status(state="running", phase="train", arm="R_p1", step=10, steps=100, eta_s=5.0)
    st = json.loads((tmp_path / "s.status.json").read_text())
    assert {"state", "phase", "arm", "step", "steps", "pct", "eta_s", "last_metric", "exit_code"} <= set(st)
    assert not list(tmp_path.glob("*.tmp*"))


def test_gpu_gate_decisions():
    apps = "1234, C:\\Windows\\explorer.exe\n2222, E:\\x\\python.exe\n3333, C:\\Program Files\\Unity\\Unity Hub.exe\n"
    r = T.gpu_busy_from(apps, [0, 0], own_pid=999)
    assert len(r) == 1 and "2222" in r[0]
    assert T.gpu_busy_from(apps, [0, 0], own_pid={2222}) == []
    assert T.gpu_busy_from("", [80, 90])  # sustained utilisation alone counts as busy
    assert T.gpu_busy_from("", [3, 5]) == []


def test_paired_bootstrap_detects_difference():
    rng = np.random.default_rng(0)
    a = rng.integers(50, 100, (30, 3, 3))
    a[:, 1, 1] += 100
    a[:, 2, 2] += 100
    b = a.copy()
    b[:, 1, 1] = b[:, 1, 2] = 60
    r = T.paired_bootstrap(a, b, n_boot=200)
    assert r["lo"] <= r["diff"] <= r["hi"] and r["lo"] > 0
    assert T.paired_bootstrap(a, a, n_boot=50)["diff"] == 0


def test_progress_eta():
    p = T.Progress(100, s_per_step=0.5, eval_s=2.0, n_evals=3)
    p.done = 40
    assert p.eta() == pytest.approx(30 + 6)


def test_hashes_and_code_id(tmp_path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    c = tmp_path / "c.json"
    h = T.cached_file_hash(f, c)
    assert h == T.sha256_file(f) and T.cached_file_hash(f, c) == h
    f.write_bytes(b"abcd")
    assert T.cached_file_hash(f, c) != h
    assert T.short_hash({"a": 1, "b": 2}) == T.short_hash({"b": 2, "a": 1})
    assert "+" in T.code_id()
