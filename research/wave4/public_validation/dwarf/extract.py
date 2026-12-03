"""Extract the pinned 4TU dwarf files and write source-only diagnostics."""

import argparse
import csv
import hashlib
import io
import json
import subprocess
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
EXAMPLES = ROOT / "examples/research/public_validation/dwarf"
ARCHIVE = "Data_dwarftomato.7z"
MONTHS = {name: month for month, names in enumerate((
    ("jan",), ("feb",), ("mar", "mrt"), ("apr",), ("may", "mei"), ("jun",),
    ("jul",), ("aug",), ("sep",), ("oct",), ("nov",), ("dec",),
), 1) for name in names}
CROP_TISSUES = ("DW leaves (g)", "DW stem (g)", "DW flowers (g)",
                "DW green Fruits (g)", "DW  ripen fruits (g)")
TOTAL_DW = "DW Whole plants calc (g)"
LEAF_AREA = "Leaf Area measured (cm\N{SUPERSCRIPT TWO}/plant)"
CLIMATE_FIELDS = ("Tair (oC)", "RHair (%)", "CO2air (ppm)", "Rad_in (W/m2)")
DRY_YIELD = "Cumulative dry fruit yield (kg/m2)"
FRESH_YIELD = "Fresh fruit yield (kg/m2)"
DRY_MATTER = "Fruit DM content (%)"
TREATMENTS = {
    "1": (2022, 1, 17.5, 348, 14), "1a": (2022, 1, 35.1, 697, 14),
    "2": (2022, 2, 17.5, 348, 14), "2a": (2022, 2, 35.1, 697, 14),
    "3": (2021, 1, 17.5, 348, 14), "3a": (2021, 1, 35.1, 697, 14),
    "4": (2021, 2, 17.5, 488, 10),
}
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)


def checked(data, expected, label):
    if len(data) != expected["size_bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise ValueError(f"Pinned bytes changed: {label}")
    return data


def source_members(source_dir, manifest, archive_tool):
    archive = None
    for name, identity in manifest["retained_files"].items():
        data = checked((source_dir / name).read_bytes(), identity, name)
        if name == ARCHIVE:
            archive = data
    # Keep one verified byte snapshot for both listing and extraction, even if the input moves.
    with tempfile.TemporaryDirectory(prefix="w4-dwarf-") as temp:
        work = Path(temp)
        (work / ARCHIVE).write_bytes(archive)
        listing = subprocess.run([archive_tool, "-tf", ARCHIVE], cwd=work,
                                 check=True, capture_output=True).stdout.decode("ascii").splitlines()
        files = [name for name in listing if not name.endswith("/")]
        if len(files) != len(set(files)) or set(files) != manifest["members"].keys():
            raise ValueError("4TU archive file listing differs from the frozen source manifest")
        for name, identity in manifest["members"].items():
            data = subprocess.run([archive_tool, "-xOf", ARCHIVE, name], cwd=work,
                                  check=True, capture_output=True).stdout
            yield name, identity, checked(data, identity, name)


def csv_rows(name, spec, data):
    header = spec["raw_header"]
    labels = [label for label in header if label]
    if len(set(labels)) != len(labels):
        raise ValueError(f"Duplicate named header: {name}")
    blanks = 0
    headers = []
    rows = []
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), delimiter=";", strict=True)
    for fields in reader:
        line = reader.line_num
        if not any(fields):
            blanks += 1
        elif fields == header:
            headers.append(line)
        else:
            if len(fields) != len(header) or any(value for label, value in zip(header, fields) if not label):
                raise ValueError(f"Unexpected field layout: {name}:{line}")
            rows.append({"source_line": line, "raw": {label: cell for label, cell in zip(header, fields) if label}})
    if (blanks, headers, len(rows)) != (spec["blank_rows"], spec["header_row_lines"], spec["expected_data_rows"]):
        raise ValueError(f"Unexpected row structure: {name}")
    return rows


