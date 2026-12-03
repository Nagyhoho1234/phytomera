#!/usr/bin/env python3
"""Verify an exported production comparison against independent native CLI runs."""

import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

UINT64_MAX = 2**64 - 1
SLOTS = ("A", "B")
PAIR_COLUMNS = (
    "aligned_day", "A_availability", "A_day", "A_stage", "A_state_hash",
    "B_availability", "B_day", "B_stage", "B_state_hash",
)
METRIC_UNITS = {
    "height_m": "(m)", "leaf_area_m2": "(m²)", "biomass_g": "(g)", "fresh_biomass_g": "(g)",
    "dry_biomass_g": "(gDM)", "harvest_g": "(g)", "harvest_dry_g": "(gDM)", "temperature_degC": "(°C)",
}
WORD = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


class VerificationError(ValueError):
    """A production artifact differs from its independent reference."""


def require(condition, message):
    if not condition:
        raise VerificationError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def state_hashes(bundle):
    return [bytes(value).hex() for value in bundle["daily_hashes"]]


def verify_seed(actual, expected, label):
    require(type(actual) is int and 0 <= actual <= UINT64_MAX, f"{label} must be an exact unsigned 64-bit integer")
    require(actual == expected, f"{label} differs from the requested seed")


def local_bundle(directory, relative):
    parts = relative.split("/") if isinstance(relative, str) else []
    require(
        bool(parts) and all(part not in ("", ".", "..") and not any(char in part for char in "\\:\x00") for part in parts),
        f"invalid relative bundle path {relative!r}",
    )
    path = directory.joinpath(*parts).resolve()
    require(path.is_relative_to(directory.resolve()) and path.is_file(), f"missing or external bundle {relative!r}")
    return path


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        header = next(reader, [])
        require(header and len(header) == len(set(header)), f"{path} has missing or repeated column headings")
        rows = []
        for line, cells in enumerate(reader, 2):
            require(len(cells) == len(header), f"{path}:{line} has {len(cells)} cells, expected {len(header)}")
            rows.append(dict(zip(header, cells, strict=True)))
    return header, rows


def check_number(cell, wanted, label, *, relative_tolerance=1e-13, absolute_tolerance=1e-15):
    if wanted is None:
        require(cell == "", f"{label} has a value for an unavailable observation")
        return
    try:
        actual = float(cell)
    except ValueError as error:
        raise VerificationError(f"{label} is not a number") from error
    require(math.isfinite(actual) and math.isclose(actual, wanted, rel_tol=relative_tolerance, abs_tol=absolute_tolerance),
            f"{label} is {cell!r}, expected {wanted!r}")


def numeric_metrics(frame):
    return {key: value for key, value in frame["metrics"].items() if type(value) in (int, float)}


def native_run(executable, source, output, day):
    command = [str(executable), "run", str(source), "--out", str(output), "--hash-every-day"]
    if day is not None:
        command.extend(("--days", str(day)))
    completed = subprocess.run(
        command, cwd=output.parent, timeout=120, capture_output=True, encoding="utf-8",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False,
    )
    require(completed.returncode == 0, f"native CLI failed on {source} ({completed.returncode})\n{completed.stderr}")
    return read_json(output)


def compare_frames(actual, expected, label):
    require(len(actual) == len(expected), f"{label} has a different number of committed frames")
    for day, (left, right) in enumerate(zip(actual, expected, strict=True)):
        require(left == right, f"{label} differs from the native reference on calendar day {day}")


def same_inputs(actual, expected, label):
    # Crop equivalence is checked using the resolved template and its hash. The same
    # source template may be selected under different absolute paths or separators.
    for key in expected.keys() - {"template"}:
        require(key in actual and actual[key] == expected[key], f"{label} differs at /{key}")


