"""Verify the frozen Research catalog and prepare short native workflow fixtures."""

import argparse
import ctypes
import gzip
import hashlib
import json
import msvcrt
import shutil
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.wave4 import controlled_cases
import verify_research_execution as player_verifier

BASE = ROOT / "examples" / "research" / "w4_plant_v1.json"
BUILD_REVISION = "93eee1d7aa49cd5258d836703181a02275f51895"
FROZEN_MANIFEST_SHA256 = "7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e"
RUNTIME_SHA256 = {
    "cropsim.exe": "7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508",
    "cropsim_native.dll": "17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb",
}
BEAM_POINTER = "/days/0/intervals/0/beams/0/normal_par_umol_photons_m2_s"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return controlled_cases._read_json(path.read_text(encoding="utf-8"))


def write(path, document):
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def verified_runtime(source, output):
    # Stage a private pair so the artifact selected for the run is the pair we hash.
    output.mkdir()
    for name, digest in RUNTIME_SHA256.items():
        target = output / name
        shutil.copyfile(source / name, target)
        require(sha(target) == digest, f"pinned runtime SHA-256 mismatch for {name}")
    return output / "cropsim.exe"


def native_run(exe, source, target_day, destination, *, succeeds=True):
    arguments = [str(exe), "run", str(source), "--days", str(target_day),
                 "--hash-every-day", "--out", str(destination)]
    start = time.monotonic()
    peak_working = 0
    peak_scratch = 0
    stdout = destination.with_suffix(".stdout.txt")
    stderr = destination.with_suffix(".stderr.txt")
    with stdout.open("wb") as out, stderr.open("wb") as err:
        with subprocess.Popen(arguments, cwd=destination.parent, stdin=subprocess.DEVNULL,
                              stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            process = psutil.Process(child.pid)
            deadline = start + 60
            while True:
                try:
                    peak_working = max(peak_working, process.memory_info().peak_wset)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
                scratch = sum(file.stat().st_size for file in destination.parent.glob(destination.name + "*")
                              if file.exists())
                peak_scratch = max(peak_scratch, scratch)
                if child.poll() is not None:
                    break
                if time.monotonic() > deadline:
                    child.kill()
                    child.wait()
                    raise TimeoutError(f"short native workflow check timed out: {destination}")
                time.sleep(0.005)
    if succeeds:
        require(child.returncode == 0 and destination.is_file(),
                f"native DAT {target_day} failed with {child.returncode}: {stderr.read_text(encoding='utf-8')}")
        bundle = load(destination)
        build = bundle["implementation"]["build"]
        require(build["git_hash"] == BUILD_REVISION[:12] and build["git_dirty"] is False
                and build["build_type"] == "Release" and build["compiler"] == "msvc 19.51.36263.0"
                and build["core_version"] == "0.1.0", f"unverified build in {destination}: {build}")
        require(bundle["committed_day"] == target_day and len(bundle["daily_hashes"]) == target_day + 1,
                f"wrong committed day or daily hash count in {destination}")
    else:
        require(child.returncode != 0 and not destination.exists(),
                f"invalid scenario produced native output: {source}")
    return {
        "command": arguments, "exit_code": child.returncode,
        "seconds": round(time.monotonic() - start, 3),
        "peak_working_set_bytes": peak_working,
        "sampled_peak_native_output_bytes": peak_scratch,
        "output_bytes": destination.stat().st_size if succeeds else None,
        "output_sha256": sha(destination) if succeeds else None,
    }


def catalog_checks(exe, catalog, output):
    # Recreate from the pinned contract independently of the player's catalog reader.
    frozen = output / "frozen"
    manifest = controlled_cases.generate_cases(BASE, frozen)
    original_manifest = catalog / "manifest.json"
    require(sha(original_manifest) == sha(frozen / "manifest.json") == FROZEN_MANIFEST_SHA256,
            "catalog manifest differs from the frozen generator output")
    expected_names = {"manifest.json", *(item["input_path"] for item in manifest["cases"])}
    actual_names = {path.relative_to(catalog).as_posix() for path in catalog.rglob("*") if path.is_file()}
    require(actual_names == expected_names, "catalog has missing or unmanifested input files")
    evidence = []
    for item in manifest["cases"]:
        relative = Path(item["input_path"])
        package_file = catalog / relative
        require(sha(package_file) == sha(frozen / relative) == item["input_raw_sha256"],
                f"catalog input SHA-256 mismatch: {relative}")
        destination = output / "results" / relative.with_suffix(".csrun")
        destination.parent.mkdir(exist_ok=True, parents=True)
        receipt = native_run(exe, package_file, 0, destination)
        identity = controlled_cases.verify_native_identity(package_file, destination)
        evidence.append({**item, **receipt, "native_case_sha256": identity,
                         "dat0_state_hash": load(destination)["daily_hashes"][0]})
        print(f"PASS {item['case_id']} depth {item['depth']} DAT 0", flush=True)
    require(len({row["native_case_sha256"] for row in evidence}) == 36,
            "expected 36 distinct native case/depth digests")
    return {"catalog_manifest_sha256": sha(original_manifest), "checks": evidence}


def fixture_checks(exe, output):
    controlled = output / "controlled"
    controlled.mkdir()
    generated = output / "canonical"
    case = "CTRLPLANT-REF-D1S1"
    controlled_cases.generate_cases(BASE, generated, [case], [1])
    controlled_input = controlled / "scenario.json"
    shutil.copyfile(generated / case / "depth-1.json", controlled_input)
    plant = output / "plant"
    plant.mkdir()
    plant_input = plant / "scenario.json"
    shutil.copyfile(BASE, plant_input)
    runs = []
    for family, source in [("plant", plant_input), ("controlled", controlled_input)]:
        day2 = source.parent / "day2.csrun"
        day3 = source.parent / "day3.csrun"
        resumed = source.parent / "native-resumed-day3.csrun"
        runs.append(native_run(exe, source, 2, day2))
        runs.append(native_run(exe, source, 3, day3))
        runs.append(native_run(exe, day2, 3, resumed))
        require(sha(day3) == sha(resumed), f"{family} DAT 2 to 3 native direct/resume bytes differ")
        require(load(day2)["daily_hashes"] == load(day3)["daily_hashes"][:3], f"{family} prefix hashes differ")
        with (source.parent / "day2.csrun.gz").open("xb") as stream:
            with gzip.GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as compressed:
                compressed.write(day2.read_bytes())
        print(f"PASS pinned {family} DAT 2 to 3 native replay", flush=True)

    management = output / "management"
    management.mkdir()
    for name, ids in [("eligible", [7, 6]), ("ineligible", [7, 7])]:
        scenario = load(plant_input)
        scenario["days"][0]["events"] = [{"kind": "prune_leaf", "organ_id": leaf} for leaf in ids]
        source = management / f"{name}.json"
        write(source, scenario)
        runs.append(native_run(exe, source, 1, management / f"{name}.csrun", succeeds=name == "eligible"))
    accepted = load(management / "eligible.csrun")
    events = [event for event in accepted["days"][0]["events"] if event["kind"] == "prune_leaf"]
    require([(event["organ_id"], event["exported_structural_dm_mg"]) for event in events] == [(7, 25.2), (6, 25.2)],
            "unexpected native management order or structural dry mass")
    rejection = (management / "ineligible.stderr.txt").read_text(encoding="utf-8")
    require("day 1: invalid or duplicate removal target 7" in rejection, "native event validation did not reject repeated leaf")
    print("PASS eligible ordered and ineligible repeated native pruning", flush=True)
    return {"checks": runs}


def sparse_file(path, source, length):
    with path.open("xb") as file:
        # FSCTL_SET_SPARSE preserves disk space for the offset-only limit fixture.
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(file.fileno()))
        transferred = ctypes.c_uint32()
        if not ctypes.windll.kernel32.DeviceIoControl(handle, 0x900C4, None, 0, None, 0,
                                                       ctypes.byref(transferred), None):
            raise ctypes.WinError()
        file.write(source.read_bytes())
        file.truncate(length)


