"""Extract destructive fruit pairs from the pinned Mendeley version 1 workbook."""

import argparse
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path

from ..custody import verified_zip_member, write_json
from ..xlsx import read_sheet


ROOT = Path(__file__).resolve().parents[4]
MANIFEST_PATH = ROOT / "examples/research/public_validation/fruit/observations.json"
INPUTS_PATH = ROOT / "research/wave4/public_validation/manifests/inputs.json"
DATE_EPOCH = date(1899, 12, 30)
ANTHESIS_ORIGINS = {"summer": "2020-06-08", "fall": "2020-09-01"}
NUMBER_COLUMNS = {"F": "diameter_mm", "G": "fresh_weight_g", "H": "dry_weight_g"}
DICTIONARY = {
    22: ("DAA", "Days after anthesis", "d "),
    23: ("Fruit", "Fruit position on the truss", "a - e"),
    24: ("Measurement", "Measurement number (randomly selected plant for sampling)", "-"),
    25: ("Diameter", "Fruit maximum diameter", "mm"),
    26: ("Fresh weight", "Fruit fresh weight", "g"),
    27: ("Dry weight", "Fruit dry weight", "g"),
}


def integer(value, *, row, field):
    if not isinstance(value, Decimal) or not value.is_finite() or value != value.to_integral_value():
        raise ValueError(f"Data!{field}{row}: expected an exact Excel integer")
    return int(value)


def observation_fields(cells):
    result = {}
    issues = []
    for column, field in NUMBER_COLUMNS.items():
        value = cells.get(column)
        if value is None:
            issues.append(f"missing_{field}")
        elif not isinstance(value, Decimal) or not value.is_finite():
            issues.append(f"invalid_{field}")
        elif value <= 0:
            issues.append(f"nonpositive_{field}")
        result[field] = None if value is None else str(value)
    if not issues and cells["H"] > cells["G"]:
        issues.append("dry_weight_above_fresh_weight")
    return result, issues


def parse_data(rows, manifest):
    header = dict(zip("ABCDEFGHIJ", manifest["header"], strict=True))
    if rows.get(1) != header:
        raise ValueError("Fruit_2020.xlsx/Data: unexpected header")
    if sorted(rows) != list(range(1, 431)):
        raise ValueError("Fruit_2020.xlsx/Data: expected worksheet rows 1–430")

    definitions = {(day, daa): (cohort, role, raw, complete)
                   for cohort, role, day, daa, raw, complete in manifest["groups"]}
    raw_counts = Counter()
    complete_counts = Counter()
    keys = set()
    observations = []
    exclusions = []
    for row in range(2, 431):
        cells = rows[row]
        serial, daa, zone, number = (
            integer(cells.get(column), row=row, field=column) for column in "ABCE"
        )
        if not 43831 <= serial <= 44196:
            raise ValueError(f"Data!A{row}: expected a date in 2020")
        calendar_day = DATE_EPOCH + timedelta(days=serial)
        day = calendar_day.isoformat()
        position = cells.get("D")
        date_key = (day, daa)
        if date_key not in definitions or zone not in (1, 2) or position not in ("a", "b", "c", "d"):
            raise ValueError(f"Data!{row}: unexpected date, DAA, zone or truss position")
        if number not in (1, 2, 3):
            raise ValueError(f"Data!E{row}: unexpected sampling number")
        key = (day, daa, zone, position, number)
        if key in keys:
            raise ValueError(f"Data!{row}: duplicate destructive sampling key {key}")
        keys.add(key)
        raw_counts[date_key] += 1
        cohort, role, _, _ = definitions[date_key]
        anthesis = (calendar_day - timedelta(days=daa)).isoformat()
        if anthesis != ANTHESIS_ORIGINS[cohort]:
            raise ValueError(f"Data!{row}: unexpected anthesis-wave grouping")
        values, issues = observation_fields(cells)
        record = {
            "sample_id": f"{day}/DAA{daa}/zone{zone}/{position}/{number}",
            "source_row": row,
            "group": f"{cohort}/{day}",
            "cohort": cohort,
            "role": role,
            "date": day,
            "daa": daa,
            "inferred_anthesis_date": anthesis,
            "zone": zone,
            "truss_position": position,
            "sampling_number": number,
            **values,
        }
        if issues:
            if any(not issue.startswith("missing_") for issue in issues):
                raise ValueError(f"Data!{row}: invalid measured values ({', '.join(issues)})")
            record["exclusion_reasons"] = issues
            exclusions.append(record)
        else:
            complete_counts[date_key] += 1
            observations.append(record)

    groups = []
    for (day, daa), (cohort, role, expected_raw, expected_complete) in definitions.items():
        if (raw_counts[day, daa], complete_counts[day, daa]) != (expected_raw, expected_complete):
            raise ValueError(f"Fruit_2020.xlsx/Data: changed row counts at {day}/DAA {daa}")
        groups.append({
            "group": f"{cohort}/{day}",
            "cohort": cohort,
            "role": role,
            "date": day,
            "daa": daa,
            "worksheet_rows": expected_raw,
            "complete_pairs": expected_complete,
            "excluded_rows": expected_raw - expected_complete,
        })
    expected_masks = {
        ("missing_dry_weight_g",): 199,
        ("missing_diameter_mm", "missing_fresh_weight_g", "missing_dry_weight_g"): 64,
    }
    if Counter(tuple(row["exclusion_reasons"]) for row in exclusions) != expected_masks:
        raise ValueError("Fruit_2020.xlsx/Data: changed measurement missingness patterns")
    return observations, exclusions, groups