def source_date(value, trial_year):
    parts = value.lower().split("-")
    if len(parts[0]) == 4:
        year, month, day = map(int, parts)
    else:
        day = int(parts[0])
        month = int(parts[1]) if parts[1].isdigit() else MONTHS[parts[1]]
        year = int(parts[2]) if len(parts) == 3 else trial_year
        if year < 100:
            year += 2000
    if year != trial_year:
        raise ValueError(f"Source date {value} conflicts with trial year {trial_year}")
    return date(year, month, day)


def number(value):
    if value in ("", "NA"):
        return None
    parsed = Decimal(value)
    if not parsed.is_finite():
        raise ValueError(f"Non-finite source number: {value}")
    return parsed


def fraction(value):
    if value.endswith("%"):
        return number(value[:-1]) / 100
    return number(value)


def normalize(name, kind, rows):
    folder = name.split("/", 1)[0]
    trial, color = folder.removeprefix("Dataset").split("_")
    year, chamber, dli, ppfd, photoperiod = TREATMENTS[trial]
    cultivar = {"Orange": "F13469B", "Red": "F12414"}[color]
    source_role = "calibration_adaptation" if dli == 17.5 else "validation"
    trial_meta = {"folder": folder, "trial": trial, "cultivar": cultivar, "year": year,
                  "chamber_year": f"{year}-chamber-{chamber}", "source_model_role": source_role,
                  "nominal_dli_mol_m2_d": dli, "nominal_ppfd_umol_m2_s": ppfd,
                  "nominal_photoperiod_h": photoperiod}
    for row in rows:
        raw = row["raw"]
        row["source"] = name
        row.update(trial_meta)
        if kind == "climate":
            day, hour = raw["Datetime "].split()
            at = datetime.combine(source_date(day, year), time.fromisoformat(hour.zfill(5)))
            row["timestamp_naive"] = at.isoformat(timespec="minutes")
        else:
            row["date"] = source_date(raw["Date"], year).isoformat()
            if kind == "crop":
                if raw["Cultivar "] != cultivar:
                    raise ValueError(f"Crop cultivar outside expected folder: {name}:{row['source_line']}")
                row["days_after_sowing_as_reported"] = int(raw["DAS"])
                row["stage"] = raw["Stage "].strip()
                row["source_sample_number"] = int(raw["Sample n. "])
                row["sampling_cohort"] = f"{folder}/{row['date']}/{row['stage']}"
                row["endpoint_role"] = "initialization_only" if row["stage"] == "I" else source_role
            else:
                if raw["Cultivar"] != cultivar or raw["Dataset ref number"] != trial:
                    raise ValueError(f"Production identity outside expected folder: {name}:{row['source_line']}")
                value = fraction(raw[DRY_MATTER])
                if value is not None and not 0 <= value <= 1:
                    raise ValueError(f"Fruit dry-matter fraction out of range: {name}:{row['source_line']}")
                row["fruit_dm_fraction"] = str(value) if value is not None else None
    return trial_meta


def locator(row):
    return f"{row['source']}:{row['source_line']}"


def seedling_groups(crop):
    grouped = defaultdict(list)
    numeric_signatures = set()
    for row in crop:
        if row["stage"] != "I":
            continue
        raw = row["raw"]
        # Compare recorded sample fields independently of folder-specific environment/exposure fields.
        observations = tuple((label, raw[label]) for label in raw if label not in (
            "Date", "DAS", "Stage ", "Cultivar ", "Plant density (p/m2)", "Avg 24h_Tair (C)",
            "PPFD (\N{MICRO SIGN}mol/m2 s)", "Photoperiod (h)", "Cum PAR (mol/plant)", "Sample n. ",
        ))
        key = (row["date"], row["days_after_sowing_as_reported"], row["cultivar"],
               row["source_sample_number"], observations)
        grouped[key].append(row)
        numeric_signatures.add((*key[:-1], tuple((label, number(value)) for label, value in observations)))
    results = []
    for members in grouped.values():
        first = members[0]
        group_id = f"seedling/{locator(first)}"
        for row in members:
            row["seedling_exact_match_group"] = group_id
        results.append({"id": group_id, "date": first["date"], "cultivar": first["cultivar"],
                        "rows": [locator(row) for row in members],
                        "source_roles": sorted({row["source_model_role"] for row in members})})
    return results, len(numeric_signatures)