def adverse_fixtures(fixtures, stored_limit, decoded_limit):
    plant = fixtures / "plant"
    original = plant / "day2.csrun"
    original_gzip = plant / "day2.csrun.gz"
    trailer = bytearray(original_gzip.read_bytes())
    trailer[-8] ^= 0x01
    with (plant / "day2-tampered-trailer.csrun.gz").open("xb") as file:
        file.write(trailer)
    unsupported = load(original)
    unsupported["implementation"]["build"]["git_hash"] = "000000000000"
    write(plant / "day2-unsupported-build.csrun", unsupported)
    unknown_format = load(original)
    unknown_format["format"] = "cropsim-w4-unknown-run-1"
    write(plant / "day2-unsupported-format.csrun", unknown_format)
    tampered = load(original)
    tampered["days"][0]["opening_patches"][0]["active_area_m2"] *= 1.01
    write(plant / "day2-hidden-tamper.csrun", tampered)
    control = fixtures / "controlled"
    invalid = load(control / "scenario.json")
    invalid["days"][0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 143.5
    write(control / "invalid-forcing.json", invalid)
    sparse_file(plant / "oversize-stored.csrun.gz", original_gzip, stored_limit + 1)

    pad = decoded_limit + 1 - original.stat().st_size
    require(pad > 0, "decoded limit fixture must exceed the original payload size")
    spaces = b" " * (1024 * 1024)
    with (plant / "oversize-decoded.csrun.gz").open("xb") as file:
        with gzip.GzipFile(filename="", fileobj=file, mode="wb", compresslevel=1, mtime=0) as compressed:
            while pad:
                count = min(pad, len(spaces))
                compressed.write(spaces[:count])
                pad -= count
            compressed.write(original.read_bytes())
    print(f"Wrote adverse candidates under {plant}. Stored {stored_limit + 1:,} bytes and "
          f"decoded {decoded_limit + 1:,} bytes.")


def player_paths(output):
    require((output / "workflow-pass.txt").is_file() and not (output / "workflow-fail.txt").exists(),
            "The player did not pass its real UI journey")
    rows = (output / "workflow-paths.tsv").read_text(encoding="utf-8-sig").splitlines()
    require(rows[0] == "case\tbundle", "Unexpected player path ledger heading")
    paths = {}
    for row in rows[1:]:
        name, file = row.split("\t")
        path = Path(file).resolve()
        require(name not in paths and path.is_relative_to(output) and path.is_file(),
                f"Invalid or duplicate player output path: {row}")
        paths[name] = path
    require((output / "workflow-ui.tsv").stat().st_size > 0, "Missing UI control ledger")
    return paths


def receipt_for(bundle, expected):
    marker = bundle.parent / "COMMITTED"
    require(marker.is_file() and marker.stat().st_size == 0, f"{bundle}: missing the atomic publication marker")
    receipt = load(bundle.parent / "receipt.json")
    fields = {
        "bundle_sha256": sha(bundle),
        "tested_native_revision": BUILD_REVISION,
        "native_executable_sha256": RUNTIME_SHA256["cropsim.exe"],
        "native_library_sha256": RUNTIME_SHA256["cropsim_native.dll"],
        **expected,
    }
    for name, value in fields.items():
        require(name in receipt and receipt[name] == value, f"{bundle}: receipt field {name} differs")
    return receipt


def verify_player_continuation(output, path, source_dir, gzip_source):
    parent = source_dir / ("day2.csrun.gz" if gzip_source else "day2.csrun")
    payload = source_dir / "day2.csrun"
    direct = source_dir / "day3.csrun"
    require(path.parent.parent == output / "research" / "native-runs", f"Unexpected publication path: {path}")
    files = {"run.csrun", "receipt.json", "COMMITTED", "checkpoint.csrun.gz" if gzip_source else "checkpoint.csrun"}
    require({item.name for item in path.parent.iterdir()} == files, f"Unexpected checkpoint custody files: {path}")
    archived = path.parent / ("checkpoint.csrun.gz" if gzip_source else "checkpoint.csrun")
    require(sha(archived) == sha(parent), f"Player changed archived checkpoint bytes: {path}")
    require(sha(path) == sha(direct), f"Player continuation and direct native output differ: {path}")
    result = load(path)
    require(result["daily_hashes"][:3] == load(payload)["daily_hashes"], f"Player continuation prefix differs: {path}")
    return receipt_for(path, {
        "format": "cropsim-research-continuation-receipt-1", "source_dat": 2, "requested_dat": 3,
        "checkpoint_sha256": sha(archived), "checkpoint_payload_sha256": sha(payload),
        "declared_case_sha256": result.get("case_sha256"),
    })


def verify_player_draft(paths, fixtures):
    bundle = paths["edited-forcing"]
    saved = paths["edited-forcing-saved"]
    require(sha(bundle.parent / "scenario.json") == sha(saved), "Player did not execute the saved draft bytes")
    scenario = load(saved)
    par = scenario["days"][0]["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"]
    require(par == 143.5, "The entered PAR edit was not saved")
    provenance = scenario["provenance"][BEAM_POINTER]
    description = "Changed from 230 to 143.5."
    require(provenance["confidence"] == "D" and bool(provenance["units"]) and description in provenance["description"],
            "The PAR edit lost unit, values or design provenance")
    lineage = load(saved.parent / "lineage.json")
    require(lineage["source_sha256"] == sha(fixtures / "plant" / "scenario.json")
            and lineage["draft_sha256"] == sha(saved), "The saved draft lineage does not bind source and edited bytes")
    result = load(bundle)
    player_verifier.compare_scenario(scenario, result["scenario"])
    baseline = load(fixtures / "plant" / "day2.csrun")
    require(result["daily_hashes"][0] == baseline["daily_hashes"][0]
            and result["daily_hashes"][1] != baseline["daily_hashes"][1],
            "Expected the same transplant and a changed DAT 1 biological hash")
    comparison = paths["edited-forcing-export"].read_text(encoding="utf-8-sig").splitlines()
    hashes = [row.split("\t")[:3] for row in comparison if row.startswith("1\t")]
    require(["1", bytes(result["daily_hashes"][1]).hex(), bytes(baseline["daily_hashes"][1]).hex()] in hashes,
            "The actual comparison export does not identify the edited and baseline DAT 1 records")
    require(any(row.startswith("A\tdeclared_scenario_provenance_json\t") and BEAM_POINTER in row
                and description in row for row in comparison), "The comparison export lacks beam provenance")
    return receipt_for(bundle, {
        "format": "cropsim-research-execution-receipt-1", "requested_dat": 1, "scenario_sha256": sha(saved),
    })


def verify_player_management(paths, fixtures):
    bundle = paths["management"]
    expected = load(fixtures / "management" / "eligible.csrun")
    actual = load(bundle)
    require(actual["daily_hashes"] == expected["daily_hashes"], "Displayed management hashes differ from native control")
    day_hash = bytes(actual["daily_hashes"][1]).hex()
    native_removals = [item for item in actual["days"][0]["events"] if item["kind"] == "prune_leaf"]
    require([(item["organ_id"], item["exported_structural_dm_mg"]) for item in native_removals]
            == [(7, 25.2), (6, 25.2)], "Player run changed management order or export")
    records = paths["management-records"].read_text(encoding="utf-8-sig").splitlines()
    events = [row.split("\t") for row in records if row.startswith("1\tprune_leaf\t")]
    require([(int(event[2]), float(event[3])) for event in events] == [(7, 25.2), (6, 25.2)],
            "Player organ export changed event order or exported dry mass")
    organs = [row.split("\t") for row in records if row.startswith(f"1\t{day_hash}\t")]
    tombstones = [row for row in organs if int(row[2]) in (6, 7)]
    require(len(tombstones) == 2 and all(row[8] == "False" and row[11] == "1"
                                         and float(row[14]) == 25.2 for row in tombstones),
            "Player organ export lost an ordered removal's tombstone")
    daily = paths["management-export"].read_text(encoding="utf-8-sig")
    require(day_hash in daily and "exported_structure_mgDM" in daily,
            "Player daily export lacks the managed record or export units")
    return receipt_for(bundle, {"format": "cropsim-research-execution-receipt-1", "requested_dat": 1,
                                "scenario_sha256": sha(bundle.parent / "scenario.json")})


def player_journey(package, fixtures, output):
    player_verifier.verify_layout(package)
    metrics = player_verifier.owned_player(package, output,
        ["-researchWorkflowCase", "journey", "-researchWorkflowFixtures", fixtures], 0)
    paths = player_paths(output)
    checks = {}
    for family in ("plant", "controlled"):
        for encoding in ("raw", "gzip"):
            key = f"{family}-{encoding}"
            checks[key] = verify_player_continuation(output, paths[key], fixtures / family, encoding == "gzip")
    checks["edited-forcing"] = verify_player_draft(paths, fixtures)
    checks["management"] = verify_player_management(paths, fixtures)
    jobs = output / "research" / "native-runs"
    require(all((job / "COMMITTED").is_file() and not job.name.endswith(".pending") for job in jobs.iterdir()),
            "Uncommitted player jobs were left behind")
    write(output / "workflow-verdict.json", {"status": "passed", "player": metrics, "checks": checks})
    print(f"Verified the packaged-player workflow in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("catalog", "fixtures"):
        sub = commands.add_parser(command)
        sub.add_argument("--runtime", type=Path, required=True)
        sub.add_argument("--output", type=Path, required=True, help="a new evidence directory")
        if command == "catalog":
            sub.add_argument("--catalog", type=Path, required=True)
    adverse = commands.add_parser("adverse")
    adverse.add_argument("--fixtures", type=Path, required=True)
    adverse.add_argument("--stored-limit", required=True, type=int)
    adverse.add_argument("--decoded-limit", required=True, type=int)
    player = commands.add_parser("player")
    player.add_argument("--package", type=Path, required=True)
    player.add_argument("--fixtures", type=Path, required=True)
    player.add_argument("--output", type=Path, required=True, help="a new evidence directory")
    args = parser.parse_args()
    require(sys.platform == "win32", "the pinned verifier requires Windows")
    ctypes.windll.kernel32.SetErrorMode(0x8003)
    if args.command == "adverse":
        adverse_fixtures(args.fixtures.resolve(), args.stored_limit, args.decoded_limit)
        return
    if args.command == "player":
        player_journey(args.package.resolve(), args.fixtures.resolve(), args.output.resolve())
        return
    output = args.output.resolve()
    output.mkdir(exist_ok=False, parents=True)
    exe = verified_runtime(args.runtime.resolve(), output / "runtime")
    checks = (catalog_checks(exe, args.catalog.resolve(), output) if args.command == "catalog"
              else fixture_checks(exe, output))
    write(output / "verdict.json", {"status": "passed", "native_build_revision": BUILD_REVISION,
                                   "runtime_sha256": RUNTIME_SHA256, **checks})
    print(f"Recorded {len(checks['checks'])} native child results in {output / 'verdict.json'}")


if __name__ == "__main__":
    main()
