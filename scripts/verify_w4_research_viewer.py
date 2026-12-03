"""Read native W4 evidence independently of the managed importer and Unity exporter."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time
import zipfile


LIMIT = 32 * 1024 * 1024
SAMPLE = "examples/research/ctrlplant-ref-d1s1-dat1.csrun.gz"
SAMPLE_SHA256 = "7d9039002eefac21ab993c94992bb8649fc6a9f6b0f3f9b061045b92568731a2"
PACKAGE_MANIFEST = "PACKAGE_SHA256.json"
FLUX = (
    "gross_ch2o_mg",
    "maintenance_requested_ch2o_mg",
    "maintenance_paid_ch2o_mg",
    "maintenance_unpaid_ch2o_mg",
    "total_allocation_ch2o_mg",
)
CONTROLLED_RUNS = {
    "ref-full": "CTRLPLANT-REF-D1S1-depth-1--direct",
    "ref-prefix": "CTRLPLANT-REF-D1S1-depth-1--preflight",
    "lod-full": "CTRLPLANT-LOD-D1S1-depth-1--direct",
    "beer-full": "CTRLPLANT-LOD-D1S0-depth-1--direct",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def payload_of(source):
    return gzip.decompress(source) if source.startswith(b"\x1f\x8b") else source


def require(condition, context):
    if not condition:
        raise ValueError(context)


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_native(path):
    source = path.read_bytes()
    payload = payload_of(source)
    return json.loads(payload), {
        "file_sha256": sha256(source),
        "payload_sha256": sha256(payload),
        "file_bytes": len(source),
        "payload_bytes": len(payload),
    }


def native_frames(run):
    hashes = run.get("daily_hashes")
    frames = []
    for day, snapshot in enumerate(run["snapshots"]):
        diagnostics = run["days"][day - 1] if day else {}
        attached = [organ for organ in snapshot["organs"] if organ["attached"]]
        fruits = [organ for organ in attached if organ["kind"] == "fruit"]
        frames.append({
            "day": day,
            "native_state_hash": bytes(hashes[day]).hex() if hashes is not None else None,
            "plant_age_degree_days": snapshot["plant_age_degree_days"],
            "reserve_ch2o_mg": snapshot["reserve_ch2o_mg"],
            "attached_structural_dm_mg": math.fsum(o["structural_dm_mg"] for o in attached),
            "attached_fruit_structural_dm_mg": math.fsum(o["structural_dm_mg"] for o in fruits),
            "attached_organ_count": len(attached),
            "attached_fruit_count": len(fruits),
            "ripe_fruit_count": sum(o["ripe"] for o in fruits),
            **{name: diagnostics.get(name) for name in FLUX},
            "organs": snapshot["organs"],
            "events": diagnostics.get("events", []),
        })
    return frames


def accepted_archives(evidence):
    manifest = json.loads((evidence / "completed-manifest.json").read_bytes())
    selected = {}
    for name, run_id in CONTROLLED_RUNS.items():
        receipt, = [evidence / "experiment" / path for path in manifest["runs"]
                    if Path(path).parts[1] == run_id]
        record = json.loads(receipt.read_bytes())
        require(record["status"] == "completed" and not record["synthetic"], run_id)
        bundle = record["artifacts"]["bundle"]
        path = evidence / "experiment" / bundle["path"]
        native, hashes = read_native(path)
        for field, measured in (("sha256", "file_sha256"), ("raw_sha256", "payload_sha256"),
                                ("size_bytes", "file_bytes"), ("raw_size_bytes", "payload_bytes")):
            require(bundle[field] == hashes[measured], f"{run_id} {field}")
        require(record["committed_day"] == native["committed_day"], run_id)
        require(record["case_id"] == native["case_id"], run_id)
        require(record["case_sha256"] == native["case_sha256"], run_id)
        selected[name] = {"path": str(path), "receipt": str(receipt), **hashes}
    return selected


def prepare(args):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = accepted_archives(args.evidence.resolve())
    for name, path in (("plant-prefix", args.plant), ("fine-prefix", args.fine)):
        run, identity = read_native(path)
        require(run["committed_day"] < len(run["scenario"]["days"]), str(path))
        inputs[name] = {"path": str(path.resolve()), **identity}

    def generate(name, content, parent):
        path = out / name
        path.write_bytes(content)
        inputs[name] = {"path": str(path), "derived_from": parent,
                        "file_sha256": sha256(content), "file_bytes": len(content)}

    # Decode the manifest archive directly, preserving its exact JSON bytes.
    ref_gzip = Path(inputs["ref-full"]["path"]).read_bytes()
    generate("ref-equivalent.raw", payload_of(ref_gzip), "ref-full")
    plant = json.loads(args.plant.read_bytes())
    del plant["daily_hashes"]
    no_hash = json.dumps(plant, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    generate("plant-no-hashes.raw", no_hash, "plant-prefix")

    prefix_gzip = Path(inputs["ref-prefix"]["path"]).read_bytes()
    prefix_raw = payload_of(prefix_gzip)
    prefix = json.loads(prefix_raw)
    create_negative_cases(generate, prefix_gzip, prefix_raw, prefix)

    write_json(out / "inputs.json", inputs)
    run, _ = read_native(Path(inputs["lod-full"]["path"]))
    frames = native_frames(run)
    expected = {str(day): frames[day] for day in (0, 27, 28, 29, 80)}
    event = expected["28"]["events"][0]
    require(event == {"kind": "thin_fruit", "organ_id": 34,
                      "exported_structural_dm_mg": 14.349531557212245,
                      "exported_reserve_ch2o_mg": 0}, "host thinning oracle")
    write_json(out / "lod-oracle.json", expected)
    print(f"Prepared {len(inputs)} inputs in {out}")


def create_negative_cases(generate, compressed, raw, native):
    def case(name, content):
        generate(name, content, "ref-prefix")

    def mutation(name, edit, numeric_token=None):
        value = json.loads(raw)
        edit(value)
        content = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if numeric_token is not None:
            content = content.replace(b"Infinity", numeric_token)
        case(name, content)

    def inflate_inventory(value):
        for organ in value["snapshots"][0]["organs"][:2]:
            organ["structural_dm_mg"] = 1e308

    case("bad-utf8.raw", raw.replace(b"W4_CONTROLLED", b"W4_\xc0\xafCONTROLLED", 1))
    mutation("bad-numeric.raw", lambda r: r["days"][0].update(gross_ch2o_mg=math.inf), b"1e9999")
    mutation("bad-nan.raw", lambda r: r["days"][0].update(gross_ch2o_mg=math.nan))
    mutation("large-integer.raw", lambda r: r["days"][0].update(gross_ch2o_mg=10**50))
    mutation("oversized-integer.raw", lambda r: r["days"][0].update(gross_ch2o_mg=10**400))
    case("duplicate-property.raw", raw.replace(b'"committed_day": ', b'"committed_day": 0,"committed_day": ', 1))
    case("comment.raw", b"/* invalid JSON */\n" + raw)
    case("trailing-comma.raw", raw.rstrip()[:-1] + b",\n}\n")
    case("unquoted-property.raw", raw.replace(b'"committed_day":', b'committed_day:', 1))
    case("single-quoted-string.raw", raw.replace(b'"cropsim-w4-controlled-run-1"', b"'cropsim-w4-controlled-run-1'", 1))
    case("duplicate-in-skipped-diagnostics.raw", raw.replace(b'"opening_patches": [\n        {',
         b'"opening_patches": [\n        {"acceptance_probe":0,"acceptance_probe":1,', 1))
    case("truncated-json.raw", raw[:-40])
    case("trailing-json.raw", raw + b"{}")
    case("truncated-gzip.gz", compressed[:-8])
    case("corrupt-gzip.gz", compressed[:-8] + bytes(8))
    at_limit = raw + b" " * (LIMIT - len(raw))
    # Swapped extensions also check that the viewer uses magic bytes.
    generate("exact-decoded-limit.raw", gzip.compress(at_limit, mtime=0), "ref-prefix")
    generate("exact-stored-limit.gz", at_limit, "ref-prefix")
    oversized = at_limit + b" "
    case("oversized-source.raw", oversized)
    case("oversized-payload.gz", gzip.compress(oversized, mtime=0))
    mutation("wrong-format.raw", lambda r: r.update(format="cropsim-w4-run-1"))
    mutation("closing-mismatch.raw", lambda r: r["closing_state"].update(reserve_ch2o_mg=1.5))
    mutation("controlled-no-hashes.raw", lambda r: r.pop("daily_hashes"))
    mutation("hash-length.raw", lambda r: r["daily_hashes"].pop())
    mutation("day-length.raw", lambda r: r["days"].pop())
    mutation("identity-mismatch.raw", lambda r: r.update(source_rule="linear-beer-quantum-slope"))
    mutation("duplicate-organ.raw", lambda r: r["snapshots"][0]["organs"][1].update(id=1))
    mutation("aggregate-overflow.raw", inflate_inventory)
    mutation("unstable-parent.raw", lambda r: r["snapshots"][1]["organs"][-1].update(parent_id=2))
    event_day = next(i for i, d in enumerate(native["days"]) if d["events"])
    mutation("orphan-event.raw", lambda r: r["days"][event_day]["events"][0].update(organ_id=99999))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def table_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file, delimiter="\t", quoting=csv.QUOTE_NONE))


def data_rows(header, rows):
    require(len(set(header)) == len(header), f"duplicate TSV headings: {header}")
    return [dict(zip(header, row, strict=True)) for row in rows]


def split_export(path):
    rows = table_rows(path)
    sections = [i for i, row in enumerate(rows) if row[0] == "DAT"]
    require(len(sections) in (1, 2), f"{path}: expected daily or organ and event headings")
    metadata = {}
    for row in rows[:sections[0]]:
        label, key, value = row
        require(key not in metadata.setdefault(label, {}), f"{path}: duplicate {label} {key}")
        metadata[label][key] = value
    tables = [data_rows(rows[start], rows[start + 1:end])
              for start, end in zip(sections, sections[1:] + [len(rows)])]
    return metadata, tables


def compare_cell(value, expected, context):
    if expected is None:
        require(value == "", f"{context}: expected blank, got {value!r}")
    elif isinstance(expected, bool):
        require(value.lower() == str(expected).lower(), f"{context}: {value!r} != {expected}")
    elif isinstance(expected, int):
        require(value == str(expected), f"{context}: {value!r} != {expected}")
    elif isinstance(expected, float):
        number = float(value)
        require(math.isfinite(number) and math.isclose(number, expected, rel_tol=2e-12, abs_tol=2e-10),
                f"{context}: {value!r} != {expected}")
    else:
        require(value == expected, f"{context}: {value!r} != {expected!r}")


def verify_metadata(metadata, run, identity, context, basis="per plant"):
    scenario = run["scenario"]
    implementation = run["implementation"]
    optics = implementation["resolved_parameters"]["optics"]
    for name, value in {
        "format": run["format"], "model_profile": scenario["model_profile"]["id"],
        "profile_version": scenario["model_profile"]["version"], "parameter_set": scenario["parameter_set"],
        "case_id": run.get("case_id"), "declared_case_sha256": run.get("case_sha256"),
        "demand_rule": run.get("demand_rule"), "source_rule": run.get("source_rule"),
        "light_mode": optics["mode"], "subdivision_depth": optics["subdivision_depth"],
        "committed_DAT": run["committed_day"], "forcing_horizon_DAT": len(scenario["days"]),
        "computed_file_sha256": identity["file_sha256"], "computed_payload_sha256": identity["payload_sha256"],
        "declared_base_revision": implementation.get("base_revision"),
        "declared_base_file_sha256": implementation.get("base_file_sha256"),
    }.items():
        compare_cell(metadata[name], value, f"{context}: {name}")
    for name, expected in {
        "declared_build": implementation["build"], "declared_hash_policy": implementation.get("hash_policy"),
        "declared_scenario_provenance_json": scenario["provenance"],
        "declared_resolved_parameters_json": implementation["resolved_parameters"],
        "declared_resolved_source_parameters_json": implementation.get("resolved_source_parameters"),
    }.items():
        observed = json.loads(metadata[name]) if metadata[name] else None
        require(observed == expected, f"{context}: {name} lost native provenance")
    scope = metadata["evidence_scope"].lower()
    require("modeled" in scope and "structural" in scope and ("check" in scope or "display" in scope),
            f"{context}: evidence scope {scope!r}")
    require(basis in metadata["quantity_basis"].lower(), f"{context}: missing {basis} basis")


def expected_columns(run, frame):
    day = frame["day"]
    diagnostics = run["days"][day - 1] if day else {}
    attached = [organ for organ in frame["organs"] if organ["attached"]]

    def organ_stock(*kinds):
        return math.fsum(o["structural_dm_mg"] for o in attached if o["kind"] in kinds)

    return {
        "plant_age_degree_days": frame["plant_age_degree_days"],
        "attached_structure_mgDM": frame["attached_structural_dm_mg"],
        "attached_root_mgDM": organ_stock("root"),
        "attached_stem_mgDM": organ_stock("internode"),
        "attached_leaf_mgDM": organ_stock("leaf", "cotyledon"),
        "attached_truss_support_mgDM": organ_stock("truss_support"),
        "attached_fruit_mgDM": frame["attached_fruit_structural_dm_mg"],
        "attached_fruit_count": frame["attached_fruit_count"],
        "ripe_attached_fruit_count": frame["ripe_fruit_count"],
        "reserve_mgCH2O": frame["reserve_ch2o_mg"],
        "gross_mgCH2O": frame["gross_ch2o_mg"],
        "maintenance_requested_mgCH2O": frame["maintenance_requested_ch2o_mg"],
        "maintenance_paid_mgCH2O": frame["maintenance_paid_ch2o_mg"],
        "maintenance_unpaid_mgCH2O": frame["maintenance_unpaid_ch2o_mg"],
        "allocation_mgCH2O": frame["total_allocation_ch2o_mg"],
        "structural_gain_mgDM": math.fsum(diagnostics["ledger"]["structural_gain"].values()) if day else None,
        "exported_structure_mgDM": math.fsum(e["exported_structural_dm_mg"] for e in frame["events"]) if day else None,
        "exported_reserve_mgCH2O": math.fsum(e["exported_reserve_ch2o_mg"] for e in frame["events"]) if day else None,
    }


def verify_records(path, run, identity, frame):
    metadata, (organs, events) = split_export(path)
    verify_metadata(metadata["run"], run, identity, path, basis="per organ")
    dat, state_hash = frame["day"], frame["native_state_hash"]
    require(len(organs) == len(frame["organs"]) and len(events) == len(frame["events"]), f"{path}: record counts")
    for row, organ in zip(organs, frame["organs"], strict=True):
        expected = {key: organ[key] for key in ("id", "parent_id", "axis_id", "rank", "slot", "kind",
                                                "attached", "ripe", "age_degree_days")}
        expected.update(DAT=dat, declared_state_hash=state_hash, birth_DAT=organ["birth_day"],
                        removal_DAT=organ["removal_day"], attached_structure_mgDM=organ["structural_dm_mg"],
                        exported_structure_mgDM=organ["exported_structural_dm_mg"])
        for key, value in expected.items():
            compare_cell(row[key], value, f"{path}: organ {organ['id']} {key}")
    for index, (row, event) in enumerate(zip(events, frame["events"], strict=True)):
        expected = {"DAT": dat, "organ_id": event["organ_id"], "event_kind": event["kind"],
                    "exported_structure_mgDM": event["exported_structural_dm_mg"],
                    "exported_reserve_mgCH2O": event["exported_reserve_ch2o_mg"]}
        for key, value in expected.items():
            compare_cell(row[key], value, f"{path}: event {index} {key}")
    return {"organs": len(organs), "events": len(events)}


def verify_research(folder, paths, day):
    marker = read_json(folder / "research_selftest.json")
    operands = [read_native(path) for path in paths]
    frames = [native_frames(run)[day] for run, _ in operands]
    expected_end = min(run["committed_day"] for run, _ in operands)
    require(marker["ok"] and marker["displayed_dat"] == day and marker["last_visible_dat"] == expected_end, str(folder))
    adapter = marker["adapter"]
    require(adapter and not any(s in adapter.lower() for s in ("basic", "null", "software", "warp")), f"GPU: {adapter}")
    require(len(marker["exports"]) == len(paths) + 1 and len(marker["runs"]) == len(paths), str(folder))
    exports = [Path(name).resolve() for name in marker["exports"]]
    require(all(path.is_relative_to(folder.resolve()) for path in exports), str(exports))
    metadata, (table,) = split_export(exports[0])
    require(len(table) == 1, f"{exports[0]}: expected one displayed row")
    row, = table
    compare_cell(row["DAT"], day, str(exports[0]))
    columns = []
    records = []
    for slot, ((run, identity), frame) in enumerate(zip(operands, frames, strict=True)):
        label = "AB"[slot]
        reported = marker["runs"][label]
        expect = {"format": run["format"], "committed_dat": run["committed_day"],
                  "state_hash": frame["native_state_hash"], "file_sha256": identity["file_sha256"],
                  "payload_sha256": identity["payload_sha256"]}
        require(reported == expect, f"{folder}: {label} marker mismatch {reported!r}")
        prefix = label + "_" if len(paths) == 2 else ""
        verify_metadata(metadata[label if prefix else "run"], run, identity, exports[0])
        compare_cell(row[prefix + "declared_state_hash"], frame["native_state_hash"], str(exports[0]))
        columns.append(expected_columns(run, frame))
        for key, value in columns[-1].items():
            compare_cell(row[prefix + key], value, f"{folder}: {prefix}{key}")
        records.append(verify_records(exports[slot + 1], run, identity, frame))
    if len(paths) == 2:
        require("B minus A" in metadata["comparison"].values(), f"{folder}: difference orientation")
        left, right = columns
        for key, a in left.items():
            b = right[key]
            compare_cell(row["B_minus_A_" + key], None if a is None or b is None else b - a, f"{folder}: {key} B minus A")
    return {"adapter": adapter, "dat": day, "last_visible_dat": expected_end, "records": records,
            "exports": {p.name: sha256(p.read_bytes()) for p in exports}}


def verify_baseline(folder, reference_path, variant=None, legacy_metrics=None):
    reference = read_json(reference_path)
    marker = read_json(folder / "player_selftest.json")
    metrics = list(csv.DictReader((folder / "metrics.tsv").read_text(encoding="utf-8-sig").splitlines(), delimiter="\t"))
    provenance = read_json(folder / "provenance.json")
    spec = provenance if legacy_metrics else read_json(folder / "run_spec.json")
    require(marker["ok"] and len(metrics) == marker["days"] and int(metrics[-1]["day"]) == marker["last_day"], str(folder))
    require(marker["crop"] == reference["frames"][-1]["crop"] and spec["seed"] == reference["run_spec"]["seed"], str(folder))
    require(spec["variant"] == (variant or reference["run_spec"]["variant"]), str(folder))
    if legacy_metrics:
        require(marker["last_day"] > reference["last_day"], f"{folder}: saved prefix did not resume")
        legacy = csv.DictReader(legacy_metrics.read_text(encoding="utf-8-sig").splitlines(), delimiter="\t")
        hashes = [row["state_hash"].lower() for row in legacy]
    else:
        require(marker["last_day"] == reference["last_day"] and marker["lifecycle"] == reference["frames"][-1]["lifecycle"], str(folder))
        hashes = [bytes(item).hex() for item in reference["daily_hashes"]]
    require(len(hashes) == len(reference["frames"]) == reference["last_day"] + 1 and len(metrics) >= len(hashes), str(folder))
    for day, expected in enumerate(hashes):
        row = metrics[day]
        require(row["day"] == str(day) and row["state_hash"].lower() == expected and row["stage"] == reference["frames"][day]["stage"],
                f"{folder}: legacy baseline parity at day {day}")
    require(marker["hash"].lower() == metrics[-1]["state_hash"].lower(), str(folder))
    require(bool(provenance), f"{folder}: missing baseline provenance")
    with zipfile.ZipFile(folder / "report_en.docx") as document:
        require(document.testzip() is None and "word/document.xml" in document.namelist(), str(folder))
    return {"reference": str(reference_path), "reference_sha256": sha256(reference_path.read_bytes()),
            "matched_daily_hashes": len(hashes), "last_day": marker["last_day"], "final_hash": marker["hash"],
            "adapter": marker["adapter"]}


def payload_identity(package):
    return {path.relative_to(package).as_posix(): {"sha256": file_sha256(path), "size_bytes": path.stat().st_size}
            for path in sorted(package.rglob("*")) if path.is_file() and path.name != PACKAGE_MANIFEST}


def stage_package(args):
    package = args.package.resolve()
    require((package / "CropSim.exe").is_file(), f"No built Windows player at {package}")
    require(not (package / PACKAGE_MANIFEST).exists(), f"Package already staged at {package}")
    sample_path = package / SAMPLE
    require(sample_path.is_relative_to(package) and file_sha256(args.sample) == SAMPLE_SHA256, "Unexpected sample identity")
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    sample_path.write_bytes(args.sample.read_bytes())
    (package / "README.md").write_text(f"""# CropSim Research for Windows x64

