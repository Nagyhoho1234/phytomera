#!/usr/bin/env python3
"""Supervise disjoint controlled case roots using the unchanged runner."""

import argparse
import ctypes
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controlled_runner import _exclusive, safe_path  # noqa: E402

GIB = 1024 ** 3
HEADROOM = 512 * 1024 ** 2
POLL_SECONDS = 0.1
PILOT = "CTRLPLANT-REF-D1S1"
CASES = tuple(
    f"CTRLPLANT-{treatment}-D{demand}S{source}"
    for treatment in ("REF", "SHA", "LOD") for demand in range(2) for source in range(2)
    if f"CTRLPLANT-{treatment}-D{demand}S{source}" != PILOT
)

# Do not let a runner create any children before joining its killable group.
BOOTSTRAP = """
import os, runpy, sys, time
gate, runner, *args = sys.argv[1:]
while not os.path.exists(gate):
    time.sleep(.025)
sys.argv = [runner, *args]
runpy.run_path(runner, run_name="__main__")
"""


class WindowsJob:
    def __init__(self):
        from ctypes import wintypes

        class BasicLimits(ctypes.Structure):
            _fields_ = [
                ("ProcessTime", ctypes.c_longlong), ("JobTime", ctypes.c_longlong),
                ("Flags", wintypes.DWORD), ("MinimumWorkingSet", ctypes.c_size_t),
                ("MaximumWorkingSet", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("Priority", wintypes.DWORD), ("Scheduling", wintypes.DWORD),
            ]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [
                ("Basic", BasicLimits), ("IoCounters", ctypes.c_ulonglong * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = wintypes.HANDLE
        self.api.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.api.CreateJobObjectW.restype = handle
        self.api.SetInformationJobObject.argtypes = [handle, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.api.AssignProcessToJobObject.argtypes = [handle, handle]
        self.api.TerminateJobObject.argtypes = [handle, wintypes.UINT]
        self.api.CloseHandle.argtypes = [handle]
        self.handle = self.api.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = ExtendedLimits()
        limits.Basic.Flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.api.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def add(self, process):
        if not self.api.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())

    def terminate(self):
        if not self.api.TerminateJobObject(self.handle, 1):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        self.api.CloseHandle(self.handle)


def directory_bytes(root):
    """Measure live file lengths, including native temporary files."""
    total = 0
    with os.scandir(root) as entries:
        for entry in entries:
            try:
                # Windows DirEntry.stat can be stale during writes.
                info = os.stat(entry.path, follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or (
                    getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    raise ValueError(f"storage alias in artifact root: {entry.path}")
                total += directory_bytes(entry.path) if stat.S_ISDIR(info.st_mode) else info.st_size
            except FileNotFoundError:
                # The native writer can rename a file between enumeration and stat.
                continue
    return total


def write_status(path, data):
    temporary = path.with_suffix(".pending")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    deadline = time.monotonic() + 5
    while True:
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(.025)


def get_cpu_sampler():
    try:
        import psutil
    except ImportError:
        return None
    psutil.cpu_percent()
    return psutil.cpu_percent


def spawn_case(args, job, case_id, root, logs):
    gate = logs / f"{case_id}.ready"
    output = root / case_id
    command = [
        sys.executable, "-u", "-c", BOOTSTRAP, str(gate), str(args.runner),
        "--input-root", str(args.input_root), "--out", str(output),
        "--cases", case_id, "--depths", str(args.depth), "--max-disk-gb", str(args.per_case_gib),
        "--exe", str(args.exe), "--exe-sha256", args.exe_sha256,
        "--source-revision", args.source_revision, "--compiler", args.compiler,
        "--cross-exe", str(args.cross_exe), "--cross-exe-sha256", args.cross_exe_sha256,
        "--cross-source-revision", args.cross_source_revision, "--cross-compiler", args.cross_compiler,
    ]
    if args.resume and output.exists():
        command.append("--resume")
    with (logs / f"{case_id}.stdout.txt").open("xb") as stdout, (logs / f"{case_id}.stderr.txt").open("xb") as stderr:
        child = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
            cwd=args.runner.parent, start_new_session=job is None,
            creationflags=subprocess.CREATE_NO_WINDOW if job else 0,
        )
    try:
        if job:
            job.add(child)
        gate.touch(exist_ok=False)
    except BaseException:
        child.kill()
        child.wait()
        raise
    return child


def stop_workers(active, job):
    if job is not None:
        job.terminate()
    else:
        for process, _started in active.values():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    for process, _started in active.values():
        process.wait()


def run(args):
    artifact_root = args.artifact_root.resolve(strict=True)
    if not artifact_root.is_dir():
        raise ValueError("artifact root must be a directory")
    args.input_root = args.input_root.resolve(strict=True)
    args.runner = args.runner.resolve(strict=True)
    args.exe = args.exe.resolve(strict=True)
    args.cross_exe = args.cross_exe.resolve(strict=True)
    if args.input_root == artifact_root or artifact_root.is_relative_to(args.input_root):
        raise ValueError("artifact root must be outside the canonical input root")
    out = safe_path(artifact_root, "parallel-cases")
    out.mkdir(exist_ok=args.resume)
    # Resume reuses the same status and case roots. Hold this lock until the
    # workers have stopped and the final status has been published.
    with _exclusive(out):
        return _supervise(args, artifact_root, out)


def _supervise(args, artifact_root, out):
    logs = out / (f"supervisor-logs-resume-{uuid.uuid4().hex}" if args.resume else "supervisor-logs")
    logs.mkdir()
    manifest_path = out / "supervisor.json"
    if args.resume and manifest_path.exists():
        (logs / "previous-supervisor.json").write_bytes(manifest_path.read_bytes())
    begun = time.monotonic()
    cpu = get_cpu_sampler()
    cpu_sum = 0.0
    status = {
        "schema_version": "controlled-parallel-cases-1", "status": "running", "depth": args.depth,
        "pilot_excluded": PILOT, "max_parallel": args.max_parallel,
        "per_case_budget_bytes": int(args.per_case_gib * GIB), "global_budget_bytes": int(args.global_gib * GIB),
        "minimum_free_memory_bytes": int(args.minimum_free_memory_gib * GIB),
        "global_headroom_bytes": HEADROOM, "poll_seconds": POLL_SECONDS,
        "peak_sampled_global_bytes": 0, "storage_samples": 0, "peak_active_workers": 0,
        "elapsed_seconds": 0.0, "host_cpu_samples": 0, "mean_host_cpu_percent": None,
        "peak_host_cpu_percent": None, "stop_reason": None,
        "cases": {case: {"status": "pending", "manifest": f"{case}/manifest.json"} for case in CASES},
    }
    active = {}
    pending = list(CASES)
    job = WindowsJob() if os.name == "nt" else None
    last_write = 0.0
    try:
        while pending or active:
            now = time.monotonic()
            used = directory_bytes(artifact_root)
            free = shutil.disk_usage(artifact_root).free
            status["storage_samples"] += 1
            status["peak_sampled_global_bytes"] = max(status["peak_sampled_global_bytes"], used)
            if used >= args.global_gib * GIB - HEADROOM or free < HEADROOM:
                status["stop_reason"] = f"global disk watchdog stopped at {used} bytes used and {free} bytes free"
                break
            if cpu:
                load = cpu()
                cpu_sum += load
                status["host_cpu_samples"] += 1
                status["peak_host_cpu_percent"] = max(status["peak_host_cpu_percent"] or 0, load)
                status["mean_host_cpu_percent"] = cpu_sum / status["host_cpu_samples"]
            for case, (process, started) in list(active.items()):
                code = process.poll()
                if code is not None:
                    case_status = status["cases"][case]
                    case_status.update(status="completed" if code == 0 else "failed",
                                       exit_code=code, elapsed_seconds=now - started)
                    del active[case]
            while pending and len(active) < args.max_parallel:
                if args.minimum_free_memory_gib:
                    import psutil

                    if psutil.virtual_memory().available < args.minimum_free_memory_gib * GIB:
                        if not active:
                            raise ValueError("insufficient free memory to launch a case")
                        break
                case = pending.pop(0)
                process = spawn_case(args, job, case, out, logs)
                active[case] = process, time.monotonic()
                status["cases"][case].update(status="running", pid=process.pid)
            status["peak_active_workers"] = max(status["peak_active_workers"], len(active))
            status["elapsed_seconds"] = now - begun
            if now - last_write >= 1:
                write_status(manifest_path, status)
                last_write = now
            if active:
                time.sleep(POLL_SECONDS)
    except (OSError, ValueError, KeyboardInterrupt) as exc:
        status["stop_reason"] = f"{type(exc).__name__}: {exc}"
    finally:
        if active:
            try:
                stop_workers(active, job)
            finally:
                if job:
                    job.close()
                    job = None
                for case, (process, started) in active.items():
                    status["cases"][case].update(
                        status="interrupted", exit_code=process.wait(), elapsed_seconds=time.monotonic() - started)
        if job:
            job.close()
        status["elapsed_seconds"] = time.monotonic() - begun
        status["status"] = "completed" if all(case["status"] == "completed" for case in status["cases"].values()) else (
            "interrupted" if status["stop_reason"] else "failed")
        try:
            final_bytes = directory_bytes(artifact_root)
            status["retained_global_bytes_before_supervisor_publish"] = final_bytes
            status["peak_sampled_global_bytes"] = max(status["peak_sampled_global_bytes"], final_bytes)
            status["storage_samples"] += 1
        finally:
            write_status(manifest_path, status)
    print(manifest_path)
    return 0 if status["status"] == "completed" else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", required=True, type=Path)
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--runner", required=True, type=Path)
    parser.add_argument("--max-parallel", type=int, default=10, choices=range(1, 11))
    parser.add_argument("--depth", type=int, default=4, choices=(1, 4, 5))
    parser.add_argument("--per-case-gib", type=float, default=1.5)
    parser.add_argument("--global-gib", type=float, default=10)
    parser.add_argument("--minimum-free-memory-gib", type=float, default=0)
    parser.add_argument("--resume", action="store_true", help="reuse completed receipts in existing case roots")
    for prefix in ("", "cross-"):
        parser.add_argument(f"--{prefix}exe", type=Path, required=True)
        for field in ("exe-sha256", "source-revision", "compiler"):
            parser.add_argument(f"--{prefix}{field}", required=True)
    try:
        return run(parser.parse_args(argv))
    except (OSError, ValueError) as exc:
        print(f"parallel controlled cases: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
