"""Measure the exact Windows Research player's retained replay and native shutdown."""

import argparse
import csv
import ctypes
from ctypes import wintypes
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import time

import psutil

import verify_research_execution as execution
import verify_w4_research_viewer as prior

AGGREGATE_SHA = "bf618ea9a4f02ff33a414ac09cdf4e65d1a06efe5960b57acd95cd5f8126ac43"
FINE_CASE = "CTRLPLANT-LOD-D1S1"
FINE_ROOT = Path("parallel-cases") / FINE_CASE
CHUNK = 1024 * 1024


def archive_identity(path):
    raw_hash = hashlib.sha256()
    raw_size = 0
    with gzip.open(path, "rb") as stream:
        while chunk := stream.read(CHUNK):
            raw_hash.update(chunk)
            raw_size += len(chunk)
    return {"sha256": prior.file_sha256(path), "size_bytes": path.stat().st_size,
            "raw_sha256": raw_hash.hexdigest(), "raw_size_bytes": raw_size}


def retained_pair(evidence):
    aggregate_path = evidence / "aggregate-manifest.json"
    prior.require(prior.file_sha256(aggregate_path) == AGGREGATE_SHA, "Unrecognized retained aggregate manifest")
    aggregate = prior.read_json(aggregate_path)
    matches = {}
    for role, run_name, day in (("checkpoint", "ripening-checkpoint", 68), ("direct", "direct", 80)):
        selector = f"{FINE_CASE}-depth-4--{run_name}/"
        key, = [name for name in aggregate["receipt_sha256"] if name.startswith(FINE_ROOT.as_posix() + "/")
                and selector in name]
        receipt_path = evidence / key
        receipt_sha = prior.file_sha256(receipt_path)
        prior.require(receipt_sha == aggregate["receipt_sha256"][key], f"Retained {role} receipt SHA-256")
        receipt = prior.read_json(receipt_path)
        prior.require(receipt["case_id"] == FINE_CASE and receipt["depth"] == 4 and
                      receipt["committed_day"] == day and receipt["validation"]["status"] == "valid" and
                      receipt["build"]["source_revision"] == execution.TESTED_NATIVE and
                      receipt["build"]["executable_sha256"] == execution.NATIVE["research-native/cropsim.exe"],
                      f"Retained {role} receipt contract")
        archived = receipt["artifacts"]["bundle"]
        path = (evidence / FINE_ROOT / archived["path"]).resolve()
        prior.require(path.is_relative_to(evidence / FINE_ROOT), f"Uncontained archive {path}")
        identity = archive_identity(path)
        prior.require(all(value == archived[key] for key, value in identity.items()), f"Retained {role} archive identity")
        matches[role] = {"path": str(path), "receipt": str(receipt_path), "receipt_sha256": receipt_sha,
                         "committed_dat": day, "case_sha256": receipt["case_sha256"],
                         "identity": identity, "record_sha256": receipt["record_sha256"]}
    prefix = matches["checkpoint"]
    direct = matches["direct"]
    prior.require(prefix["case_sha256"] == direct["case_sha256"], "Checkpoint and direct case identity")
    for field in ("daily_hashes", "days", "snapshots"):
        records = prefix["record_sha256"][field]
        prior.require(records == direct["record_sha256"][field][:len(records)], f"Independent retained prefix parity {field}")
    return matches


def logical_bytes(folder):
    total = 0
    for path in folder.rglob("*"):
        try:
            if path.is_file():
                total += path.stat().st_size
        except FileNotFoundError:
            # The player may have renamed or discarded this pending job between samples.
            continue
    return total


class OwnedWindowsChild:
    def __init__(self, process, expected_path):
        self.process = process
        self.expected_path = expected_path
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = None
        self.child = None

    def find(self):
        if self.child is not None:
            return self.child
        try:
            for candidate in self.process.children():
                try:
                    if Path(candidate.exe()) != self.expected_path:
                        continue
                    handle = self.kernel.OpenProcess(0x00101000, False, candidate.pid)
                    if not handle:
                        continue
                    self.handle = handle
                    self.child = candidate
                    return candidate
                except psutil.NoSuchProcess:
                    continue
        except psutil.NoSuchProcess:
            pass
        return None

    def exit_code(self, timeout=0):
        if not self.handle or self.kernel.WaitForSingleObject(self.handle, timeout) != 0:
            return None
        value = wintypes.DWORD()
        prior.require(self.kernel.GetExitCodeProcess(self.handle, ctypes.byref(value)), "Owned native exit query failed")
        return value.value

    def cleanup(self):
        if self.child is not None and self.exit_code() is None:
            try:
                self.child.kill()
                self.child.wait(10)
            except psutil.NoSuchProcess:
                pass
        if self.handle:
            self.kernel.CloseHandle(self.handle)


