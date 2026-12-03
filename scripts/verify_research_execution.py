"""Verify execution, fine archive display and custody in the packaged Windows player."""

import argparse
import ctypes
import gzip
import hashlib
import json
import mmap
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import zipfile

import verify_research_visuals as visual
import verify_w4_research_viewer as prior

NATIVE = {
    "research-native/cropsim.exe": "7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508",
    "research-native/cropsim_native.dll": "17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb",
}
TESTED_NATIVE = "93eee1d7aa49cd5258d836703181a02275f51895"
FINE_STORED = "bc5631f52381880530131e81ca4882817ec155b2377ad5597aa731dfcf1d490f"
FINE_RAW = "25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1"
CHUNK = 1024 * 1024
EXAMPLES = ("w4_plant_v1.json", "w4_controlled_v1.json")
CATALOG = Path("examples/research/controlled-catalog")
CATALOG_MANIFEST_SHA = "7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e"


def verify_catalog(package):
    source = prior.payload_identity(CATALOG)
    copied = prior.payload_identity(package / CATALOG)
    prior.require(len(source) == 37 and copied == source, "Packaged catalog does not match all 36 frozen presets")
    prior.require(copied["manifest.json"]["sha256"] == CATALOG_MANIFEST_SHA, "Frozen catalog manifest mismatch")
    return copied


def verify_layout(package):
    entries = list(package.rglob("*"))
    prior.require(not any(path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) &
                          stat.FILE_ATTRIBUTE_REPARSE_POINT for path in entries), "Staged package contains an aliased member")
    observed = prior.check_package(package, Path("data"), "il2cpp")
    prior.require(sum(path.is_file() for path in entries) == observed["payload_files"] + 1,
                  "Every staged file must be uniquely inventoried")
    for relative, expected in NATIVE.items():
        prior.require(prior.file_sha256(package / relative) == expected, f"Incorrect pinned native file {relative}")
        observed["artifacts"][relative] = expected
    for filename in EXAMPLES:
        relative = Path("examples/research") / filename
        prior.require(prior.file_sha256(package / relative) == prior.file_sha256(relative),
                      f"Packaged scenario differs from source {relative}")
    if (package / CATALOG).exists():
        observed["controlled_catalog"] = verify_catalog(package)
    package_identity = prior.read_json(package / "research-native/RUNTIME_SHA256.json")
    prior.require(package_identity == {
        "tested_revision": TESTED_NATIVE, "reported_revision": "93eee1d7aa49", "compiler": "msvc 19.51.36263.0",
        "sha256": {Path(path).name: digest for path, digest in NATIVE.items()},
    }, "Private native runtime manifest disagrees with custody")
    return observed


def stage(package, revision, support):
    prior.require(not support.is_relative_to(package), "Build support must be outside the shipping directory")
    workflow_package = (package / CATALOG).exists()
    if workflow_package or CATALOG.exists():
        verify_catalog(package)
    support.mkdir(parents=True, exist_ok=False)
    if workflow_package:
        regenerated = support / "regenerated-controlled-catalog"
        command = [sys.executable, "research/wave4/controlled_cases.py", "--base", "examples/research/w4_plant_v1.json",
                   "--out", str(regenerated)]
        with (support / "controlled-catalog-generation.log").open("wb") as diagnostics:
            subprocess.run(command, stdout=diagnostics, stderr=subprocess.STDOUT, check=True, timeout=60)
        prior.require(prior.payload_identity(regenerated) == verify_catalog(package),
                      "Catalog regeneration from the pinned base differs from the stage")
    for relative in (
        "CropSim_BackUpThisFolder_ButDontShipItWithYourGame",
        "CropSim_BurstDebugInformation_DoNotShip",
        "CropSim_Data/Plugins/x86_64/cropsim_native.pdb",
    ):
        item = (package / relative).resolve()
        prior.require(item.is_relative_to(package), f"Invalid build support path {item}")
        if item.exists():
            shutil.move(item, support / item.name)
    visual.stage(package, revision)
    readme = package / "README.md"
    text = readme.read_text(encoding="utf-8")
    text += """
## Run a native research scenario

Open **Run a research scenario**, select a bundled whole-plant or controlled
example or paste a local W4 scenario JSON path, and enter a target DAT supported
by its forcing, from 0 through 80. DAT 0 displays the initialized transplant.
The controlled example uses its prescribed forcing. Use the whole-plant scenario
for custom forcing. Select **Run native research scenario**. The result opens
as Run A after native execution and display
validation. The status shows the committed DAT and path of the saved result.
**Cancel research run** stops the current request.

Use **Import settings** to load an existing bundle into either slot. The importer
accepts raw JSON up to 3 GiB and gzip up to 512 MiB stored and 3 GiB decoded,
subject to retained-data, token and nesting limits. The private verified research
CLI and its adjacent DLL ship under research-native.
"""
    if workflow_package:
        text += """
## Author a draft or continue a checkpoint

Use the draft editor in **Run a research scenario** to start a new whole-plant
draft, open an existing scenario, edit forcing or management, and save a new
snapshot. The controlled catalog supplies 36 prescribed presets at depths 1, 4
and 5. Their prescribed fields are read-only.

Load a completed bundle into either slot and expand **Continue a checkpoint**.
Choose the loaded slot and a later target DAT within its forcing horizon and
the limits displayed by the form. The source remains available. A successful
continuation opens a new validated bundle in Run A and retains a copy of the
source checkpoint and a continuation receipt.
"""
    readme.write_text(text, encoding="utf-8")
    manifest_path = package / prior.PACKAGE_MANIFEST
    manifest = prior.read_json(manifest_path)
    manifest["files"] = prior.payload_identity(package)
    prior.write_json(manifest_path, manifest)
    return verify_layout(package)