def verify_run(directory, executable, source, bundle_entry, day, observation_seed, slot, scratch):
    path = local_bundle(directory, bundle_entry["bundle"])
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(bundle_entry["bundle_sha256"] == digest, f"run {slot} bundle digest does not match the paired manifest")
    saved = read_json(path)
    reference = native_run(executable, source, scratch / f"reference-{slot}.json", day)
    submitted = read_json(source)
    require(bundle_entry["native_input"] == saved["run_spec"], f"run {slot} manifest native_input differs from its bundle")
    same_inputs(saved["run_spec"], reference["run_spec"], f"run {slot} normalized native input")
    same_inputs(bundle_entry["submitted_input"], submitted, f"run {slot} submitted input")
    require(saved["format"] == reference["format"], f"run {slot} native bundle format differs")
    require(saved["resolved_template"] == reference["resolved_template"], f"run {slot} effective template differs")
    require(saved["continuation"] == reference["continuation"], f"run {slot} continuation differs")
    compare_frames(saved["frames"], reference["frames"], f"run {slot} bundled state")
    # A C ABI bundle can lack daily hashes. Compute them via the native codec in
    # the relocated export directory, using the embedded plant and parameters.
    moved = native_run(executable, path, scratch / f"relocated-{slot}.json", reference["last_day"])
    expected_hashes = state_hashes(reference)
    require(state_hashes(moved) == expected_hashes, f"run {slot} relocated bundle changed state hashes")
    if "daily_hashes" in saved:
        require(state_hashes(saved) == expected_hashes, f"run {slot} bundled state hashes differ")
    resolved = reference["manifest"]["resolved_inputs"]
    for name in ("resolved_inputs", "template_hash", "used_parameters"):
        require(saved["manifest"][name] == reference["manifest"][name], f"run {slot} native manifest differs at {name}")
    verify_seed(saved["run_spec"]["seed"], submitted["seed"], f"run {slot} native biological seed")
    verify_seed(bundle_entry["biological_seed"], submitted["seed"], f"run {slot} paired biological seed")
    verify_seed(bundle_entry["submitted_input"]["seed"], submitted["seed"], f"run {slot} submitted biological seed")
    verify_seed(bundle_entry["native_input"]["seed"], submitted["seed"], f"run {slot} recorded native biological seed")
    verify_seed(bundle_entry["resolved_inputs"]["biological_seed"], submitted["seed"], f"run {slot} resolved biological seed")
    verify_seed(bundle_entry["observation_seed"], observation_seed, f"run {slot} observation seed")
    final = reference["frames"][-1]
    life = final["lifecycle"]
    expected = {
        "crop": final["crop"], "variant": final["variant"], "resolved_inputs": resolved,
        "template_hash": reference["manifest"]["template_hash"], "requested_day": day,
        "last_day": reference["last_day"], "last_state_hash": expected_hashes[-1],
        "terminal": life["terminal"], "stop_reason": life["stop_reason"], "emergence_day": life["actual_emergence_day"],
    }
    for key, value in expected.items():
        require(bundle_entry[key] == value, f"run {slot} manifest differs at {key}")
    require(saved["last_day"] == expected["last_day"], f"run {slot} bundled last_day differs")
    return reference, expected_hashes


def metric_columns(header, expected_keys):
    fields = header[len(PAIR_COLUMNS):]
    require(len(fields) == 3 * len(expected_keys), "paired TSV differs from the native numeric metric set")
    columns = {}
    for start in range(0, len(fields), 3):
        names = fields[start:start + 3]
        key, _, label = names[0].partition(" ")
        require(key in expected_keys and key not in columns, f"unexpected paired metric {key!r}")
        require(label.endswith(" A"), f"missing A metric column for {key}")
        heading = names[0][:-2]
        require(names == [heading + " A", heading + " B", heading + " B-A"], f"incorrect metric triplet for {key}")
        if key in METRIC_UNITS:
            require(heading.endswith(METRIC_UNITS[key]), f"paired metric {key} has incorrect units")
        columns[key] = names
    return columns


