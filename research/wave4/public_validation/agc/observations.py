"""Reproduce the AGC v2 quality observations from pinned archive members."""

import argparse
import csv
import hashlib
import io
import json
import math
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

from research.wave4.public_validation.custody import file_identity, verified_bytes, write_json


ROOT = Path(__file__).resolve().parents[4]
INPUTS = ROOT / "examples/research/public_validation/agc/inputs.json"
QUALITY_DATES = (43880, 43894, 43908, 43922, 43936, 43950, 43964, 43980)
COMPARTMENTS = ("AICU", "Automatoes", "Digilog", "IUACAAS", "Reference", "TheAutomators")
QUALITY_HEADER = ("%time", "Flavour", "TSS", "Acid", "%Juice", "Bite", "Weight", "DMC_fruit")
QUALITY_FIELDS = {
    "flavour_score": {"source": "Flavour", "unit": "score (0–100)", "definition": "Calculated flavour score"},
    "tss_brix": {"source": "TSS", "unit": "°Brix", "definition": "Total soluble solids"},
    "titratable_acidity": {"source": "Acid", "unit": "mmol H3O+/100 g", "definition": "Titratable acidity"},
    "juice_pct": {"source": "%Juice", "unit": "%", "definition": "Juice pressed from the fruit wall"},
    "bite_force": {"source": "Bite", "unit": "N", "definition": "Fruit wall breaking force, README unit as published"},
    "mean_fruit_fresh_weight_g": {"source": "Weight", "unit": "g/fruit", "definition": "Average sample fruit fresh weight"},
    "dry_matter_content_pct": {"source": "DMC_fruit", "unit": "%", "definition": "Fruit dry matter content"},
}
PRODUCTION_HEADER = (
    "%time", "ProdA", "ProdB", "avg_nr_harvested_trusses", "Truss development time",
    "Nr_fruits_ClassA", "Weight_fruits_ClassA", "Nr_fruits_ClassB", "Weight_fruits_ClassB",
)
CROP_HEADER = ("%Time", "Stem_elong", "Stem_thick", "Cum_trusses", "stem_dens", "plant_dens")


def excel_date(serial: int) -> str:
    """Convert modern Excel 1900-system calendar days, including the leap-day offset."""
    if type(serial) is not int or serial < 61:
        raise ValueError(f"expected a modern integral Excel date, got {serial!r}")
    return (date(1899, 12, 30) + timedelta(days=serial)).isoformat()


def numeric(field: str, *, missing_allowed: bool = False) -> float | None:
    if field.casefold() == "nan" and missing_allowed:
        return None
    value = float(field)
    if not math.isfinite(value):
        raise ValueError(f"non-finite quality or context value {field!r}")
    return value


def table_rows(raw: bytes, header: tuple[str, ...], source: str, *,
               row_fields: int | None = None) -> list[tuple[int, list[str]]]:
    reader = csv.reader(io.StringIO(raw.decode("ascii")), strict=True)
    actual_header = tuple(cell.strip() for cell in next(reader, ()))
    if actual_header != header:
        raise ValueError(f"{source}: unexpected columns {actual_header!r}")
    rows = []
    expected_fields = len(header) if row_fields is None else row_fields
    for row in reader:
        if len(row) != expected_fields:
            raise ValueError(f"{source}:{reader.line_num}: expected {expected_fields} fields")
        rows.append((reader.line_num, [cell.strip() for cell in row]))
    return rows


def parse_quality(raw: bytes, compartment: str, member: dict) -> list[dict]:
    if compartment not in COMPARTMENTS or member["path"] != f"{compartment}/TomQuality.csv":
        raise ValueError(f"unexpected compartment/member pair {compartment!r}, {member['path']!r}")
    # README physical p. 14 defines Weight and DMC_fruit separately. The Reference
    # header merges the two labels with a tab, while its records remain eight fields.
    header = QUALITY_HEADER
    if compartment == "Reference":
        header = QUALITY_HEADER[:-2] + ("Weight\tDMC_fruit",)
    rows = table_rows(raw, header, member["path"], row_fields=len(QUALITY_HEADER))
    if tuple(int(cells[0]) for _, cells in rows) != QUALITY_DATES:
        raise ValueError(f"{member['path']}: quality dates differ from the frozen v2 date series")
    observations = []
    for (source_row, cells), serial in zip(rows, QUALITY_DATES, strict=True):
        fields = cells[1:]
        values = {key: numeric(field, missing_allowed=key == "dry_matter_content_pct")
                  for key, field in zip(QUALITY_FIELDS, fields, strict=True)}
        if (values["dry_matter_content_pct"] is None) != (serial in QUALITY_DATES[:2]):
            raise ValueError(f"{member['path']}:{source_row}: unexpected dry matter availability")
        observed_on = excel_date(serial)
        observations.append({
            "id": f"{compartment}/{observed_on}",
            "compartment": compartment,
            "management_group": compartment,
            "analysis_role": member["analysis_role"],
            "observed_on": observed_on,
            "excel_day": serial,
            "source_path": member["path"],
            "source_line": source_row,
            "values": values,
        })
    return observations


