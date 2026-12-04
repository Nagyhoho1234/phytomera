"""Single queued runner for GPU jobs of Track A (one GPU job at a time across tracks).

usage: python -I -X utf8 tools/ml/run_a5_queue.py --config tools/ml/config_a5.json --crops tomato,maize [--smoke]
         [--out-dir out/a50] [--log-dir out/logs] [--wait-min 120] [--allow-over-budget]

Order: [smoke] -> for each crop: preflight -> run. Stops at the first non-zero exit and returns that code
(10 data, 11 overfit, 12 smoke, 13 over budget / GPU busy, 14 hold-out, 20 divergence, 21 stall, 30 exception).
Waits (polling nvidia-smi every 30 s, up to --wait-min) until no other GPU compute job is running and the queue lock is free;
a coordinator can watch <log-dir>/a50_queue.status.json and each phase's a50_<crop>_<phase>.status.json.
Finished arms are skipped on rerun, so re-queueing after a failure resumes (step-level via checkpoints).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trainer as T  # noqa: E402


def pid_alive(pid):
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, timeout=20).stdout
        return str(pid) in out
    except Exception:
        return True


def acquire_lock(path, deadline, say):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, json.dumps({"pid": os.getpid(), "ts": time.time()}).encode())
            os.close(fd)
            return
        except FileExistsError:
            try:
                holder = json.loads(path.read_text())["pid"]
            except Exception:
                holder = None
            if holder is not None and not pid_alive(holder):
                say(f"removing stale queue lock of dead pid {holder}")
                path.unlink(missing_ok=True)
                continue
            if time.time() > deadline:
                raise T.HarnessError(f"queue lock held by pid {holder}", T.EXIT_BUDGET)
            say(f"waiting for queue lock held by pid {holder}")
            time.sleep(30)


def main():
    T.suppress_error_dialogs()
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--crops", default="tomato,maize")
    ap.add_argument("--out-dir", default="out/a50")
    ap.add_argument("--log-dir", default="out/logs")
    ap.add_argument("--wait-min", type=float, default=120)
    ap.add_argument("--smoke", action="store_true", help="run the smoke test for the first crop before the matrix")
    ap.add_argument("--phases", default="preflight,run", help="per-crop phases after the optional smoke")
    ap.add_argument("--allow-over-budget", action="store_true")
    ap.add_argument("--n-points", type=int, default=None)
    a = ap.parse_args()
    out_dir, log_dir = Path(a.out_dir), Path(a.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    import sim2real as S  # noqa: E402
    prefix = S.log_prefix(S.load_config(a.config))
    qlog = T.RunLog(log_dir / f"{prefix}_queue")
    crops = [c for c in a.crops.split(",") if c]
    steps = ([("smoke", crops[0])] if a.smoke else []) + [(p, c) for c in crops for p in a.phases.split(",") if p]
    qlog.status(state="waiting", phase="queue", steps_total=len(steps), steps_done=0)
    deadline = time.time() + a.wait_min * 60
    code, have_lock = 0, False
    try:
        acquire_lock(out_dir / "gpu_queue.lock", deadline, qlog.text)
        have_lock = True
        while True:
            busy = T.gpu_busy(own_pid=os.getpid())
            if not busy:
                break
            qlog.text("GPU busy: " + "; ".join(busy))
            qlog.status(state="waiting", message="; ".join(busy))
            if time.time() > deadline:
                raise T.HarnessError("GPU stayed busy beyond --wait-min", T.EXIT_BUDGET)
            time.sleep(30)
        for i, (phase, crop) in enumerate(steps):
            qlog.status(state="running", phase=phase, arm=crop, steps_done=i)
            cmd = [sys.executable, "-I", "-X", "utf8", str(HERE / "sim2real.py"), "--config", a.config, "--crop", crop,
                   "--out", str(out_dir / f"results_{crop}.json"), "--log-dir", str(log_dir), f"--{phase}"]
            if a.allow_over_budget and phase == "preflight":
                cmd.append("--allow-over-budget")
            if a.n_points:
                cmd += ["--n-points", str(a.n_points)]
            qlog.text("RUN " + " ".join(cmd))
            with open(log_dir / f"{prefix}_queue_{crop}_{phase}.out", "w", encoding="utf-8") as f:
                rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT,
                                    env={**os.environ, "PYTHONIOENCODING": "utf-8", "CROPSIM_GPU_PARENT": str(os.getpid())}).returncode
            qlog.text(f"{phase} {crop} exit {rc}")
            if rc:
                # a killed child reports -1 / 0xFFFFFFFF on Windows: keep the documented exit-code range (1..255)
                code = rc if 0 < rc < 256 else T.EXIT_EXC
                break
        qlog.status(state="done" if code == 0 else "failed", exit_code=code, steps_done=len(steps) if code == 0 else i)
    except T.HarnessError as e:
        code = e.code
        qlog.text(f"ERROR (exit {code}): {e}")
        qlog.status(state="failed", exit_code=code, message=str(e))
    finally:
        if have_lock:
            (out_dir / "gpu_queue.lock").unlink(missing_ok=True)
    qlog.stop()
    sys.exit(code)


if __name__ == "__main__":
    main()