def climate_values(raw):
    radiation_label = "Rad_in (W/m2)" if "Rad_in (W/m2)" in raw else "Rad in (W/m2)"
    return tuple(number(raw[label]) for label in (*CLIMATE_FIELDS[:3], radiation_label))


def climate_coverage(climate):
    by_hour = defaultdict(list)
    for row in climate:
        by_hour[datetime.fromisoformat(row["timestamp_naive"])].append(climate_values(row["raw"]))
    first, last = min(by_hour), max(by_hour)
    gaps = []
    complete_temp_days, complete_all_days = set(), set()
    missing_fields = Counter()
    daily = []
    for offset in range((last.date() - first.date()).days + 1):
        day = first.date() + DAY * offset
        midnight = datetime.combine(day, time())
        hours = [by_hour.get(midnight + HOUR * hour, []) for hour in range(24)]
        present = [group[0] for group in hours if len(group) == 1]
        for hour, group in enumerate(hours):
            at = midnight + HOUR * hour
            if not group and first <= at <= last:
                gaps.append(at.isoformat(timespec="minutes"))
            for record in group:
                missing_fields.update(label for label, value in zip(CLIMATE_FIELDS, record) if value is None)
        temperatures = [values[0] for values in present if values[0] is not None]
        mean = None
        if len(temperatures) == 24:
            complete_temp_days.add(day)
            mean = sum(temperatures) / 24
        all_fields = len(present) == 24 and all(value is not None for record in present for value in record)
        if all_fields:
            complete_all_days.add(day)
        daily.append({"date": day.isoformat(), "unique_hour_rows": len(present),
                      "temperature_hours": len(temperatures),
                      "mean_temperature_c": str(mean) if mean is not None else None,
                      "has_all_four_hourly_fields": all_fields})
    summary = {"first": first.isoformat(timespec="minutes"), "last": last.isoformat(timespec="minutes"),
               "rows": len(climate), "unique_timestamps": len(by_hour), "missing_hours_in_span": gaps,
               "missing_fields": dict(sorted(missing_fields.items())),
               "duplicate_timestamps": [at.isoformat(timespec="minutes") for at, group in sorted(by_hour.items())
                                        if len(group) > 1],
               "complete_temperature_days": len(complete_temp_days), "complete_all_field_days": len(complete_all_days)}
    return summary, daily, complete_temp_days, complete_all_days, first, last


def date_audit(row, transplant, complete_temp, complete_all, first, last):
    day = date.fromisoformat(row["date"])
    dat = (day - transplant).days
    # Source timestamps declare no measurement time. The flags distinguish inclusion of the sample
    # day from the complete preceding days; they neither impute missing hours nor choose a clock.
    path = {transplant + DAY * i for i in range(dat)}
    return {"dat_from_stage_i_calendar": dat, "date_inside_timestamp_span": first.date() <= day <= last.date(),
            "temperature_complete_preceding": path <= complete_temp,
            "temperature_complete_including_date": path | {day} <= complete_temp,
            "all_fields_complete_preceding": path <= complete_all,
            "all_fields_complete_including_date": path | {day} <= complete_all}