def verify_aligned_tsv(path, alignment, references, hashes):
    header, rows = read_tsv(path)
    require(tuple(header[:len(PAIR_COLUMNS)]) == PAIR_COLUMNS, "paired TSV identity columns have changed")
    metrics = {key for bundle in references.values() for frame in bundle["frames"] for key in numeric_metrics(frame)}
    columns = metric_columns(header, metrics)
    offsets = {slot: 0 if alignment == "chronological" else references[slot]["frames"][-1]["lifecycle"]["actual_emergence_day"]
               for slot in SLOTS}
    require(all(offset is not None for offset in offsets.values()), "emergence alignment needs both observed emergence days")
    days = sorted({frame["day"] - offsets[slot] for slot in SLOTS for frame in references[slot]["frames"]})
    require([int(row["aligned_day"]) for row in rows] == days, "paired TSV differs from the exact aligned day union")
    paired = {key: [] for key in metrics}
    unavailable = dict.fromkeys(SLOTS, 0)
    for axis, row in zip(days, rows, strict=True):
        measurements = {}
        for slot in SLOTS:
            day = axis + offsets[slot]
            frames = references[slot]["frames"]
            if 0 <= day < len(frames):
                measurement = numeric_metrics(frames[day])
                state = ("available", str(day), frames[day]["stage"], hashes[slot][day])
            else:
                unavailable[slot] += 1
                measurement = {}
                state = ("unavailable", "", "", "")
            measured = tuple(row[f"{slot}_{name}"] for name in ("availability", "day", "stage", "state_hash"))
            require(measured == state, f"paired TSV day {axis} run {slot} identity differs")
            measurements[slot] = measurement
        for key, (field_a, field_b, field_delta) in columns.items():
            a, b = (measurements[slot].get(key) for slot in SLOTS)
            delta = b - a if a is not None and b is not None else None
            for name, value in ((field_a, a), (field_b, b), (field_delta, delta)):
                check_number(row[name], value, f"paired TSV day {axis} {name}")
            if delta is not None:
                paired[key].append((axis, delta))
    return days, unavailable, paired


def word_content(path):
    with ZipFile(path) as archive:
        require(archive.testzip() is None, f"{path} has an unreadable DOCX part")
        for part in ("[Content_Types].xml", "_rels/.rels"):
            ET.fromstring(archive.read(part))
        document = ET.fromstring(archive.read("word/document.xml"))
    body = document.find("w:body", WORD)
    require(body is not None, f"{path} has no Word document body")
    text = "\n".join(node.text or "" for node in body.findall(".//w:t", WORD))
    tables = [
        [["".join(t.text or "" for t in cell.findall(".//w:t", WORD)) for cell in row.findall("w:tc", WORD)]
         for row in table.findall("w:tr", WORD)]
        for table in body.findall("w:tbl", WORD)
    ]
    return text, tables


def verify_scan(path, reference, hashes, observation_seed, slot):
    scan = read_json(path)
    verify_seed(scan["biological_seed"], reference["run_spec"]["seed"], f"run {slot} scan biological seed")
    verify_seed(scan["observation_seed"], observation_seed, f"run {slot} scan observation seed")
    verify_seed(scan["effective_observation_seed"], observation_seed, f"run {slot} effective native observation seed")
    require(scan["observation_seed_source"] == "explicit", f"run {slot} scan did not confirm an explicit observation seed")
    day = scan["day"]
    require(type(day) is int and 0 <= day < len(hashes) and path.stem == f"scan_day_{day}",
            f"run {slot} scan day falls outside its committed run")
    require(scan["state_hash"] == hashes[day], f"run {slot} scan state hash differs from its committed day")

    ply = path.with_suffix(".ply").read_text(encoding="ascii").splitlines()
    require(ply[:2] == ["ply", "format ascii 1.0"] and "end_header" in ply, f"run {slot} scan PLY header is unreadable")
    end = ply.index("end_header")
    properties = [line.split()[-1] for line in ply[:end] if line.startswith("property ")]
    require(properties == ["x", "y", "z", "intensity", "organ_id", "organ_class", "day"],
            f"run {slot} scan PLY properties are incorrect")
    points = [line.split() for line in ply[end + 1:]]
    require(f"element vertex {len(points)}" in ply[:end] and scan["point_count"] == len(points),
            f"run {slot} scan point count differs from the exported vertices")
    live = {organ["id"] for organ in reference["frames"][day]["organs"] if not (organ["removed"] or organ["harvested"])}
    plant_returns = 0
    for point in points:
        require(len(point) == len(properties) and int(point[-1]) == day, f"run {slot} scan point has an incorrect day")
        organ_id = int(point[4])
        if organ_id:
            require(organ_id in live, f"run {slot} scan returned a point for an absent organ {organ_id}")
            plant_returns += 1
    require(plant_returns == scan["plant_returns"] and plant_returns > 0,
            f"run {slot} scan has an incorrect or empty plant return count")


