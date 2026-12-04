"""Training library for the Track A sim-to-real harness (A5.0): model, samplers, guarded/resumable training loop,
evaluation, logging/status, GPU gate and small statistics helpers. No experiment logic lives here (see sim2real.py).

Exit codes (docs/TRACK_A_IMPROVEMENT_PLAN.md 3.8): 0 ok; 10 data sanity; 11 overfit; 12 smoke; 13 over budget / GPU busy;
14 hold-out violation; 20 divergence; 21 stall; 30 unexpected exception.
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import IGNORE  # noqa: E402

TRAIN_VERSION = "a5.0"
EXIT_OK, EXIT_DATA, EXIT_OVERFIT, EXIT_SMOKE, EXIT_BUDGET, EXIT_HOLDOUT = 0, 10, 11, 12, 13, 14
EXIT_DIVERGE, EXIT_STALL, EXIT_EXC = 20, 21, 30


class HarnessError(Exception):
    code = EXIT_EXC

    def __init__(self, msg, code=None):
        super().__init__(msg)
        if code is not None:
            self.code = code


class Divergence(HarnessError):
    code = EXIT_DIVERGE


def suppress_error_dialogs():
    """Process-scoped Windows error-dialog suppression (SEM_FAILCRITICALERRORS | NOGPFAULTERRORBOX | NOOPENFILEERRORBOX)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)


def set_determinism(on=True):
    """Bitwise-reproducible GPU runs (slower): deterministic kernels, no cuDNN autotune. Must run before the first CUDA call.
    Measured in the A5 shakedown: without it two identical seeded runs diverge from about step 50 (atomic adds in the
    gather backward), final plant-mIoU differs by about 1e-3."""
    if not on:
        return
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    torch.use_deterministic_algorithms(True, warn_only=True)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def get_device(name=None):
    name = name or os.environ.get("CROPSIM_DEVICE")
    return torch.device(name or ("cuda" if torch.cuda.is_available() else "cpu"))


# ---------------------------------------------------------------- hashing / provenance
def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def cached_file_hash(path, cache_file):
    """sha256 of a file, memoised in a sidecar JSON keyed by (size, mtime_ns) so reruns are instant."""
    path = Path(path)
    st = path.stat()
    key = f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}"
    cache = {}
    cache_file = Path(cache_file)
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    if key not in cache:
        cache[key] = sha256_file(path)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(cache_file, cache)
    return cache[key]


def short_hash(obj, n=12):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:n]