def close_owned_window(pid):
    user = ctypes.WinDLL("user32", use_last_error=True)
    windows = []
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = [callback, wintypes.LPARAM]
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    @callback
    def find(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid:
            name = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(window, name, len(name))
            if name.value == "UnityWndClass":
                windows.append(window)
        return True

    prior.require(user.EnumWindows(find, 0) and len(windows) == 1, "Expected one window for the owned Unity player")
    prior.require(user.PostMessageW(windows[0], 0x0010, 0, 0), "Could not send WM_CLOSE to the owned Unity player")


def run_player(package, fixtures, output, case, evidence=None, saved_draft=None):
    prior.require(not output.is_relative_to(package), "Keep acceptance evidence outside the release package")
    execution.verify_layout(package)
    execution.verify_catalog(package)
    retained = retained_pair(evidence) if case == "fine" else None
    output.mkdir(parents=True, exist_ok=False)
    exe = package / "CropSim.exe"
    expected_child = package / "research-native/cropsim.exe"
    command = [str(exe), "-researchWorkflowCase", case, "-researchWorkflowFixtures", str(fixtures),
               "-output", str(output), "-logFile", str(output / "player.log")]
    if retained:
        command += ["-researchWorkflowFineCheckpoint", retained["checkpoint"]["path"]]
        prior.write_json(output / "retained-custody.json", retained)
    saved_identity = None
    if saved_draft:
        lineage = saved_draft.parent / "lineage.json"
        saved_identity = {str(path): prior.file_sha256(path) for path in (saved_draft, lineage)}
        command += ["-researchWorkflowSavedDraft", str(saved_draft)]
    env = {key: value for key, value in os.environ.items() if not key.startswith("CROPSIM_")}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    jobs = output / "research/native-runs"
    start = time.monotonic()
    scratch_free = shutil.disk_usage(output).free
    result = {"command": command, "free_ram_at_launch_bytes": psutil.virtual_memory().available,
              "free_scratch_at_launch_bytes": scratch_free, "player_peak_working_set_bytes": 0,
              "child_peak_working_set_bytes": 0, "sampled_peak_scratch_bytes": 0,
              "sampled_peak_combined_resident_bytes": 0, "child_sample_count": 0}

    with (output / "stdout-stderr.txt").open("wb") as diagnostics, (output / "samples.csv").open("w", newline="") as samples:
        writer = csv.writer(samples)
        writer.writerow(("elapsed_s", "player_working_set", "player_peak_working_set", "native_working_set",
                         "native_peak_working_set", "scratch_logical_size", "owned_child_pid"))
        player = subprocess.Popen(command, cwd=exe.parent, env=env, startupinfo=startup,
                                  creationflags=subprocess.CREATE_NO_WINDOW,
                                  stdout=diagnostics, stderr=subprocess.STDOUT)
        process = psutil.Process(player.pid)
        result["player_pid"] = player.pid
        native = OwnedWindowsChild(process, expected_child)
        signalled = False
        try:
            while player.poll() is None:
                elapsed = time.monotonic() - start
                prior.require(elapsed < (720 if retained else 150), "The player acceptance case timed out")
                child = native.find() if retained or (output / "workflow-interrupt-ready.txt").is_file() else None
                player_rss = player_peak = child_rss = child_peak = 0
                try:
                    memory = process.memory_info()
                    player_rss, player_peak = memory.rss, memory.peak_wset
                except psutil.NoSuchProcess:
                    pass
                if child and native.exit_code() is None:
                    try:
                        memory = child.memory_info()
                        child_rss, child_peak = memory.rss, memory.peak_wset
                        result["child_sample_count"] += 1
                        if not signalled and case != "fine":
                            child.suspend()
                            prior.require(native.exit_code() is None and child.status() == psutil.STATUS_STOPPED,
                                          "Owned verified native child is not active and suspended")
                            result["child_state_at_action"] = child.status()
                            if case == "close":
                                close_owned_window(player.pid)
                            else:
                                (output / "workflow-child-observed.txt").write_text(f"{child.pid}\n", encoding="utf-8")
                            signalled = True
                    except psutil.NoSuchProcess:
                        pass
                scratch = logical_bytes(jobs) if jobs.is_dir() else 0
                writer.writerow((round(elapsed, 4), player_rss, player_peak, child_rss, child_peak, scratch,
                                 child.pid if child else ""))
                result["player_peak_working_set_bytes"] = max(result["player_peak_working_set_bytes"], player_peak)
                result["child_peak_working_set_bytes"] = max(result["child_peak_working_set_bytes"], child_peak)
                result["sampled_peak_scratch_bytes"] = max(result["sampled_peak_scratch_bytes"], scratch)
                result["sampled_peak_combined_resident_bytes"] = max(result["sampled_peak_combined_resident_bytes"],
                                                                      player_rss + child_rss)
                time.sleep(0.05 if retained else 0.003)
            result.update(player_exit=player.returncode, child_exit=native.exit_code(10000),
                          child_pid=native.child.pid if native.child else None, child_exe=str(expected_child),
                          seconds=round(time.monotonic() - start, 3))
            prior.require(player.returncode == 0, f"Player exited {player.returncode}. See {output / 'player.log'}")
            if case == "reopen":
                prior.require(saved_identity and (output / "workflow-pass.txt").is_file() and
                              all(prior.file_sha256(Path(path)) == digest for path, digest in saved_identity.items()),
                              "Fresh player did not preserve the persisted scenario and lineage")
                result.update(saved_draft=saved_identity, **{"pass": True})
                return result
            prior.require(result["child_sample_count"] > 0, "No verified native child was observed")
            prior.require(result["child_exit"] == (0 if retained else 1), "Unexpected owned native process exit")
            if retained:
                result["readback"] = verify_fine(output, retained)
            else:
                entries = sorted(item.name for item in jobs.iterdir()) if jobs.is_dir() else []
                result["job_entries"] = entries
                with (output / "workflow-paths.tsv").open(encoding="utf-8", newline="") as ledger:
                    prior_bundle, = [Path(row["bundle"]) for row in csv.DictReader(ledger, delimiter="\t")
                                     if row["case"] == "interrupt-prior"]
                prior_receipt = prior_bundle.parent / "receipt.json"
                expected_receipt = (output / "workflow-interrupt-ready.txt").read_text(encoding="utf-8").strip().replace("-", "").lower()
                prior.require(signalled and entries == [prior_bundle.parent.name] and prior_bundle.parent.parent == jobs and
                              (prior_bundle.parent / "COMMITTED").stat().st_size == 0 and
                              prior.file_sha256(prior_bundle) == prior.file_sha256(fixtures / "controlled/day3.csrun") and
                              prior.file_sha256(prior_receipt) == expected_receipt,
                              "Interruption changed the prior committed bytes, produced a new job, or missed the requested action")
                prior.require((output / "workflow-pass.txt").exists() == (case != "close"), "Unexpected UI completion marker")
            result["pass"] = True
        finally:
            if player.poll() is None:
                player.kill()
                player.wait(15)
                result["forced_player_cleanup"] = True
            native.cleanup()
            prior.write_json(output / "measurement.json", result)
    return result


def verify_fine(output, retained):
    prior.require((output / "workflow-pass.txt").is_file(), "The fine UI journey did not complete")
    with (output / "workflow-paths.tsv").open(encoding="utf-8", newline="") as stream:
        artifacts = {line["case"]: Path(line["bundle"]) for line in csv.DictReader(stream, delimiter="\t")}
    bundle = artifacts["fine-gzip"]
    checkpoint = bundle.parent / "checkpoint.csrun.gz"
    receipt = prior.read_json(bundle.parent / "receipt.json")
    prior.require((bundle.parent / "COMMITTED").stat().st_size == 0, "Invalid fine publication marker")
    direct = retained["direct"]["identity"]
    source = retained["checkpoint"]["identity"]
    prior.require(bundle.stat().st_size == direct["raw_size_bytes"] and prior.file_sha256(bundle) == direct["raw_sha256"],
                  "Fine continuation is not bit-for-bit equal to the archived direct run")
    prior.require(archive_identity(checkpoint) == source and archive_identity(Path(retained["checkpoint"]["path"])) == source,
                  "Archived or original checkpoint differs from retained custody")
    expected = {"checkpoint_sha256": source["sha256"], "checkpoint_payload_sha256": source["raw_sha256"],
                "bundle_sha256": direct["raw_sha256"], "declared_case_sha256": retained["checkpoint"]["case_sha256"],
                "source_dat": 68, "requested_dat": 80, "tested_native_revision": execution.TESTED_NATIVE,
                "native_executable_sha256": execution.NATIVE["research-native/cropsim.exe"],
                "native_library_sha256": execution.NATIVE["research-native/cropsim_native.dll"]}
    prior.require(all(receipt.get(key) == value for key, value in expected.items()), "Fine continuation receipt identity")
    for dat in (80, 28, 27):
        for key in (f"fine-dat{dat}", f"fine-records-dat{dat}"):
            prior.require(artifacts[key].is_file() and artifacts[key].is_relative_to(output), f"Missing display export {key}")
    return {"bundle": str(bundle), "receipt": receipt, "prefix_dat": 68, "compared_output_identity": direct,
            "exact_direct_bytes": True, "artifacts": {key: str(path) for key, path in artifacts.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=("fine", "cancel", "back", "close", "reopen"))
    for option in ("package", "fixtures", "output", "evidence", "saved-draft"):
        parser.add_argument(f"--{option}", required=option in ("package", "fixtures", "output"),
                            type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    if args.case == "fine" and args.evidence is None:
        parser.error("The fine case requires --evidence with the retained depth-4 campaign root")
    if args.case == "reopen" and args.saved_draft is None:
        parser.error("The reopen case requires --saved-draft from the earlier journey")
    result = run_player(args.package, args.fixtures, args.output, args.case, args.evidence, args.saved_draft)
    print(f"{args.case} passed in {result['seconds']} seconds. {args.output / 'measurement.json'}")


if __name__ == "__main__":
    ctypes.windll.kernel32.SetErrorMode(0x8003)
    main()