def crop_audit(crop):
    details = []
    count = 0
    negative = []
    fruit_classes = {"csv_header": [], "readme_swapped": []}
    for row in crop:
        raw = row["raw"]
        values = {label: number(raw[label]) for label in (*CROP_TISSUES, TOTAL_DW)}
        negative.extend({"row": locator(row), "column": label, "value_g": str(value)}
                        for label, value in values.items() if value is not None and value < 0)
        for hypothesis, dry_labels in (("csv_header", CROP_TISSUES[3:]), ("readme_swapped", CROP_TISSUES[:2:-1])):
            for fresh_label, dry_label in zip(("FW green Fruits (g)", "FW ripen Fruits (g)"), dry_labels):
                fresh, dry = number(raw[fresh_label]), values[dry_label]
                if fresh is not None and dry is not None and dry > fresh:
                    fruit_classes[hypothesis].append({"row": locator(row), "fresh_column": fresh_label,
                                                      "dry_column": dry_label, "fresh_g": str(fresh), "dry_g": str(dry)})
        if any(value is None for value in values.values()):
            continue
        count += 1
        total = sum(values[label] for label in CROP_TISSUES)
        delta = values[TOTAL_DW] - total
        if abs(delta) > Decimal("0.6"):
            details.append({"row": locator(row), "date": row["date"], "stage": row["stage"],
                            "published_g": str(values[TOTAL_DW]), "component_sum_g": str(total),
                            "published_minus_components_g": str(delta)})
    return {"complete_five_component_and_total_rows": count, "differences_over_0_6_g": details,
            "negative_dry_cells": negative, "fruit_dry_above_paired_fresh_by_label_hypothesis": fruit_classes}


def production_audit(production):
    alerts = []
    previous = None
    previous_row = None
    for row in production:
        value = number(row["raw"][DRY_YIELD])
        if previous is not None and value is not None and value < previous:
            alerts.append({"previous_row": locator(previous_row), "row": locator(row),
                           "previous_kg_m2": str(previous), "published_kg_m2": str(value),
                           "change_kg_m2": str(value - previous)})
        if value is not None:
            previous, previous_row = value, row
    date_counts = Counter(row["date"] for row in production)
    return {"cumulative_dry_declines": alerts,
            "positive_count_zero_fresh_yield": [locator(row) for row in production
                                                if number(row["raw"][FRESH_YIELD]) == 0 and
                                                (number(row["raw"]["Number of fruits (#/m2)"]) or 0) > 0],
            "duplicate_dates": {day: count for day, count in sorted(date_counts.items()) if count > 1},
            "dm_source_encodings": dict(sorted(Counter(
                "percent_literal" if row["raw"][DRY_MATTER].endswith("%") else
                "missing" if row["fruit_dm_fraction"] is None else "bare_fraction"
                for row in production).items()))}