def verify_run_report(directory, reference, hashes, observation_seed, require_scan, slot):
    header, rows = read_tsv(directory / "metrics.tsv")
    frames = reference["frames"]
    observed_keys = {key for frame in frames for key in numeric_metrics(frame)}
    require(header[:3] == ["day", "stage", "state_hash"] and set(header[3:]) == observed_keys,
            f"run {slot} TSV disagrees with native metric columns")
    require(len(rows) == len(frames), f"run {slot} TSV is missing committed days")
    for frame, digest, row in zip(frames, hashes, rows, strict=True):
        day = frame["day"]
        require((row["day"], row["stage"], row["state_hash"]) == (str(day), frame["stage"], digest),
                f"run {slot} TSV day {day} identity differs")
        values = numeric_metrics(frame)
        for key in observed_keys:
            check_number(row[key], values.get(key), f"run {slot} TSV day {day} {key}")
    reported = read_json(directory / "provenance.json")
    for key in ("resolved_inputs", "template_hash", "used_parameters"):
        require(reported[key] == reference["manifest"][key], f"run {slot} provenance differs at {key}")
    text, tables = word_content(directory / "report_en.docx")
    require("Simulation report" in text and "not observations" in text and str(reference["run_spec"]["seed"]) in text,
            f"run {slot} DOCX omitted its title, exact seed or evidence classification")
    require("gDM" in text and ("(g)" in text or "grams of fresh mass" in text),
            f"run {slot} report needs distinct fresh and dry units")
    require(len(tables) >= 2 and len(tables[-1]) == len(frames) + 1,
            f"run {slot} DOCX daily table is not readable for every day")
    require([row[0] for row in tables[-1][1:]] == [str(frame["day"]) for frame in frames],
            f"run {slot} DOCX daily calendar differs")
    report_metrics = {row[0]: row for row in tables[0][1:]}
    for key, label in (("dry_biomass_g", "Dry biomass (gDM)"), ("harvest_g", "Fresh harvest (g)")):
        row = report_metrics.get(label, report_metrics.get(key.replace("_", " ")))
        require(row is not None, f"run {slot} DOCX omitted {label}")
        values = [frame["metrics"][key] for frame in frames]
        count, minimum, maximum, mean, last = row[1:]
        require(int(count) == len(values), f"run {slot} DOCX count differs for {label}")
        for cell, wanted in zip((minimum, maximum, mean, last), (min(values), max(values), math.fsum(values) / len(values), values[-1]), strict=True):
            check_number(cell, wanted, f"run {slot} DOCX {label}", relative_tolerance=6e-6, absolute_tolerance=1e-10)

    scans = sorted(directory.glob("scan_day_*.json"))
    if require_scan:
        require(scans, f"run {slot} has no exported scan")
    for path in scans:
        verify_scan(path, reference, hashes, observation_seed, slot)
    return len(scans)