def parse_reference_context(production: bytes, crop_parameters: bytes, manifest: dict) -> dict:
    production_rows = table_rows(production, PRODUCTION_HEADER, manifest["production"]["path"])
    crop_rows = table_rows(crop_parameters, CROP_HEADER, manifest["crop_parameters"]["path"])
    production_dates = [int(cells[0]) for _, cells in production_rows]
    same_date_harvest = []
    for line, cells in production_rows:
        serial = int(cells[0])
        if serial in QUALITY_DATES:
            same_date_harvest.append({
                "observed_on": excel_date(serial),
                "source_line": line,
                "class_A_fruit_count": numeric(cells[5], missing_allowed=True),
                "class_A_weight_g": numeric(cells[6]),
            })
    return {
        "production_rows": len(production_rows),
        "quality_dates_with_harvest_rows": same_date_harvest,
        "harvest_denom_available": sum(
            (row["class_A_fruit_count"] or 0) > 0 for row in same_date_harvest
        ),
        "quality_harvest_alignment": (
            "Calendar match only. Production fruit count and total weight concern "
            "harvested class A fruit on 10 sampled stems. Quality summaries provide no fruit IDs."
        ),
        "source_date_anomaly": {
            "excel_day": production_dates[0],
            "observed_on": excel_date(production_dates[0]),
            "source_line": production_rows[0][0],
            "note": "The date precedes the 2019–2020 trial. The source date is preserved.",
        },
        "plant_densities_per_m2": sorted({numeric(cells[5]) for _, cells in crop_rows}),
        "stem_densities_per_m2": sorted({numeric(cells[4]) for _, cells in crop_rows
                                         if cells[4].casefold() != "nan"}),
    }


def extract(archive: Path, output: Path, *, seven_zip: str) -> None:
    manifest = json.loads(INPUTS.read_text(encoding="utf-8"))
    pin = manifest["archive"]
    archive_data = verified_bytes(archive, sha256=pin["sha256"], size_bytes=pin["size_bytes"])
    if hashlib.md5(archive_data, usedforsecurity=False).hexdigest() != pin["publisher_md5"]:
        raise ValueError("archive disagrees with publisher MD5")
    tables = manifest["quality_tables"]
    if tuple(tables) != COMPARTMENTS:
        raise ValueError("the input manifest must enumerate all six compartment/management groups")
    reference = manifest["reference_context"]
    members = [manifest["readme"], *tables.values(), *reference.values()]
    with tempfile.TemporaryDirectory(prefix="cropsim-agc-") as workdir:
        staging = Path(workdir)
        verified_archive = staging / pin["path"]
        verified_archive.write_bytes(archive_data)
        subprocess.run(
            [seven_zip, "x", "-y", "-spd", f"-o{staging}", "--", str(verified_archive),
             *(member["path"] for member in members)],
            check=True, capture_output=True,
        )
        content = {
            member["path"]: verified_bytes(staging / member["path"], sha256=member["sha256"],
                                            size_bytes=member["size_bytes"])
            for member in members
        }
    observations = [row for group, entry in tables.items()
                    for row in parse_quality(content[entry["path"]], group, entry)]
    context = parse_reference_context(content[reference["production"]["path"]],
                                      content[reference["crop_parameters"]["path"]], reference)
    data = {
        "schema_version": 1,
        "dataset": "agc-v2-axiany",
        "cultivar": manifest["cultivar"],
        "observation_level": "dated compartment laboratory summary",
        "date_basis": "Excel 1900-system calendar label; no time of day assigned",
        "grouping": "Six distinct compartment management regimes, each measured at eight dates.",
        "uncertainty": "The quality CSVs provide neither per-fruit values nor per-row sample sizes or errors.",
        "units": QUALITY_FIELDS,
        "rows": observations,
        "summary": {
            "n_rows": len(observations),
            "n_management_groups": len(tables),
            "n_dates": len(QUALITY_DATES),
            "n_rows_by_group": {group: sum(row["compartment"] == group for row in observations)
                                for group in tables},
            "n_missing_by_field": {field: sum(row["values"][field] is None for row in observations)
                                   for field in QUALITY_FIELDS},
        },
        "reference_context": context,
    }
    observations_path = output / "observations.json"
    write_json(observations_path, data)
    write_json(output / "data_manifest.json", {
        "schema_version": 1,
        "source": manifest,
        "manifest_path": INPUTS.relative_to(ROOT).as_posix(),
        "manifest_identity": file_identity(INPUTS),
        "observations": {"path": observations_path.name, **file_identity(observations_path)},
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seven-zip", default="7z", help="Path to the 7-Zip command-line executable")
    args = parser.parse_args()
    try:
        extract(args.archive, args.out, seven_zip=args.seven_zip)
    except subprocess.CalledProcessError as error:
        parser.exit(2, f"7-Zip extraction failed: {error.stderr.decode(errors='replace')}\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"AGC extraction failed: {error}\n")


if __name__ == "__main__":
    main()