def extract(source_dir, manifest, archive_tool):
    tables = defaultdict(lambda: defaultdict(list))
    trials = {}
    climate_copies = defaultdict(list)
    for name, spec, data in source_members(source_dir, manifest, archive_tool):
        kind = spec["kind"]
        rows = csv_rows(name, spec, data)
        metadata = normalize(name, kind, rows)
        for row in rows:
            row["archive_sha256"] = manifest["retained_files"][ARCHIVE]["sha256"]
            row["member_sha256"] = spec["sha256"]
        folder = metadata["folder"]
        trials[folder] = metadata
        if tables[folder][kind]:
            raise ValueError(f"Multiple {kind} tables for {folder}")
        tables[folder][kind].extend(rows)
        if kind == "climate":
            climate_copies[spec["sha256"]].append(name)

    all_crop = [row for folder in tables.values() for row in folder["crop"]]
    seed_groups, numeric_seed_count = seedling_groups(all_crop)
    audit = {"schema_version": 1, "dataset_doi": manifest["dataset_doi"],
             "counts": {"csv_members": len(manifest["members"]), "cultivar_trial_series": len(tables),
                        "unique_climate_bytes": len(climate_copies), "crop_rows": len(all_crop),
                        "seedling_rows": sum(len(group["rows"]) for group in seed_groups),
                        "seedling_exact_groups": len(seed_groups),
                        "seedling_numeric_groups": numeric_seed_count,
                        "post_seedling_rows": sum(row["stage"] != "I" for row in all_crop),
                        "post_seedling_cohorts": len({row["sampling_cohort"] for row in all_crop if row["stage"] != "I"})},
             "climate_byte_groups": list(climate_copies.values()), "trial_audits": {},
             "dry_component_audit": crop_audit(all_crop), "seedling_groups": seed_groups,
             "source_ambiguities": [
                 "README swaps the two raw fruit class DW descriptions relative to CSV headers.",
                 "README labels cumulative PAR per square metre and CSV headers label it per plant.",
                 "Paper section 2.2.1.2 gives mid-phase density 24.9 plants/m2. Crop CSV lists 24.2 plants/m2.",
                 "Hourly climate has no explicit timezone or averaging/interval convention. Coverage is on the raw calendar.",
             ]}
    daily_forcing = {}
    for folder, streams in tables.items():
        crop, production, climate = (streams[kind] for kind in ("crop", "production", "climate"))
        climate_summary, days, complete_temp, complete_all, first, last = climate_coverage(climate)
        transplant, = {date.fromisoformat(row["date"]) for row in crop if row["stage"] == "I"}
        das_at_transplant, = {row["days_after_sowing_as_reported"] for row in crop if row["stage"] == "I"}
        cohort_rows = defaultdict(list)
        for row in crop:
            row["coverage"] = date_audit(row, transplant, complete_temp, complete_all, first, last)
            reported_dat = row["days_after_sowing_as_reported"] - das_at_transplant
            row["dat_from_stage_i_das"] = reported_dat
            cohort_rows[row["sampling_cohort"]].append(row)
        for row in production:
            row["coverage"] = date_audit(row, transplant, complete_temp, complete_all, first, last)
        summary = {"series": trials[folder], "stage_i_date_used_as_transplant": transplant.isoformat(),
                   "stage_i_das": das_at_transplant, "climate": climate_summary,
                   "crop_cohorts": [], "production_rows": len(production),
                   "production_rows_inside_timestamp_span": sum(row["coverage"]["date_inside_timestamp_span"] for row in production),
                   "production_dates_outside_timestamp_span": [row["date"] for row in production
                                                                if not row["coverage"]["date_inside_timestamp_span"]],
                   "production_audit": production_audit(production)}
        for cohort, rows in cohort_rows.items():
            first_row = rows[0]
            summary["crop_cohorts"].append({"id": cohort, "stage": first_row["stage"], "date": first_row["date"],
                                           "sample_rows": len(rows), "sample_numbers": [row["source_sample_number"] for row in rows],
                                           "reported_das": sorted({row["days_after_sowing_as_reported"] for row in rows}),
                                           "reported_density": sorted({row["raw"]["Plant density (p/m2)"] for row in rows}),
                                           "calendar_matches_das": all(row["coverage"]["dat_from_stage_i_calendar"] ==
                                                                       row["dat_from_stage_i_das"] for row in rows),
                                           "coverage": first_row["coverage"]})
        audit["trial_audits"][folder] = summary
        daily_forcing[folder] = days
    audit["counts"]["production_rows"] = sum(len(folder["production"]) for folder in tables.values())
    audit["counts"]["climate_rows_including_cultivar_copies"] = sum(len(folder["climate"]) for folder in tables.values())
    return audit, tables, daily_forcing


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def write_extraction(out, audit, tables, daily):
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "audit.json", audit)
    write_json(out / "daily_forcing.json", daily)
    for kind in ("crop", "production", "climate"):
        with (out / f"{kind}.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for folder in tables.values():
                for row in folder[kind]:
                    stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    identities = {}
    for path in sorted(out.iterdir()):
        data = path.read_bytes()
        identities[path.name] = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    write_json(out / "extraction_manifest.json", {"schema_version": 1, "files": identities})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for outputs")
    parser.add_argument("--archive-tool", default="tar", help="bsdtar with 7z support, e.g. Windows tar.exe")
    args = parser.parse_args()
    manifest = json.loads((EXAMPLES / "source_manifest.json").read_text(encoding="utf-8"))
    audit, tables, daily = extract(args.source_dir, manifest, args.archive_tool)
    write_extraction(args.out, audit, tables, daily)
    print(json.dumps(audit["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