def verify_pair_report(path, alignment, references, hashes, paired):
    text, tables = word_content(path)
    alignment_label = "Days since emergence" if alignment == "emergence" else "Calendar day from initialization"
    require(all(fragment in text for fragment in ("Paired simulation report", "not observations", "B − A", alignment_label)),
            "paired DOCX omitted its title, evidence classification, alignment or difference direction")
    require(all(unit in text for unit in ("(m²)", "(gDM)", "(g)", "(°C)")), "paired DOCX has missing metric units")
    require(len(tables) >= 2, "paired DOCX is missing its identity or overlap table")
    identity = {cells[0]: cells[1:] for cells in tables[0][1:]}
    require(identity["Biological seed"] == [str(references[slot]["run_spec"]["seed"]) for slot in SLOTS],
            "paired DOCX has incorrect biological seeds")
    require(identity["Final state hash"] == [hashes[slot][-1] for slot in SLOTS], "paired DOCX has incorrect final hashes")
    for column, slot in enumerate(SLOTS):
        run = references[slot]
        final = run["frames"][-1]
        lifecycle = final["lifecycle"]
        resolved = run["manifest"]["resolved_inputs"]
        require(all(fragment in identity["Crop and model"][column]
                    for fragment in (final["crop"], resolved["paramset"], resolved["model_profile"]["id"])),
                f"paired DOCX run {slot} has incorrect crop or model identity")
        stop = lifecycle["stop_reason"].replace("_", " ") if lifecycle["terminal"] else "partial run"
        require(identity["Last committed day and stop"][column].startswith(f"Day {run['last_day']} · {stop}"),
                f"paired DOCX run {slot} has incorrect endpoint")
        emergence = lifecycle["actual_emergence_day"]
        require(identity["Emergence day"][column] == (str(emergence) if emergence is not None else "Unavailable"),
                f"paired DOCX run {slot} has incorrect emergence day")
    summaries = {cells[0]: cells[1:] for cells in tables[1][1:]}
    for key, name in {"height_m": "Height (m)", "dry_biomass_g": "Dry biomass (gDM)", "harvest_g": "Fresh harvest (g)"}.items():
        values = paired[key]
        require(bool(values), f"pair does not exercise overlapping {name}")
        count, mean, last_day, last_delta = summaries[name]
        require(int(count) == len(values) and int(last_day) == values[-1][0], f"paired DOCX {name} has incorrect overlap")
        check_number(mean, math.fsum(value for _, value in values) / len(values), f"paired DOCX mean {name}",
                     relative_tolerance=6e-7, absolute_tolerance=1e-10)
        check_number(last_delta, values[-1][1], f"paired DOCX final {name}",
                     relative_tolerance=6e-7, absolute_tolerance=1e-10)
    inputs = [references[slot]["run_spec"] for slot in SLOTS]
    for key in ("temperature", "par_mj_m2_day", "water_stress", "nitrogen_stress"):
        a, b = (item["environment"].get(key) for item in inputs)
        if a != b:
            pointer = f"/prescribed_forcing_levels/{key}"
            differences = [row for table in tables[2:] for row in table if row[0] == pointer]
            require(len(differences) == 1, f"paired DOCX omitted the input difference {pointer}")
            require([json.loads(cell) for cell in differences[0][1:]] == [a, b],
                    f"paired DOCX changed A/B input difference {pointer}")


def verify_completion(record, manifest, directory, require_scans):
    require(record["ok"] is True and record["alignment"] == manifest["alignment"], "player did not complete the requested comparison")
    for key, path in (("manifest", "comparison/comparison.json"), ("aligned_metrics", "comparison/comparison.tsv"),
                      ("report", "comparison/comparison.docx")):
        require(record[key] == path, f"player completion record differs at {key}")
    for slot in SLOTS:
        completed, stored = record["runs"][slot], manifest["runs"][slot]
        for key in ("last_day", "last_state_hash", "terminal", "stop_reason", "requested_day"):
            require(completed[key] == stored[key], f"player completion run {slot} differs at {key}")
        verify_seed(completed["biological_seed"], stored["biological_seed"], f"player completion run {slot} biological seed")
        require(completed["report"] == f"{slot}/report_en.docx" and completed["metrics"] == f"{slot}/metrics.tsv",
                f"player completion run {slot} report paths differ")
        if require_scans:
            expected = {f"{slot}/{file.name}" for file in (directory / slot).glob("scan_day_*.json")}
            require(completed["scan"] in expected, f"player completion run {slot} scan path differs")
            verify_seed(completed["effective_observation_seed"], stored["observation_seed"],
                        f"player completion run {slot} observation seed")


