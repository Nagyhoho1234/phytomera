#!/usr/bin/env python3
"""Time a released process or measure native single-plant operations on Windows."""

import argparse
import ctypes
import ctypes.wintypes as win
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

POLL_SECONDS = 0.01
CAPTURE_MARKERS = {"input_ready": b"[CropSim] crop=", "capture_complete": b"[Capture] result=True"}
CS_E_BUFFER_TOO_SMALL = 12


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("cb", win.DWORD), ("PageFaultCount", win.DWORD),
        *((name, ctypes.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
        )),
    ]


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def measure_process(args):
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("supply the owned executable and its arguments after --")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [win.DWORD, win.BOOL, win.DWORD]
    kernel.OpenProcess.restype = win.HANDLE
    kernel.CloseHandle.argtypes = [win.HANDLE]
    kernel.CloseHandle.restype = win.BOOL
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [win.HANDLE, ctypes.POINTER(ProcessMemory), win.DWORD]
    psapi.GetProcessMemoryInfo.restype = win.BOOL
    startup = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=subprocess.SW_HIDE)
    memory = ProcessMemory(cb=ctypes.sizeof(ProcessMemory))
    peak = samples = log_offset = 0
    capture_times = {}
    capture_content = b""
    stdout_path = args.out.with_suffix(".stdout.log")
    stderr_path = args.out.with_suffix(".stderr.log")
    if args.capture_log is not None and args.capture_log.exists():
        raise ValueError("supply a fresh player capture log path")
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        start = time.perf_counter()
        with subprocess.Popen(command, stdout=stdout, stderr=stderr, startupinfo=startup,
                              creationflags=subprocess.CREATE_NO_WINDOW) as child:
            handle = kernel.OpenProcess(0x0410, False, child.pid)
            try:
                while True:
                    elapsed = time.perf_counter() - start
                    if handle and psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.cb):
                        peak = max(peak, memory.PeakWorkingSetSize)
                        samples += 1
                    if args.capture_log is not None and args.capture_log.is_file() and len(capture_times) < 2:
                        with args.capture_log.open("rb") as log:
                            log.seek(log_offset)
                            capture_content += log.read()
                            log_offset = log.tell()
                        for label, marker in CAPTURE_MARKERS.items():
                            if label not in capture_times and marker in capture_content:
                                capture_times[label] = time.perf_counter() - start
                    if child.poll() is not None:
                        break
                    if elapsed >= args.timeout:
                        raise TimeoutError(f"owned child {child.pid} exceeded {args.timeout} seconds")
                    try:
                        child.wait(timeout=POLL_SECONDS)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                if handle:
                    kernel.CloseHandle(handle)
    result = {
        "command": command, "elapsed_seconds": time.perf_counter() - start,
        "exit_code": child.returncode, "process_peak_working_set_bytes": peak, "memory_samples": samples,
        "stdout": str(stdout_path), "stderr": str(stderr_path),
    }
    if not samples:
        raise RuntimeError(f"could not measure the child process working set: {command[0]}")
    if args.capture_log is not None:
        result["capture_marker_seconds"] = capture_times
        if CAPTURE_MARKERS.keys() <= capture_times.keys():
            result["capture_interval_seconds"] = capture_times["capture_complete"] - capture_times["input_ready"]
        if result.get("capture_interval_seconds", 0) <= 0:
            raise RuntimeError(f"could not time both capture log markers in {args.capture_log}")
    return result


def check_status(library, status, label):
    if status:
        message = ctypes.create_string_buffer(8192)
        needed = ctypes.c_size_t()
        library.cs_last_error_message(message, len(message), ctypes.byref(needed))
        raise RuntimeError(f"{label} exited with {status}: {message.value.decode('utf-8', 'replace')}")


def timed(library, name, *arguments):
    start = time.perf_counter()
    status = getattr(library, name)(*arguments)
    elapsed = time.perf_counter() - start
    check_status(library, status, name)
    return elapsed


def read_native_json(library, name, handle):
    f = getattr(library, name)
    needed = ctypes.c_size_t()
    status = f(handle, None, 0, ctypes.byref(needed))
    if status != CS_E_BUFFER_TOO_SMALL:
        check_status(library, status, name)
    text = ctypes.create_string_buffer(needed.value)
    check_status(library, f(handle, text, len(text), ctypes.byref(needed)), name)
    return json.loads(text.value)