def code_id(here=None):
    """git HEAD plus a digest of the harness sources, so uncommitted edits also change the id."""
    here = Path(here or Path(__file__).resolve().parent)
    h = hashlib.sha256()
    for n in ("trainer.py", "sim2real.py", "preflight.py", "common.py", "labels.py"):
        p = here / n
        if p.exists():
            h.update(p.read_bytes())
    try:
        head = subprocess.run(["git", "-c", "safe.directory=*", "rev-parse", "--short", "HEAD"], cwd=here, capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except Exception:
        head = ""
    return f"{head or 'nogit'}+{h.hexdigest()[:8]}"


def atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def atomic_torch_save(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    torch.save(obj, tmp)
    os.replace(tmp, path)


# ---------------------------------------------------------------- logging, status, watchdog
class RunLog:
    """Human log (<base>.log), JSONL events (<base>.jsonl), atomic status (<base>.status.json) and a stall watchdog.

    Event keys: ts, phase, arm, seed, step, steps, loss, lr, grad_norm, s_per_step, eta_s, gpu_mem_gib (+ extras)."""

    def __init__(self, base, stall_s=120.0, heartbeat_s=30.0, quiet=False):
        base = Path(base)
        base.parent.mkdir(parents=True, exist_ok=True)
        self.log_path = base.with_suffix(".log")
        self.jsonl_path = base.with_suffix(".jsonl")
        self.status_path = base.with_suffix(".status.json")
        self.stall_s, self.heartbeat_s, self.quiet = stall_s, heartbeat_s, quiet
        self.lock = threading.Lock()
        self.state = {"state": "starting", "phase": "init", "arm": None, "seed": None, "step": 0, "steps": 0, "pct": 0.0,
                      "eta_s": None, "last_metric": None, "exit_code": None, "pid": os.getpid()}
        self.last_beat = time.time()
        self._stop = threading.Event()
        self._thread = None
        self.on_stall = lambda: os._exit(EXIT_STALL)

    def text(self, msg):
        if not self.quiet:
            print(msg, flush=True)
        with self.lock, open(self.log_path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def event(self, **kw):
        kw = {"ts": round(time.time(), 3), **kw}
        with self.lock, open(self.jsonl_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(kw, default=float) + "\n")

    def status(self, **kw):
        with self.lock:
            self.state.update(kw)
            self.state["updated"] = round(time.time(), 3)
            atomic_write_json(self.status_path, self.state)

    def beat(self):
        self.last_beat = time.time()

    def header(self, **info):
        info = {"torch": torch.__version__, "cuda": torch.version.cuda,
                "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu", **info}
        self.text("HEADER " + json.dumps(info, default=str))
        self.event(phase="header", **info)

    def start_watchdog(self):
        if self._thread is not None:
            return

        def loop():
            last_hb = 0.0
            while not self._stop.wait(min(1.0, self.stall_s / 4, self.heartbeat_s / 2)):
                now = time.time()
                if now - self.last_beat > self.stall_s:
                    self.text(f"STALL: no step completed for {now - self.last_beat:.0f}s, exit {EXIT_STALL}")
                    self.event(phase="stall", seconds=now - self.last_beat)
                    self.status(state="failed", exit_code=EXIT_STALL)
                    self.on_stall()
                    return
                if now - last_hb >= self.heartbeat_s:
                    last_hb = now
                    self.event(phase="heartbeat", **{k: self.state[k] for k in ("arm", "seed", "step", "steps", "eta_s")})
                    self.status()
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()


def gpu_mem_gib():
    return round(torch.cuda.max_memory_allocated() / 2 ** 30, 3) if torch.cuda.is_available() else 0.0


# ---------------------------------------------------------------- GPU gate (one GPU job at a time)
_COMPUTE_HINT = ("python", "ffmpeg", "cropsim", "blender", "torch", "unity.exe")  # basename prefixes; Unity Hub etc. are desktop apps


def _pidset(own_pid):
    return set() if own_pid is None else ({own_pid} if isinstance(own_pid, int) else set(own_pid))


def gpu_busy_from(apps_csv, util_samples, util_thr=25.0, own_pid=None):
    """Pure decision helper. apps_csv: output of `nvidia-smi --query-compute-apps=pid,process_name --format=csv,noheader`.
    On Windows (WDDM) that list also names desktop apps, so only compute-looking names count, plus sustained utilisation."""
    reasons = []
    for line in apps_csv.splitlines():
        parts = [p.strip() for p in line.split(",", 1)]
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        pid, name = int(parts[0]), parts[1].lower()
        if pid in _pidset(own_pid):
            continue
        if any(Path(name.replace("\\", "/")).name.startswith(h) for h in _COMPUTE_HINT):
            reasons.append(f"compute process {pid} {name}")
    if util_samples and float(np.mean(util_samples)) > util_thr:
        reasons.append(f"GPU utilisation {np.mean(util_samples):.0f}% > {util_thr:.0f}%")
    return reasons


def _smi(args):
    return subprocess.run(["nvidia-smi", *args], capture_output=True, text=True, timeout=20).stdout


def gpu_busy(samples=4, own_pid=None):
    """List of reasons the GPU is busy (empty = idle). Queries nvidia-smi."""
    try:
        apps = _smi(["--query-compute-apps=pid,process_name", "--format=csv,noheader"])
        utils = []
        for _ in range(samples):
            out = _smi(["--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"]).strip().splitlines()
            utils.append(float(out[0]))
            time.sleep(0.5)
    except Exception as e:  # nvidia-smi missing: cannot prove the GPU idle
        return [f"nvidia-smi failed: {e}"]
    return gpu_busy_from(apps, utils, own_pid=own_pid)


# ---------------------------------------------------------------- model
def knn(x, k):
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


def backbone_head_params(model):
    """Layer-wise LR split for DGCNN-like models: edge-conv blocks + aggregation = backbone, `head` = head."""
    head = list(model.head.parameters())
    ids = {id(p) for p in head}
    return [p for p in model.parameters() if id(p) not in ids], head


def set_bn_eval(model):
    for m in model.modules():
        if isinstance(m, (nn.BatchNorm1d, nn.BatchNorm2d)):
            m.eval()


# ---------------------------------------------------------------- data sampling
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


def _draw(X, Y, n, rng):
    idx = rng.integers(0, len(X), n)
    if X.ndim == 4:  # real: M,K,N,3 -> random subset per cloud
        kk = rng.integers(0, X.shape[1], n)
        return X[idx, kk], Y[idx, kk]
    return X[idx], Y[idx]


class Sampler:
    """Base: batch(it) -> (x float32 B,N,3, y int64 B,N, sample_weight float32 B or None). RNG state is checkpointed."""
    augmenting = True

    def get_state(self):
        return [r.bit_generator.state for r in self.rngs]

    def set_state(self, st):
        for r, s in zip(self.rngs, st):
            r.bit_generator.state = s


class SingleSampler(Sampler):
    """Identical draw order and RNG use as the A4 `train()` loop (backward compatible)."""

    def __init__(self, X, Y, bs, rng, augment_on=True):
        self.X, self.Y, self.bs, self.rng, self.augment_on = X, Y, bs, rng, augment_on
        self.rngs = [rng]

    def batch(self, it):
        xb, yb = _draw(self.X, self.Y, self.bs, self.rng)
        xb = augment(xb.copy(), self.rng) if self.augment_on else np.asarray(xb, np.float32)
        return xb, yb.astype(np.int64), None


class MixedSampler(Sampler):
    """Each batch: bs//2 real (oversampled) + the rest synthetic; sample weights real 1.0, synthetic `syn_w`."""

    def __init__(self, Xr, Yr, Xs, Ys, bs, rng_real, rng_syn, syn_w=0.5, real_frac=0.5):
        self.Xr, self.Yr, self.Xs, self.Ys = Xr, Yr, Xs, Ys
        self.nr = max(1, int(round(bs * real_frac)))
        self.ns = bs - self.nr
        self.rng_real, self.rng_syn, self.syn_w = rng_real, rng_syn, syn_w
        self.rngs = [rng_real, rng_syn]

    def batch(self, it):
        xr, yr = _draw(self.Xr, self.Yr, self.nr, self.rng_real)
        xr = augment(xr.copy(), self.rng_real)
        xs, ys = _draw(self.Xs, self.Ys, self.ns, self.rng_syn)
        xs = augment(xs.copy(), self.rng_syn)
        sw = np.concatenate([np.ones(self.nr), np.full(self.ns, self.syn_w)]).astype(np.float32)
        return np.concatenate([xr, xs]), np.concatenate([yr, ys]).astype(np.int64), sw


def class_weights(Y, n_cls):
    cnt = np.bincount(Y[Y != IGNORE].astype(np.int64).ravel(), minlength=n_cls).astype(float) + 1
    w = (cnt.sum() / cnt) ** 0.5
    return (w / w.mean()).tolist()


def weighted_loss(out, y, w, sample_w=None):
    """Class-weighted CE (fp32). With sample_w=None equals F.cross_entropy(weight=w, ignore_index=IGNORE) on B,C,N logits.
    Computed on flattened (B*N, C) logits: the 3-D form dispatches to nll_loss2d, which has no deterministic CUDA kernel."""
    B, C, N = out.shape
    flat = out.float().permute(0, 2, 1).reshape(-1, C)
    yf = y.reshape(-1)
    if sample_w is None:
        return F.cross_entropy(flat, yf, weight=w, ignore_index=IGNORE)
    l = F.cross_entropy(flat, yf, weight=w, ignore_index=IGNORE, reduction="none").view(B, N)
    valid = (y != IGNORE)
    den = (w[y.clamp(max=len(w) - 1)] * valid * sample_w[:, None]).sum().clamp(min=1e-12)
    return (l * sample_w[:, None]).sum() / den


# ---------------------------------------------------------------- evaluation and metrics
def evaluate(model, X, Y, n_cls, dev, bs=16, per_cloud=False, amp=True):
    """Pooled confusion matrix (and optionally per-cloud confusion matrices) over X: M,N,3 / Y: M,N."""
    model.eval()
    cm = np.zeros((n_cls, n_cls), np.int64)
    pcs = []
    use_amp = amp and dev.type == "cuda"
    with torch.no_grad(), torch.autocast(dev.type, dtype=torch.bfloat16, enabled=use_amp):
        for i in range(0, len(X), bs):
            xb = torch.from_numpy(np.ascontiguousarray(X[i:i + bs])).to(dev)
            pr = model(xb).argmax(1).cpu().numpy()
            yb = Y[i:i + bs]
            for j in range(len(yb)):
                m = yb[j] != IGNORE
                c = np.bincount(yb[j][m].astype(np.int64) * n_cls + pr[j][m], minlength=n_cls * n_cls).reshape(n_cls, n_cls)
                cm += c
                if per_cloud:
                    pcs.append(c)
    return (cm, np.stack(pcs)) if per_cloud else cm


def metrics(cm):
    tp = np.diag(cm).astype(float)
    iou = tp / np.maximum(cm.sum(0) + cm.sum(1) - tp, 1)
    present = cm.sum(1) > 0
    return {"iou": [float(v) for v in iou], "miou": float(iou[present].mean()), "oa": float(tp.sum() / max(cm.sum(), 1)),
            "plant_miou": float(iou[1:][present[1:]].mean()) if present[1:].any() else float("nan"),
            "support": [int(v) for v in cm.sum(1)]}


def plant_miou_from_cm(cm):
    return metrics(cm)["plant_miou"]


def paired_bootstrap(pcm_a, pcm_b, n_boot=2000, seed=0, stat=plant_miou_from_cm):
    """Cluster bootstrap over test clouds of stat(A) - stat(B). pcm_*: (clouds, C, C) per-cloud confusion matrices
    from the same clouds. Pooled confusion is recomputed per resample. Returns dict(diff, lo, hi, n_boot)."""
    pcm_a, pcm_b = np.asarray(pcm_a), np.asarray(pcm_b)
    assert pcm_a.shape == pcm_b.shape and pcm_a.ndim == 3
    n = len(pcm_a)
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot)
    for b in range(n_boot):
        idx = rng.integers(0, n, n)
        diffs[b] = stat(pcm_a[idx].sum(0)) - stat(pcm_b[idx].sum(0))
    return {"diff": float(stat(pcm_a.sum(0)) - stat(pcm_b.sum(0))), "lo": float(np.nanpercentile(diffs, 2.5)),
            "hi": float(np.nanpercentile(diffs, 97.5)), "n_boot": n_boot}


# ---------------------------------------------------------------- guarded, resumable training loop
class Progress:
    """Tracks planned/finished steps over the whole job for the ETA in status.json."""

    def __init__(self, total_steps, s_per_step=0.0, eval_s=0.0, n_evals=0):
        self.total, self.done, self.sps, self.eval_s, self.n_evals_left = total_steps, 0, s_per_step, eval_s, n_evals

    def eta(self):
        return max(0.0, (self.total - self.done) * self.sps + self.n_evals_left * self.eval_s)


def train_arm(model, sampler, n_cls, steps, lr, class_w, dev, *, log=None, arm="", seed=0, phase="train", ckpt_path=None,
              ckpt_every=200, amp=True, groups=None, pct_start=0.1, freeze_bn_steps=0, guard=True, progress=None,
              grad_clip=5.0, hook=None, wd=1e-4, plateau=None):
    """AdamW + OneCycle. `groups`: list of (params, max_lr) for layer-wise LR (default: all params at `lr`).
    Checkpoints (model, optimiser, scheduler, sampler RNG, torch RNGs, step) every `ckpt_every` steps and at arm end;
    resumes from `ckpt_path` when present. Guards: NaN/Inf loss or grad -> Divergence(20) after saving; EMA loss above 2x its
    post-warm-up minimum for 50 consecutive steps -> Divergence(20). `plateau(step) -> bool` may stop synthetic pretraining early."""
    if groups is None:
        opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
        max_lr = lr
    else:
        opt = torch.optim.AdamW([{"params": p, "lr": l} for p, l in groups], weight_decay=wd)
        max_lr = [l for _, l in groups]
    pct_start = max(pct_start, 2.0 / steps) if int(steps * pct_start) < 2 else pct_start  # OneCycle needs >= 2 warm-up steps
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=max_lr, total_steps=steps, pct_start=pct_start)
    w = torch.tensor(class_w, dtype=torch.float32, device=dev)
    start = 0
    ema, ema_min, bad = None, float("inf"), 0
    if ckpt_path and Path(ckpt_path).exists():
        ck = torch.load(ckpt_path, map_location=dev, weights_only=False)
        model.load_state_dict(ck["model"])
        opt.load_state_dict(ck["opt"])
        sched.load_state_dict(ck["sched"])
        sampler.set_state(ck["sampler"])
        torch.set_rng_state(ck["torch_rng"].cpu())
        if dev.type == "cuda" and ck.get("cuda_rng") is not None:
            torch.cuda.set_rng_state(ck["cuda_rng"].cpu())
        start, ema, ema_min, bad = ck["step"], ck.get("ema"), ck.get("ema_min", float("inf")), ck.get("bad", 0)
        if log:
            log.text(f"  resumed {arm} s{seed} from step {start}/{steps}")
            log.event(phase="resume", arm=arm, seed=seed, step=start, steps=steps)
        if progress:
            progress.done += start
    warm = int(steps * pct_start)

    def save(step, tag=""):
        if not ckpt_path:
            return
        atomic_torch_save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                           "sampler": sampler.get_state(), "torch_rng": torch.get_rng_state(),
                           "cuda_rng": torch.cuda.get_rng_state() if dev.type == "cuda" else None, "step": step, "steps": steps,
                           "ema": ema, "ema_min": ema_min, "bad": bad, "version": TRAIN_VERSION}, ckpt_path)

    use_amp = amp and dev.type == "cuda"
    t0, t_last, n_timed = time.time(), time.time(), 0
    for it in range(start, steps):
        model.train()
        if it < freeze_bn_steps:
            set_bn_eval(model)
        xb, yb, sw = sampler.batch(it)
        xb = torch.from_numpy(xb).to(dev)
        yb = torch.from_numpy(yb).to(dev)
        swt = torch.from_numpy(sw).to(dev) if sw is not None else None
        with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=use_amp):
            out = model(xb)
        loss = weighted_loss(out, yb, w, swt)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        gn = torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        lv, gv = float(loss.detach()), float(gn)
        if guard and not (np.isfinite(lv) and np.isfinite(gv)):
            save_last_good(model, ckpt_path)
            if log:
                log.event(phase=phase, arm=arm, seed=seed, step=it, steps=steps, loss=lv, grad_norm=gv, event="nan")
            raise Divergence(f"non-finite loss/grad at step {it} (loss {lv}, grad {gv}) in {arm} s{seed}")
        if guard:
            ema = lv if ema is None else 0.9 * ema + 0.1 * lv
            if it >= warm:
                ema_min = min(ema_min, ema)
                bad = bad + 1 if ema > 2 * ema_min else 0
                if bad >= 50:
                    save_last_good(model, ckpt_path)
                    raise Divergence(f"loss {ema:.4f} > 2x post-warm-up min {ema_min:.4f} for 50 steps in {arm} s{seed}")
        opt.step()
        sched.step()
        now = time.time()
        sps = now - t_last
        t_last = now
        n_timed += 1
        if progress:
            progress.done += 1
            progress.sps = 0.9 * progress.sps + 0.1 * sps if progress.sps else sps
        if log:
            log.beat()
            if it % 50 == 0 or it == steps - 1:
                eta = progress.eta() if progress else (steps - it - 1) * sps
                log.event(phase=phase, arm=arm, seed=seed, step=it, steps=steps, loss=lv, lr=opt.param_groups[0]["lr"],
                          grad_norm=gv, s_per_step=round(sps, 4), eta_s=round(eta, 1), gpu_mem_gib=gpu_mem_gib())
                log.status(state="running", phase=phase, arm=arm, seed=seed, step=it + 1, steps=steps,
                           pct=round(100 * (progress.done / progress.total if progress and progress.total else (it + 1) / steps), 1),
                           eta_s=round(eta, 1))
            if it % 200 == 0 or it == steps - 1:
                log.text(f"  step {it}/{steps} loss {lv:.4f} ({now - t0:.0f}s)")
        if ckpt_path and ckpt_every and (it + 1) % ckpt_every == 0 and it + 1 < steps:
            save(it + 1)
        if hook:
            hook(it)
        if plateau and plateau(it + 1):
            if log:
                log.text(f"  plateau stop at step {it + 1}")
            break
    save(steps)
    return model