def prepare(output, archive):
    output.mkdir(parents=True, exist_ok=False)
    prior.require(prior.file_sha256(archive) == FINE_STORED, "Accepted fine archive stored SHA-256")
    raw = output / "fine-equivalent.csrun"
    with gzip.open(archive, "rb") as decoded, raw.open("wb") as target:
        shutil.copyfileobj(decoded, target, CHUNK)
    prior.require(raw.stat().st_size == 404042835 and prior.file_sha256(raw) == FINE_RAW,
                  "Accepted fine archive decoded identity")
    with raw.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        patch = data.rfind(b'"opening_patches": [')
        leaf = data.find(b'"leaf_id": ', patch)
        prior.require(leaf > 32 * CHUNK and leaf - patch < 1000, "Expected late opening patch in pinned fixture")
        # Add a second spelling of the same decoded member to a skipped optical object.
        with gzip.open(output / "fine-escaped-duplicate.gz", "wb", compresslevel=1) as malformed:
            for offset in range(0, leaf, CHUNK):
                malformed.write(data[offset:min(offset + CHUNK, leaf)])
            malformed.write(br'"leaf_\u0069d": 3, ')
            for offset in range(leaf, len(data), CHUNK):
                malformed.write(data[offset:offset + CHUNK])
        with gzip.open(output / "fine-trailing-document.gz", "wb", compresslevel=1) as malformed:
            for offset in range(0, len(data), CHUNK):
                malformed.write(data[offset:offset + CHUNK])
            malformed.write(b"\n{")
    with (output / "oversized-gzip.gz").open("wb") as stream:
        stream.write(b"\x1f\x8b")
        stream.truncate(512 * CHUNK + 1)

    controlled_example = Path("examples/research/w4_controlled_v1.json")
    shutil.copyfile(controlled_example, output / "controlled-valid.json")
    original = prior.read_json(controlled_example)
    changed = json.loads(json.dumps(original))
    changed["days"][0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 143.5
    prior.write_json(output / "changed-controlled-forcing.json", changed)
    plant = prior.read_json(Path("examples/research/w4_plant_v1.json"))
    plant["days"][0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 143.5
    prior.write_json(output / "changed-plant-forcing.json", plant)
    invalid = json.loads(json.dumps(original))
    invalid["days"][0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = -1
    prior.write_json(output / "invalid-native-forcing.json", invalid)
    prior.write_json(output / "fixtures.json", {
        "archive": str(archive), "archive_sha256": FINE_STORED, "raw_sha256": FINE_RAW,
        "raw_bytes": raw.stat().st_size, "duplicate_offset": leaf,
        "files": prior.payload_identity(output),
    })


def owned_player(package, folder, args, expected):
    folder.mkdir()
    exe = package / "CropSim.exe"
    log = folder / "player.log"
    command = [str(exe), "-batchmode", *map(str, args), "-output", str(folder), "-logFile", str(log)]
    env = {k: v for k, v in os.environ.items() if not k.startswith("CROPSIM_")}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    begin = time.monotonic()
    with (folder / "stdout-stderr.txt").open("wb") as diagnostics:
        with subprocess.Popen(command, cwd=exe.parent, env=env, startupinfo=startup,
                              creationflags=subprocess.CREATE_NO_WINDOW,
                              stdout=diagnostics, stderr=subprocess.STDOUT) as player:
            peak = sample_peak(player)
            code = player.returncode
    result = {"command": command, "expected_exit": expected, "exit": code,
              "seconds": round(time.monotonic() - begin, 3), "peak_working_set_bytes": peak}
    prior.write_json(folder / "result.json", result)
    prior.require(code == expected, f"Exit {code}, expected {expected}. See {log}")
    return result


def sample_peak(player):
    import psutil

    peak = 0
    deadline = time.monotonic() + 300
    try:
        process = psutil.Process(player.pid)
        while player.poll() is None:
            try:
                # Windows provides peak working set since process creation.
                peak = max(peak, process.memory_info().peak_wset)
            except psutil.NoSuchProcess:
                pass
            if time.monotonic() > deadline:
                raise TimeoutError("Isolated player exceeded 300 seconds")
            time.sleep(0.1)
    finally:
        if player.poll() is None:
            player.kill()
            player.wait(15)
    return peak


def verify_shutdown(package, folder, scenario=None, day=1):
    """Close the packaged player while its own verified CLI is known to be active."""
    from ctypes import wintypes

    import psutil

    verify_layout(package)
    folder.mkdir(parents=True, exist_ok=False)
    exe = package / "CropSim.exe"
    expected_child = package / "research-native/cropsim.exe"
    scenario = scenario or package / "examples/research/w4_controlled_v1.json"
    command = [str(exe), "-researchScenario", str(scenario), "-researchRunDays", str(day),
               "-output", str(folder), "-logFile", str(folder / "player.log")]
    env = {k: v for k, v in os.environ.items() if not k.startswith("CROPSIM_")}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enumerate_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enumerate_callback, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    result = {"command": command}
    child = None
    classes = set()

    def window_for(process_id):
        windows = []

        @enumerate_callback
        def find(window, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
            if pid.value == process_id:
                name = ctypes.create_unicode_buffer(128)
                user32.GetClassNameW(window, name, len(name))
                classes.add(name.value)
                if name.value == "UnityWndClass":
                    windows.append(window)
            return True

        user32.EnumWindows(find, 0)
        return windows[0] if windows else None

    with (folder / "stdout-stderr.txt").open("wb") as diagnostics:
        with subprocess.Popen(command, cwd=exe.parent, env=env, startupinfo=startup,
                              creationflags=subprocess.CREATE_NO_WINDOW,
                              stdout=diagnostics, stderr=subprocess.STDOUT) as player:
            result["player_pid"] = player.pid
            process = psutil.Process(player.pid)
            child_handle = None
            try:
                deadline = time.monotonic() + 20
                window = None
                while time.monotonic() < deadline and player.poll() is None:
                    window = window or window_for(player.pid)
                    if child is None:
                        for candidate in process.children():
                            try:
                                if Path(candidate.exe()) != expected_child:
                                    continue
                                # Hold only this owned test child until the player receives close.
                                candidate.suspend()
                                child = candidate
                                break
                            except psutil.NoSuchProcess:
                                continue
                    if child is not None and window is not None:
                        break
                    time.sleep(0.001)
                result["owner_window_classes"] = sorted(classes)
                result["player_window_found"] = window is not None
                prior.require(child is not None and window is not None and child.is_running() and
                              child.status() == psutil.STATUS_STOPPED, "Failed to confirm an owned active native child")
                result.update(child_pid=child.pid, child_exe=str(expected_child), child_state_at_close=child.status())
                child_handle = kernel32.OpenProcess(0x00101000, False, child.pid)
                prior.require(child_handle, "Unable to retain an exit-evidence handle for the verified child")
                prior.require(user32.PostMessageW(window, 0x0010, 0, 0), "Could not close the owned Unity player window")
                prior.require(kernel32.WaitForSingleObject(child_handle, 10000) == 0,
                              "Owned native research child did not exit after closing its player")
                exit_code = wintypes.DWORD()
                prior.require(kernel32.GetExitCodeProcess(child_handle, ctypes.byref(exit_code)),
                              "Unable to read the owned child exit code")
                result["child_exit"] = exit_code.value
                result["player_exit"] = player.wait(15)
                jobs = folder / "research" / "native-runs"
                result["job_entries"] = sorted(item.name for item in jobs.iterdir()) if jobs.is_dir() else []
                prior.require(player.returncode == 0 and result["child_exit"] == 1 and not result["job_entries"] and
                              not (folder / "research_selftest.json").exists(), "Shutdown left pending or published files")
            finally:
                if child_handle:
                    kernel32.CloseHandle(child_handle)
                if player.poll() is None:
                    player.kill()
                    player.wait(10)
                    result["forced_player_cleanup"] = True
                if child is not None and child.is_running():
                    child.kill()
                    child.wait(10)
                    result["forced_child_cleanup"] = True
                prior.write_json(folder / "result.json", result)


def compare_scenario(submitted, embedded):
    """Compare every supplied member and preserve array order and exact native values."""
    if isinstance(submitted, dict):
        prior.require(isinstance(embedded, dict) and submitted.keys() <= embedded.keys(),
                      "Native scenario omitted submitted field(s)")
        for key, value in submitted.items():
            compare_scenario(value, embedded[key])
    elif isinstance(submitted, list):
        prior.require(isinstance(embedded, list) and len(submitted) == len(embedded), "Scenario array extent")
        for left, right in zip(submitted, embedded, strict=True):
            compare_scenario(left, right)
    else:
        prior.require(submitted == embedded and isinstance(submitted, bool) == isinstance(embedded, bool),
                      f"Submitted scenario value {submitted!r} changed to {embedded!r}")


def verify_execution(folder, scenario, day, marked=False):
    marker = prior.read_json(folder / "research_selftest.json")
    bundle = Path(marker["committed_bundle"])
    root = folder / "research" / "native-runs"
    prior.require(bundle.parent.parent == root and list(root.iterdir()) == [bundle.parent],
                  "Expected one atomically published result and no pending job")
    expected_names = ["receipt.json", "run.csrun", "scenario.json"]
    if marked:
        expected_names.insert(0, "COMMITTED")
        prior.require((bundle.parent / "COMMITTED").stat().st_size == 0, "Invalid publication marker")
    prior.require(sorted(p.name for p in bundle.parent.iterdir()) == expected_names,
                  "Committed result is incomplete")
    prior.require((bundle.parent / "scenario.json").read_bytes() == scenario.read_bytes(),
                  "Committed scenario did not preserve submitted bytes")
    input_sha = prior.file_sha256(scenario)
    bundle_sha = prior.file_sha256(bundle)
    receipt = prior.read_json(bundle.parent / "receipt.json")
    native = prior.read_json(bundle)
    prior.require(marker["executed_scenario_sha256"] == input_sha == receipt["scenario_sha256"],
                  "Staged scenario SHA-256")
    values = {
        "requested_dat": day, "bundle_sha256": bundle_sha, "declared_case_sha256": native.get("case_sha256"),
        "tested_native_revision": TESTED_NATIVE, "native_executable_sha256": NATIVE["research-native/cropsim.exe"],
        "native_library_sha256": NATIVE["research-native/cropsim_native.dll"],
    }
    for key, expected in values.items():
        prior.require(receipt[key] == expected, f"Receipt mismatch for {key}")
    prior.require(len({value for value in (input_sha, bundle_sha, native.get("case_sha256")) if value})
                  == (3 if native.get("case_sha256") else 2), "Input, bundle, and case evidence were conflated")
    prior.require(len(native["snapshots"]) == day + 1 and len(native["days"]) == day,
                  "Native DAT and retained trajectory lengths disagree")
    build = native["implementation"]["build"]
    prior.require(build["git_hash"] == "93eee1d7aa49" and build["git_dirty"] is False
                  and build["compiler"] == "msvc 19.51.36263.0" and build["toolchain"] == "msvc"
                  and build["core_version"] == "0.1.0" and build["build_type"] == "Release",
                  "Embedded native producer identity contradicts custody")
    compare_scenario(prior.read_json(scenario), native["scenario"])
    return prior.verify_research(folder, [bundle], day), native


def verify(package, fixtures, output):
    output.mkdir(parents=True, exist_ok=False)
    prior.write_json(output / "package.json", verify_layout(package))
    archive = Path(prior.read_json(fixtures / "fixtures.json")["archive"])
    scenarios = package / "examples" / "research"
    results = []
    runs = {}

    def run(name, flags, expected=0, readback=None):
        folder = output / name
        try:
            result = owned_player(package, folder, flags, expected)
            if readback:
                result["readback"] = readback(folder)
            prior.write_json(folder / "result.json", result)
        except (ValueError, KeyError, OSError) as error:
            result = {"error": str(error)}
        result["case"] = name
        results.append(result)
        print(f"{name}: {result.get('error', 'pass')}", flush=True)

    for name, scenario, day in (
        ("plant-transplant", scenarios / EXAMPLES[0], 0),
        ("plant-day-one", scenarios / EXAMPLES[0], 1),
        ("controlled-transplant", scenarios / EXAMPLES[1], 0),
        ("controlled-day-one", scenarios / EXAMPLES[1], 1),
        ("plant-changed-forcing", fixtures / "changed-plant-forcing.json", 1),
    ):
        def verify_run(folder):
            evidence, runs[name] = verify_execution(folder, scenario, day, marked=(package / CATALOG).is_dir())
            return evidence

        run(name, ["-researchScenario", scenario, "-researchRunDays", day,
                   "-researchExport", "-quitAfterResearch"], readback=verify_run)

    original, changed = runs.get("plant-day-one"), runs.get("plant-changed-forcing")
    if original and changed:
        prior.require(original["daily_hashes"][0] == changed["daily_hashes"][0] and
                      original["daily_hashes"][1] != changed["daily_hashes"][1],
                      "Standalone plant forcing change did not propagate into the result")

    invalid = fixtures / "invalid-native-forcing.json"
    run("invalid-native-forcing", ["-researchScenario", invalid, "-researchRunDays", 1, "-quitAfterResearch"],
        20, lambda folder: verify_rejection(folder, "exited with code"))
    changed_control = fixtures / "changed-controlled-forcing.json"
    run("changed-controlled-forcing", ["-researchScenario", changed_control, "-researchRunDays", 1, "-quitAfterResearch"],
        20, lambda folder: verify_rejection(folder, "differs from the canonical controlled case"))
    for name, path, day in (
        ("fine-gzip-transplant", archive, 0), ("fine-gzip-thinning", archive, 28),
        ("fine-gzip-endpoint", archive, 80), ("fine-raw-thinning", fixtures / "fine-equivalent.csrun", 28),
    ):
        run(name, ["-researchA", path, "-researchDay", day, "-researchExport", "-quitAfterResearch"],
            readback=lambda folder: prior.verify_research(folder, [path], day))
    for filename, message in (("fine-escaped-duplicate.gz", "duplicate"), ("fine-trailing-document.gz", "after"),
                              ("oversized-gzip.gz", "512 MiB")):
        run(filename, ["-researchA", fixtures / filename, "-researchDay", 0, "-quitAfterResearch"],
            20, lambda folder: verify_rejection(folder, message))
    prior.write_json(output / "run-summary.json", results)
    prior.require(all("error" not in result for result in results), "Inspect failed cases in run-summary.json")


def verify_rejection(folder, message):
    log = (folder / "player.log").read_text(encoding="utf-8-sig")
    prior.require(message.lower() in log.lower() and not (folder / "research_selftest.json").exists(),
                  f"Expected diagnostic {message!r} and no success marker in {folder}")
    jobs = folder / "research" / "native-runs"
    prior.require(not jobs.exists() or not list(jobs.iterdir()), "Rejected request left files in publication directory")
    return {"diagnostic": next(line for line in log.splitlines() if message.lower() in line.lower())}


def verify_projection(fixtures, exports):
    archive_path = Path(prior.read_json(fixtures / "fixtures.json")["archive"])
    native, compressed = prior.read_native(archive_path)
    uncompressed = {**compressed, "file_sha256": compressed["payload_sha256"],
                    "file_bytes": compressed["payload_bytes"]}
    frames = prior.native_frames(native)
    prior.require(len(frames) == 81 and len(native["days"]) == 80, "Full native DAT horizon")
    summary = {}
    for kind, identity in (("gzip", compressed), ("raw", uncompressed)):
        base = exports / kind
        path = base / "daily.tsv"
        metadata, (daily,) = prior.split_export(path)
        prior.verify_metadata(metadata["run"], native, identity, path)
        organ_count = 0
        event_count = 0
        for expected_dat, (row, frame) in enumerate(zip(daily, frames, strict=True)):
            prior.compare_cell(row["DAT"], expected_dat, f"{kind} DAT order")
            prior.compare_cell(row["declared_state_hash"], frame["native_state_hash"], f"{kind} DAT {expected_dat} hash")
            for key, expected in prior.expected_columns(native, frame).items():
                prior.compare_cell(row[key], expected, f"{kind} DAT {expected_dat} {key}")
            counts = prior.verify_records(base / f"day-{expected_dat:02}.tsv", native, identity, frame)
            organ_count += counts["organs"]
            event_count += counts["events"]
        summary[kind] = {"identity": identity, "daily_rows": len(daily), "organ_rows": organ_count,
                         "event_rows": event_count, "exports": prior.payload_identity(base)}
    prior.write_json(exports / "projection-verdict.json", summary)


def archive_package(package, destination, extraction=None):
    observed = verify_layout(package)
    identities = prior.payload_identity(package)
    manifest_path = package / prior.PACKAGE_MANIFEST
    identities[prior.PACKAGE_MANIFEST] = {
        "sha256": prior.file_sha256(manifest_path), "size_bytes": manifest_path.stat().st_size,
    }
    prefix = package.name + "/"
    if extraction is not None:
        prior.require(not extraction.is_relative_to(package) and not package.is_relative_to(extraction),
                      "Relocation requires a new directory outside the staged package")
        prior.require(not extraction.exists(), f"Relocation already exists: {extraction}")
    with zipfile.ZipFile(destination, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for relative in sorted(identities):
            archive.write(package / relative, prefix + relative)
    with zipfile.ZipFile(destination) as archive:
        prior.require(sorted(archive.namelist()) == [prefix + relative for relative in sorted(identities)],
                      "Released ZIP file names differ from the manifest")
        for relative, expected in identities.items():
            member = prefix + relative
            with archive.open(member) as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            prior.require(digest == expected["sha256"] and archive.getinfo(member).file_size == expected["size_bytes"],
                          f"Released ZIP payload mismatch for {member}")
        if extraction is not None:
            extraction.mkdir()
            for relative in identities:
                target = extraction / package.name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(prefix + relative) as source, target.open("xb") as stream:
                    shutil.copyfileobj(source, stream, CHUNK)
            relocated = verify_layout(extraction / package.name)
            prior.require({k: v for k, v in observed.items() if k != "path"} ==
                          {k: v for k, v in relocated.items() if k != "path"}, "Relocated extraction differs from stage")
            observed["relocated_path"] = relocated["path"]
    observed["archive"] = {"path": str(destination), "sha256": prior.file_sha256(destination),
                           "size_bytes": destination.stat().st_size}
    prior.write_json(destination.parent / "shipping-identity.json", observed)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name, parameters in (("stage", ("package", "revision", "support")), ("prepare", ("output", "archive")),
                             ("verify", ("package", "fixtures", "output")),
                             ("projection", ("fixtures", "exports")), ("zip", ("package", "destination")),
                             ("shutdown", ("package", "output"))):
        action = actions.add_parser(name)
        for param in parameters:
            action.add_argument(f"--{param}", required=True, type=str if param == "revision" else Path)
        if name == "shutdown":
            action.add_argument("--scenario", type=Path)
            action.add_argument("--days", type=int, choices=(1, 80), default=1)
        if name == "zip":
            action.add_argument("--extraction", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        print(stage(args.package.resolve(), args.revision, args.support.resolve()))
    elif args.action == "prepare":
        prepare(args.output.resolve(), args.archive.resolve())
    elif args.action == "verify":
        verify(args.package.resolve(), args.fixtures.resolve(), args.output.resolve())
    elif args.action == "projection":
        verify_projection(args.fixtures.resolve(), args.exports.resolve())
    elif args.action == "shutdown":
        verify_shutdown(args.package.resolve(), args.output.resolve(),
                        args.scenario.resolve() if args.scenario else None, args.days)
    else:
        print(archive_package(args.package.resolve(), args.destination.resolve(),
                              args.extraction.resolve() if args.extraction else None))


if __name__ == "__main__":
    ctypes.windll.kernel32.SetErrorMode(0x8003)
    main()