def source_member(archive_path, source, suffix):
    matches = [
        member for member in source["members"]
        if member["path"].endswith("/" + suffix)
    ]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one pinned archive member for {suffix}")
    member = matches[0]
    return member, verified_zip_member(
        archive_path, member["path"],
        archive_sha256=source["sha256"],
        archive_size_bytes=source["size_bytes"],
        member_sha256=member["sha256"],
        member_size_bytes=member["size_bytes"],
    )


def extract(archive_path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    inputs = json.loads(INPUTS_PATH.read_text(encoding="utf-8"))
    sources = [entry for entry in inputs["files"] if Path(entry["path"]).name == manifest["source"]]
    if len(sources) != 1:
        raise ValueError("expected exactly one pinned Mendeley version 1 archive")
    source = sources[0]
    dictionary_member, payload = source_member(archive_path, source, manifest["dictionary_suffix"])
    dictionary = read_sheet(payload, "Info")
    for row, expected in DICTIONARY.items():
        if tuple(dictionary[row].get(column) for column in "ABC") != expected:
            raise ValueError(f"Fruit source dictionary: altered field or unit at Info!{row}")
    data_member, payload = source_member(archive_path, source, manifest["member_suffix"])
    observations, exclusions, groups = parse_data(read_sheet(payload, manifest["sheet"]), manifest)
    return {
        "schema_version": 1,
        "dataset_doi": manifest["dataset_doi"],
        "licence": "CC BY 4.0",
        "archive": {field: source[field] for field in ("path", "sha256", "size_bytes")},
        "data_member": data_member,
        "dictionary_member": dictionary_member,
        "sheet": manifest["sheet"],
        "count_complete": len(observations),
        "count_excluded": len(exclusions),
        "exclusion_counts": dict(Counter(
            reason for record in exclusions for reason in record["exclusion_reasons"]
        )),
        "groups": groups,
        "observations": observations,
        "exclusions": exclusions,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.out.resolve() == args.archive.resolve() or args.out.suffix.lower() != ".json":
            raise ValueError("extraction output must be a separate JSON file")
        result = extract(args.archive)
        write_json(args.out, result)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"fruit extraction failed: {error}\n")
    print(f"{result['count_complete']} complete pairs, {result['count_excluded']} excluded rows")


if __name__ == "__main__":
    main()