def measure_native(args):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "py"))
    from cropsim_tools import native_abi as abi

    library = abi.bind(ctypes.CDLL(str(args.dll.resolve())))
    config = json.loads(args.spec.read_text(encoding="utf-8"))
    config["template"] = str((args.spec.parent / config["template"]).resolve())
    encoded = json.dumps(config).encode("utf-8")
    scan_spec = args.scanner.read_bytes()
    request = abi.cs_mesh_request(struct_size=ctypes.sizeof(abi.cs_mesh_request), day=args.day, lod=2)
    samples = []
    for iteration in range(1, args.samples + 1):
        context, sim, scanner, job = (ctypes.c_void_p() for _ in range(4))
        sample_dir = args.out.parent / f"native-{iteration}"
        sample_dir.mkdir()
        check_status(library, library.cs_context_create(None, ctypes.byref(context)), "cs_context_create")
        try:
            seconds = {"create_sim": timed(library, "cs_sim_create", context, encoded, ctypes.byref(sim))}
            end = ctypes.c_int32()
            check_status(library, library.cs_sim_last_day(sim, ctypes.byref(end)), "cs_sim_last_day")
            seconds["full_run"] = timed(library, "cs_sim_run_to", sim, end.value)
            check_status(library, library.cs_sim_current_day(sim, ctypes.byref(end)), "cs_sim_current_day")
            digest = (ctypes.c_uint8 * 16)()
            check_status(library, library.cs_sim_state_hash(sim, end.value, digest), "cs_sim_state_hash")
            diagnostics = read_native_json(library, "cs_sim_get_diagnostics", sim)
            mesh = abi.cs_mesh_view(struct_size=ctypes.sizeof(abi.cs_mesh_view))
            seconds["mesh_lod2"] = timed(library, "cs_sim_get_mesh", sim, ctypes.byref(request), ctypes.byref(mesh))
            library.cs_lease_release(context, mesh.lease)
            seconds["mesh_and_gltf_export"] = timed(
                library, "cs_export_mesh", sim, ctypes.byref(request), str(sample_dir / "plant.gltf").encode(), b"gltf",
            )
            check_status(library, library.cs_scan_create(context, scan_spec, ctypes.byref(scanner)), "cs_scan_create")
            start = time.perf_counter()
            check_status(library, library.cs_scan_run(scanner, sim, args.day, 0, ctypes.byref(job)), "cs_scan_run")
            check_status(library, library.cs_job_wait(job, 30000), "cs_job_wait")
            seconds["scan_lod2"] = time.perf_counter() - start
            cloud = abi.cs_buffer_view(struct_size=ctypes.sizeof(abi.cs_buffer_view))
            check_status(library, library.cs_scan_points(scanner, ctypes.byref(cloud)), "cs_scan_points")
            try:
                points = ctypes.cast(cloud.data, ctypes.POINTER(abi.cs_scan_point))
                plant = sum(points[index].organ_id != 0 for index in range(cloud.element_count))
            finally:
                library.cs_lease_release(context, cloud.lease)
            if not plant:
                raise RuntimeError(f"native sample {iteration} has no real plant returns")
            for format_ in ("ply", "las", "laz"):
                seconds[f"{format_}_export"] = timed(
                    library, "cs_export_cloud", scanner, str(sample_dir / f"cloud.{format_}").encode(), format_.encode(),
                )
            stats = read_native_json(library, "cs_scan_stats", scanner)
            samples.append({
                "seconds": seconds, "end_day": end.value, "last_state_hash": bytes(digest).hex(),
                "logical_state_bytes": diagnostics["state_bytes"], "mesh_vertices": mesh.vertex_count,
                "mesh_triangles": mesh.index_count // 3, "points": cloud.element_count, "plant_returns": plant,
                "effective_observation_seed": stats["effective_observation_seed"],
                "output_bytes": {path.name: path.stat().st_size for path in sorted(sample_dir.iterdir())},
            })
        finally:
            if job:
                library.cs_job_destroy(job)
            if scanner:
                library.cs_scan_destroy(scanner)
            if sim:
                library.cs_sim_destroy(sim)
            library.cs_context_destroy(context)
    return {
        "exit_code": 0, "scenario_sha256": file_hash(args.spec), "scanner_sha256": file_hash(args.scanner),
        "native_dll_sha256": file_hash(args.dll), "day": args.day, "samples": samples,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="mode", required=True)
    process = subcommands.add_parser("process", help="time one launched process and sample its Windows peak working set")
    process.add_argument("--out", type=Path, required=True)
    process.add_argument("--timeout", type=float, default=120)
    process.add_argument("--capture-log", type=Path)
    process.add_argument("command", nargs=argparse.REMAINDER)
    native = subcommands.add_parser("native", help="time released C ABI calls with a live plant")
    for arg in ("dll", "spec", "scanner", "out"):
        native.add_argument(f"--{arg}", type=Path, required=True)
    native.add_argument("--day", type=int, required=True)
    native.add_argument("--samples", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args(argv)
    args.out = args.out.resolve()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = measure_native(args) if args.mode == "native" else measure_process(args)
    except (OSError, ValueError, RuntimeError) as error:
        result = {"exit_code": 1, "error": str(error)}
        print(f"measurement failed: {error}", file=sys.stderr)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