1. Run `CropSim.exe` alongside its data directories.
2. Select **Open Research runs** in the sidebar.
3. Paste the absolute path to `{SAMPLE}` from this folder into **Run A** and select **Load run A**.
4. Choose DAT 0 or DAT 1 to inspect the bundled transplant and its first committed day.
5. Select **Back to simulation** to return to the simulator.

Research imports UTF-8 native W4 JSON or gzip. Both the stored file and the decoded JSON can be up to 32 MiB.
The sample is a committed depth-4 controlled prefix from native revision `93eee1d7aa49`.
The viewer displays modeled structural research output and reports display checks.

Windows x64 player built with Unity 6000.3.28f1 and the {args.backend} backend from `{args.source_revision}`.
The file manifest `PACKAGE_SHA256.json` records the SHA-256 and length of each payload file.
""", encoding="utf-8")
    files = payload_identity(package)
    write_json(package / PACKAGE_MANIFEST, {"source_revision": args.source_revision, "backend": args.backend,
                                           "unity": "6000.3.28f1", "files": files})
    print(f"Staged {args.backend} package with {len(files)} verified payload file identities at {package}")


def check_package(directory, data, backend):
    native = "CropSim_Data/Plugins/x86_64/cropsim_native.dll"
    assemblies = ("CropSim_Data/Managed/CropSim.Core.dll", "CropSim_Data/Managed/CropSim.Runtime.dll") if backend == "mono" else (
        "GameAssembly.dll", "CropSim_Data/il2cpp_data/Metadata/global-metadata.dat")
    manifest_path = directory / PACKAGE_MANIFEST
    manifest = read_json(manifest_path)
    identities = payload_identity(directory)
    require(manifest["backend"].lower() == backend and manifest["files"] == identities, f"{directory}: package manifest mismatch")
    require(identities[SAMPLE]["sha256"] == SAMPLE_SHA256 and "README.md" in identities, str(directory))
    artifacts = {name: identities[name]["sha256"] for name in (native, "CropSim.exe", "UnityPlayer.dll", *assemblies, SAMPLE)}
    require(artifacts[native] == "9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a", str(directory))
    original = {p.relative_to(data).as_posix(): sha256(p.read_bytes()) for p in data.rglob("*") if p.is_file()}
    packaged_data = directory / "data"
    copied = {p.relative_to(packaged_data).as_posix(): sha256(p.read_bytes()) for p in packaged_data.rglob("*") if p.is_file()}
    require(len(original) >= 19 and original == copied, f"{directory}: packaged data mismatch")
    return {"path": str(directory), "source_revision": manifest["source_revision"], "artifacts": artifacts, "data": copied,
            "payload_files": len(identities), "manifest_sha256": file_sha256(manifest_path)}


def player_runs(args):
    fixtures = {name: Path(entry["path"]) for name, entry in read_json(args.inputs).items()}
    package = args.package.resolve()
    identity = check_package(package, args.data, args.backend)
    fixtures["packaged-example"] = package / SAMPLE
    out = args.output.resolve()
    if args.recheck:
        require(read_json(out / "package.json") == identity, f"{out}: recorded package identity mismatch")
    else:
        out.mkdir(parents=True, exist_ok=False)
        write_json(out / "package.json", identity)
    exe = package / "CropSim.exe"
    env = {key: value for key, value in os.environ.items() if not key.startswith("CROPSIM_")}
    window = subprocess.STARTUPINFO()
    window.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    window.wShowWindow = subprocess.SW_HIDE
    results = []

    def run(name, flags, expected_exit, verify):
        folder = out / name
        log = folder / "player.log"
        command = [str(exe), "-batchmode", *map(str, flags), "-output", str(folder), "-logFile", str(log)]
        start = time.monotonic()
        result = {"case": name, "command": command, "expected_exit": expected_exit}
        results.append(result)
        try:
            if args.recheck:
                previous = read_json(folder / "result.json")
                require(previous["command"] == command, f"{folder}: recorded launch command mismatch")
                result["exit"] = previous["exit"]
                result["launcher_seconds"] = previous["seconds"]
            else:
                folder.mkdir()
                with (folder / "stdout-stderr.txt").open("wb") as diagnostics:
                    completed = subprocess.run(command, cwd=exe.parent, env=env, startupinfo=window,
                                               creationflags=subprocess.CREATE_NO_WINDOW, stdout=diagnostics,
                                               stderr=subprocess.STDOUT, timeout=180, check=False)
                result["exit"] = completed.returncode
            require(result["exit"] == expected_exit, f"expected exit {expected_exit}, got {result['exit']}; see {log}")
            if expected_exit:
                text = log.read_text(encoding="utf-8-sig")
                require("[CropSim]" in text and not (folder / "research_selftest.json").exists(), str(log))
                if name in ("oversized-source.raw", "oversized-payload.gz"):
                    require("32 MiB" in text and ("decoded" if "payload" in name else "stored") in text.lower(), str(log))
            else:
                result["readback"] = verify(folder)
        except (ValueError, KeyError, OSError, subprocess.TimeoutExpired) as error:
            result["error"] = str(error)
        result["seconds"] = round(time.monotonic() - start, 3)
        if not args.recheck:
            write_json(folder / "result.json", result)
        print(f"{args.backend} {name}: {result.get('error', 'pass')}", flush=True)

    def research(name, operand_a, day, operand_b=None, reject=False):
        paths = [fixtures[operand_a]]
        flags = ["-researchA", paths[0], "-researchDay", day, "-researchExport", "-quitAfterResearch"]
        if operand_b is not None:
            paths.append(fixtures[operand_b])
            flags.extend(("-researchB", paths[-1]))
        run(name, flags, 20 if reject else 0, lambda folder: verify_research(folder, paths, day))

    if args.scope != "baseline":
        for name, left, day, right in (
            ("opening-comparison", "ref-prefix", 0, "lod-full"),
            ("unequal-horizon", "ref-prefix", 27, "lod-full"),
            ("raw-gzip-equivalent", "ref-equivalent.raw", 28, "ref-full"),
            ("lod-before-thinning", "lod-full", 27, None),
            ("lod-thinning", "lod-full", 28, None),
            ("lod-after-thinning", "lod-full", 29, None),
            ("lod-endpoint", "lod-full", 80, None),
            ("plant-prefix", "plant-prefix", 25, None),
            ("plant-missing-optional-hashes", "plant-no-hashes.raw", 0, None),
            ("fine-prefix", "fine-prefix", 1, None),
            ("packaged-example", "packaged-example", 1, None),
            ("beer-source", "beer-full", 28, "lod-full"),
            ("exact-decoded-limit", "exact-decoded-limit.raw", 0, None),
            ("exact-stored-limit", "exact-stored-limit.gz", 0, None),
        ):
            research(name, left, day, right)
        research("incompatible-profiles", "plant-prefix", 0, "ref-prefix", reject=True)
        research("out-of-range-comparison", "ref-prefix", 28, "lod-full", reject=True)
        for name in fixtures:
            if name in ("ref-equivalent.raw", "plant-no-hashes.raw", "exact-decoded-limit.raw", "exact-stored-limit.gz"):
                continue
            if name.endswith((".raw", ".gz")):
                research(name, name, 0, reject=True)

    if args.scope != "research":
        for crop in ("tomato", "potato", "maize"):
            for variant in ("B", "F", "S"):
                name = f"{crop}-{variant}"
                reference = args.baseline_reference / (name + ".json")
                run(name, ["-selftest", "-crop", crop, "-variant", variant], 0,
                    lambda folder: verify_baseline(folder, reference, variant))
        run("legacy-prefix-resume", ["-selftest", "-bundle", args.legacy_prefix], 0,
            lambda folder: verify_baseline(folder, args.legacy_prefix, legacy_metrics=args.legacy_metrics))

    write_json(out / ("readback-summary.json" if args.recheck else "run-summary.json"), results)
    if failures := [case["case"] for case in results if "error" in case]:
        raise SystemExit(f"{args.backend}: {len(failures)} failures: {', '.join(failures)}")
    print(f"{args.backend}: {len(results)} player cases passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    stage = actions.add_parser("prepare", help="stage fixture derivatives and prepare a native oracle")
    for flag in ("evidence", "plant", "fine", "output"):
        stage.add_argument(f"--{flag}", type=Path, required=True)
    packaging = actions.add_parser("package", help="add the accepted example, quick start, and payload manifest to a built player")
    packaging.add_argument("--package", type=Path, required=True)
    packaging.add_argument("--sample", type=Path, required=True)
    packaging.add_argument("--backend", choices=("Mono", "IL2CPP"), required=True)
    packaging.add_argument("--source-revision", required=True)
    players = actions.add_parser("player", help="exercise and independently verify a packaged Windows viewer")
    for flag in ("inputs", "package", "data", "output"):
        players.add_argument(f"--{flag}", type=Path, required=True)
    players.add_argument("--backend", choices=("mono", "il2cpp"), required=True)
    players.add_argument("--baseline-reference", type=Path)
    players.add_argument("--legacy-prefix", type=Path)
    players.add_argument("--legacy-metrics", type=Path)
    players.add_argument("--scope", choices=("all", "research", "baseline"), default="all")
    players.add_argument("--recheck", action="store_true", help="repeat readback against an existing player run ledger")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args)
    elif args.action == "package":
        stage_package(args)
    else:
        if args.scope != "research" and None in (args.baseline_reference, args.legacy_prefix, args.legacy_metrics):
            parser.error("The baseline gate requires --baseline-reference, --legacy-prefix, and --legacy-metrics.")
        player_runs(args)


if __name__ == "__main__":
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetErrorMode(0x8003)
    main()
