"""Prepare conditional development inputs from the pinned 4TU temperature records."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

from research.wave4.public_validation.dwarf import extract as source


PARITY_TRIAL = "2a"


def load_extraction(path, name):
    manifest = json.loads((path / "extraction_manifest.json").read_text(encoding="utf-8"))
    frozen = json.loads((source.EXAMPLES / "extraction_manifest.json").read_text(encoding="utf-8"))
    if manifest != frozen:
        raise ValueError("Extracted table manifest differs from repository freeze")
    return source.checked((path / name).read_bytes(), manifest["files"][name], name)


def thermal_scenario(trial, series, daily, horizon, lit=False):
    transplant = date.fromisoformat(series["stage_i_date_used_as_transplant"])
    by_day = {date.fromisoformat(row["date"]): row for row in daily}
    native_days = []
    for offset in range(horizon):
        current = transplant + source.DAY * offset
        record = by_day[current]
        if record["temperature_hours"] != 24 or record["mean_temperature_c"] is None:
            raise ValueError(f"Incomplete temperature date {current} in trial {trial}")
        intervals = []
        if lit:
            intervals = [{"start_hour": 0.0, "end_hour": series["series"]["nominal_photoperiod_h"],
                          "beams": [{"toward_light": [0.0, 0.0, 1.0],
                                     "normal_par_umol_photons_m2_s": series["series"]["nominal_ppfd_umol_m2_s"]}]}]
        native_days.append({"day": offset + 1, "mean_temperature_c": float(record["mean_temperature_c"]),
                            "events": [], "intervals": intervals})
    hours = ("Parity control adds a vertical beam with the published nominal PPFD and photoperiod "
             "(Righini Table 1), with a conventional midnight start. " if lit else
             "Isolation control uses no light intervals. ")
    return {"format": "cropsim-w4-plant-scenario-1",
            "model_profile": {"id": "twiggy-red-determinate-inventory", "version": 1},
            "parameter_set": "twiggy35-inventory-v1",
            "initial": {"reserve_ch2o_mg": 0.0, "relative_growth_rates_per_day": [0.0] * 5,
                        "light_mode": "geometry-resolved-direct", "subdivision_depth": 1, "par_absorptance": 1.0},
            "provenance": {
                "/parameter_set": {"origin": "W4_FULL_PLANT_CONTRACT.md",
                                   "confidence": "D", "units": "parameter set identity",
                                   "description": "Fixed 390 degree-day Twiggy transplant for a conditional capacity test."},
                "/initial": {"origin": "W4_FULL_PLANT_CONTRACT.md",
                             "confidence": "D", "units": "unit-coded native controls",
                             "description": "Original fixed transplant, zero reserve and prior growth rates."},
                "/days": {"origin": f"{series['series']['folder']} in 4TU v1, pinned source_manifest.json",
                          "confidence": "D", "units": "degrees Celsius and conditional chamber clock",
                          "description": f"Day 1 integrates 24 source temperatures on {transplant}. {hours}"
                                         "The development control has no opening management events."}},
            "days": native_days}


def prepare(extracted, out):
    audit = json.loads(load_extraction(extracted, "audit.json"))
    daily = json.loads(load_extraction(extracted, "daily_forcing.json"))
    prepared = {}
    for trial in source.TREATMENTS:
        red_id, orange_id = f"Dataset{trial}_Red", f"Dataset{trial}_Orange"
        red = audit["trial_audits"][red_id]
        orange = audit["trial_audits"][orange_id]
        if daily[red_id] != daily[orange_id]:
            raise ValueError(f"Expected shared cultivar temperature records for trial {trial}")
        if red["stage_i_date_used_as_transplant"] != orange["stage_i_date_used_as_transplant"]:
            raise ValueError(f"Cultivar clocks differ unexpectedly for trial {trial}")
        # A primary sample uses weather up to its midnight. The late sensitivity additionally uses
        # the full sample date. Use only a contiguous observed prefix, regardless of tested cohorts.
        covered = [cohort["coverage"]["dat_from_stage_i_calendar"] + 1
                   for series in (red, orange) for cohort in series["crop_cohorts"]
                   if cohort["stage"] != "I" and cohort["coverage"]["temperature_complete_including_date"]]
        horizon = max(covered)
        prepared[f"trial-{trial}-thermal"] = (trial, thermal_scenario(trial, red, daily[red_id], horizon))
        if trial == PARITY_TRIAL:
            prepared[f"trial-{trial}-nominal-light-parity"] = (
                trial, thermal_scenario(trial, red, daily[red_id], horizon, lit=True))
    out.mkdir(parents=True, exist_ok=False)
    entries = []
    for name, (trial, document) in prepared.items():
        path = out / f"{name}.json"
        source.write_json(path, document)
        data = path.read_bytes()
        entries.append({"case_id": name, "trial": trial, "scenario": path.name,
                        "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                        "days": len(document["days"])})
    source.write_json(out / "scenario_manifest.json", {"schema_version": 1, "cases": entries})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for scenario inputs")
    args = parser.parse_args()
    prepare(args.extracted, args.out)


if __name__ == "__main__":
    main()