def verify_comparison(args):
    pair_dir = args.artifacts / "comparison"
    completion = read_json(args.artifacts / "comparison_selftest.json")
    with tempfile.TemporaryDirectory(prefix="cropsim-comparison-acceptance-") as work:
        scratch = Path(work)
        copy = scratch / "before relocation"
        shutil.copytree(pair_dir, copy)
        moved = scratch / "relocated pair #1"
        copy.rename(moved)
        manifest = read_json(moved / "comparison.json")
        require(manifest["format"] == "cropsim-comparison-1", "unknown production comparison format")
        require(manifest["alignment"] == args.alignment, "manifest alignment differs from the requested export")
        require(set(manifest["runs"]) == set(SLOTS), "paired manifest must contain exactly runs A and B")
        verify_completion(completion, manifest, args.artifacts, args.require_scans)
        references, hashes, scans = {}, {}, {}
        for slot in SLOTS:
            code = slot.lower()
            source, day, seed = (getattr(args, f"{key}_{code}") for key in ("spec", "day", "observation_seed"))
            reference, digests = verify_run(moved, args.native, source, manifest["runs"][slot], day, seed, slot, scratch)
            references[slot], hashes[slot] = reference, digests
            provenance = read_json(moved / f"provenance-{slot}.json")
            for key in ("resolved_inputs", "template_hash", "used_parameters"):
                require(provenance[key] == reference["manifest"][key], f"run {slot} paired provenance differs at {key}")
            scans[slot] = verify_run_report(args.artifacts / slot, reference, digests, seed, args.require_scans, slot)
        days, unavailable, paired = verify_aligned_tsv(moved / "comparison.tsv", args.alignment, references, hashes)
        verify_pair_report(moved / "comparison.docx", args.alignment, references, hashes, paired)
    return {
        "verified": True, "format": manifest["format"], "alignment": args.alignment, "relocated": True,
        "aligned_rows": len(days), "unavailable_rows": unavailable,
        "runs": {
            slot: {key: manifest["runs"][slot][key] for key in (
                "last_day", "last_state_hash", "requested_day", "emergence_day", "terminal", "stop_reason",
                "biological_seed", "observation_seed",
            )} | {"verified_hashes": len(hashes[slot]), "scans": scans[slot]}
            for slot in SLOTS
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--artifacts", required=True, type=Path, help="production player output directory")
    parser.add_argument("--alignment", required=True, choices=("chronological", "emergence"))
    parser.add_argument("--require-scans", action="store_true")
    parser.add_argument("--evidence-out", type=Path, help="write the machine-readable result to this path")
    for slot in ("a", "b"):
        parser.add_argument(f"--spec-{slot}", required=True, type=Path)
        parser.add_argument(f"--day-{slot}", type=int, help="omit for the scenario's own endpoint")
        parser.add_argument(f"--observation-seed-{slot}", required=True, type=int)
    args = parser.parse_args(argv)
    for key in ("native", "artifacts", "spec_a", "spec_b"):
        setattr(args, key, getattr(args, key).resolve())
    try:
        evidence = verify_comparison(args)
    except (OSError, ValueError, TypeError, KeyError, IndexError, ET.ParseError, BadZipFile, subprocess.SubprocessError) as error:
        evidence = {"verified": False, "error": str(error)}
        print(f"comparison verification failed: {error}", file=sys.stderr)
    report = json.dumps(evidence, indent=2) + "\n"
    print(report, end="")
    if args.evidence_out:
        args.evidence_out.write_text(report, encoding="utf-8")
    return 0 if evidence["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
