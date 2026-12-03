"""Extract Leuven 2021 leaf observations without changing the source archive."""

import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
from string import ascii_uppercase

from research.wave4.public_validation.custody import (
    evidence_path,
    read_json,
    verified_zip_member,
    write_json,
)
from research.wave4.public_validation.manifests import MANIFESTS
from research.wave4.public_validation.xlsx import read_sheet


CONTRACT = MANIFESTS.parent / "contracts/leaf.json"
ARCHIVE_PATH = "w4_public_dataset_audit_wholeplant_2026-12-03/Mendeley_9hyv69sm82-1.zip"
WEIGHT_CHECK = "Plant/2021/Leaves_2021.xlsx"


def _number(value, label, *, positive=False):
    if not isinstance(value, Decimal) or not value.is_finite() or (positive and value <= 0):
        raise ValueError(f"{label} needs a finite{' positive' if positive else ''} number")
    return value


def _identifier(value, label):
    if not isinstance(value, str) or not value.strip() or "/" in value:
        raise ValueError(f"{label} needs a source identifier")
    return value


def _assert_header(table, row, labels):
    columns = dict(zip(ascii_uppercase, labels))
    if table.get(row) != columns:
        raise ValueError(f"source header changed in row {row}: {table.get(row)}")
    return columns


def extract_rows(table, contract):
    """Check all deposited pairs and retain the original coordinate and precision."""
    columns = _assert_header(table, contract["header_row"], contract["columns"])
    expected = set(range(contract["first_data_row"], contract["last_data_row"] + 1))
    if set(table) - {contract["header_row"]} != expected:
        raise ValueError("unexpected LA worksheet row numbers")
    rows = []
    observed_keys = set()
    for source_row in sorted(expected):
        cells = table[source_row]
        if cells.keys() != columns.keys():
            raise ValueError(f"incomplete source row {source_row}")
        a, b, c, d, e, f, g, h = (cells[column] for column in columns)
        days = _number(a, f"A{source_row}", positive=True)
        if days != int(days):
            raise ValueError(f"non-integral DAP in A{source_row}")
        dap = int(days)
        plant = _identifier(b, f"B{source_row}")
        leaf = _identifier(c, f"C{source_row}")
        for column, value in (("D", d), ("E", e), ("F", f), ("G", g), ("H", h)):
            _number(value, f"{column}{source_row}", positive=column in "DEH")
        if e > d:
            raise ValueError(f"dry weight exceeds fresh weight in row {source_row}")
        key = (dap, plant, leaf)
        if key in observed_keys:
            raise ValueError(f"duplicate plant/DAP/leaf key in row {source_row}: {key}")
        observed_keys.add(key)
        group = f"DAP{dap}/{plant}"
        rows.append({
            "sample_id": f"{group}/{leaf}",
            "group": group,
            "source_row": source_row,
            "dap": dap,
            "plant": plant,
            "leaf": leaf,
            "fresh_weight_g": str(d),
            "dry_weight_g": str(e),
            "fresh_weight_percent_as_reported": str(f),
            "dry_weight_percent_as_reported": str(g),
            "area_m2": str(h),
            "role": "evaluation",
        })
    date_counts = dict(Counter(str(row["dap"]) for row in rows))
    groups = {row["group"] for row in rows}
    plants = {row["plant"] for row in rows}
    if (date_counts != contract["design"]["rows_by_dap"]
            or len(rows) != contract["design"]["evaluation_rows"]
            or len(groups) != contract["design"]["n_groups"]
            or len(plants) != len(groups)):
        raise ValueError("LA population or group identity differs from admission")
    return rows


def _weight_lineage(table, rows):
    """Check overlap for provenance. Only the LA table contributes observations."""
    _assert_header(table, 1, (
        "Date", "Weeks after planting", "Days after planting", "Plant", "Leaf",
        "Fresh weight", "Dry weight", "FW", "DW",
    ))
    weight_rows = {}
    for number, cells in table.items():
        if number == 1:
            continue
        key = (cells["C"], cells["D"], cells["E"])
        if key in weight_rows:
            raise ValueError(f"duplicate weight source key {key}")
        weight_rows[key] = (number, cells["F"], cells["G"])

    links = []
    for row in rows:
        dap, plant, leaf = row["dap"], row["plant"], row["leaf"]
        source_label = leaf + "1" if dap == 71 else leaf
        number, fresh, dry = weight_rows[(dap, plant, source_label)]
        if (fresh, dry) != (Decimal(row["fresh_weight_g"]), Decimal(row["dry_weight_g"])):
            raise ValueError(f"cross-workbook mass identity changed for {row['sample_id']}")
        links.append({
            "sample_id": row["sample_id"],
            "leaves_workbook_row": number,
            "leaves_workbook_label": source_label,
            "identity": "suffix candidate and matching masses" if dap == 71 else "exact key and masses",
        })
    return links


def _checked_member(archive, record, name, sha256):
    member, = [item for item in record["members"] if item["path"] == name]
    if member["sha256"] != sha256:
        raise ValueError(f"source member pin conflicts with provenance: {name}")
    return verified_zip_member(
        archive,
        name,
        archive_sha256=record["sha256"],
        archive_size_bytes=record["size_bytes"],
        member_sha256=member["sha256"],
        member_size_bytes=member["size_bytes"],
    ), member


def extract(literature_root: Path, contract: dict):
    manifest = read_json(MANIFESTS / "inputs.json")
    record, = [item for item in manifest["files"] if item["path"] == ARCHIVE_PATH]
    if (record["sha256"], record["size_bytes"]) != (contract["archive_sha256"], contract["archive_bytes"]):
        raise ValueError("archive pin conflicts with admission")
    archive = evidence_path(literature_root, record["path"])
    prefix = contract["archive_prefix"]
    dictionary, dictionary_record = _checked_member(
        archive, record, prefix + contract["dictionary"]["member"], contract["dictionary"]["sha256"]
    )
    table = read_sheet(dictionary, contract["dictionary"]["sheet"])
    units = {cells["A"]: cells["C"].strip() for cells in table.values() if "C" in cells}
    if any(units.get(name) != expected for name, expected in {
        "Days after planting": "-", "Plant": "-", "Leaf": "-", "Fresh weight": "g",
        "Dry weight": "g", "FW": "%", "DW": "%", "Area": "m^2",
    }.items()):
        raise ValueError("source unit dictionary differs from admission")

    data, source_record = _checked_member(archive, record, prefix + contract["member"], contract["member_sha256"])
    rows = extract_rows(read_sheet(data, contract["sheet"]), contract)
    weights, weight_record = _checked_member(
        archive, record, prefix + WEIGHT_CHECK, "a3740019cd8e409f75d2313f653c2f14ab4013742829e2a4432cd1624faccaae"
    )
    links = _weight_lineage(read_sheet(weights, "2021_leaves"), rows)
    return {
        "schema_version": 1,
        "doi": contract["dataset_doi"],
        "provenance": contract["provenance"],
        "archive": {key: record[key] for key in ("path", "sha256", "size_bytes")},
        "observations_member": source_record,
        "observations_sheet": contract["sheet"],
        "dictionary_member": dictionary_record,
        "overlap_check_member": weight_record,
        "overlap_check_only": links,
        "split": contract["design"]["split"],
        "calibration_rows": [],
        "evaluation_rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--literature-root", type=Path, required=True, help="directory named literature/work")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    write_json(args.out, extract(args.literature_root, read_json(CONTRACT)))


if __name__ == "__main__":
    main()