def save_last_good(model, ckpt_path):
    if ckpt_path:
        p = Path(ckpt_path)
        atomic_torch_save({"model": model.state_dict(), "note": "last good weights before divergence abort"},
                          p.with_name(p.stem + ".lastgood.pt"))


def train(model, X, Y, n_cls, steps, bs, lr, rng, seed, weights, log=None, dev=None):
    """A4-compatible entry point (same RNG consumption, optimiser and schedule as the original loop)."""
    dev = dev or get_device()

    class _L:
        def text(self, m):
            log(m)

        def event(self, **k):
            pass

        def status(self, **k):
            pass

        def beat(self):
            pass
    return train_arm(model, SingleSampler(X, Y, bs, rng), n_cls, steps, lr, weights, dev, log=_L() if log else None, seed=seed)


# ---------------------------------------------------------------- overfit test and throughput
def overfit_one_batch(make_model, X, Y, n_cls, dev, *, steps=150, lr=2e-3, bs=4, miou_min=0.95, loss_frac=0.10, amp=True, seed=0):
    """No augmentation, one fixed batch. Passes if train-batch mIoU >= miou_min and final loss < loss_frac * initial loss."""
    torch.manual_seed(seed)
    model = make_model().to(dev)
    xb, yb = np.ascontiguousarray(X[:bs]), Y[:bs].astype(np.int64)
    w = torch.tensor(class_weights(Y[:bs], n_cls), dtype=torch.float32, device=dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    xt, yt = torch.from_numpy(xb).to(dev), torch.from_numpy(yb).to(dev)
    l0 = lf = None
    use_amp = amp and dev.type == "cuda"
    for it in range(steps):
        model.train()
        with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=use_amp):
            out = model(xt)
        loss = weighted_loss(out, yt, w)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()
        if it == 0:
            l0 = float(loss.detach())
        lf = float(loss.detach())
        if not np.isfinite(lf):
            return {"ok": False, "reason": "non-finite loss", "loss0": l0, "loss": lf, "miou": None}
    m = metrics(evaluate(model, xb, np.where(yb == IGNORE, IGNORE, yb).astype(np.uint8), n_cls, dev, bs=bs, amp=amp))
    ok = m["miou"] >= miou_min and lf < loss_frac * l0
    return {"ok": bool(ok), "miou": m["miou"], "loss0": l0, "loss": lf, "steps": steps}


def bench_steps(make_model, X, Y, n_cls, dev, bs, *, warm=3, timed=20, amp=True):
    """Seconds per training step for the configured (model, N, batch), after warm-up steps."""
    model = make_model().to(dev)
    rng = np.random.default_rng(0)
    samp = SingleSampler(X, Y, bs, rng)
    w = torch.tensor(class_weights(Y, n_cls), dtype=torch.float32, device=dev)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    use_amp = amp and dev.type == "cuda"
    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    t = None
    for i in range(warm + timed):
        if i == warm:
            if dev.type == "cuda":
                torch.cuda.synchronize()
            t = time.time()
        xb, yb, _ = samp.batch(i)
        model.train()
        with torch.autocast(dev.type, dtype=torch.bfloat16, enabled=use_amp):
            out = model(torch.from_numpy(xb).to(dev))
        loss = weighted_loss(out, torch.from_numpy(yb).to(dev), w)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    if dev.type == "cuda":
        torch.cuda.synchronize()
    return (time.time() - t) / timed


def format_exc():
    return traceback.format_exc()
