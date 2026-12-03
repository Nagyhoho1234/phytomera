"""Reconstruct the retained W4 dwarf count diagnostics without invoking the old scorer."""

import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[3]
BASE = "6493201195318747bd92acf636b59203e6ad2034"
NATIVE = "93eee1d7aa49cd5258d836703181a02275f51895"
EXPOSURE = "6ebe4f21470c215f928dbd5b2b2b70553876df88"
DWARF = "examples/research/public_validation/dwarf"
SOURCES = ("source_manifest", "source_audit", "scenario_manifest", "thermal_receipt", "details")
CLIMATE_DAY = timedelta(days=1)
HIGH_DLI = {"1a", "2a", "3a"}
YEARS = {"1": 2022, "1a": 2022, "2": 2022, "2a": 2022, "3": 2021, "3a": 2021, "4": 2021}
CULTIVARS = {"Orange": "F13469B", "Red": "F12414"}
MONTH = {name: index for index, name in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1
)} | {"mrt": 3, "mei": 5}
RIPE, GREEN, TOTAL = "n ripen fruits (#)", "n green fruits (#)", "n. tot fruits (#)"
DRY_TISSUES = ("DW leaves (g)", "DW stem (g)", "DW flowers (g)",
               "DW green Fruits (g)", "DW  ripen fruits (g)")
IDENTITY_COLUMNS = {"Date", "DAS", "Stage ", "Cultivar ", "Sample n. "}
FORCING_COLUMNS = {"Plant density (p/m2)", "Avg 24h_Tair (C)", "PPFD (µmol/m2 s)",
                   "Photoperiod (h)", "Cum PAR (mol/plant)"}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def identity(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def checked(data, expected, label):
    actual = identity(data)
    require(actual == {key: expected[key] for key in actual},
            f"Byte identity changed for {label}")
    return data


def pinned_blob(path, revision, pins):
    full_revision = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", f"{revision}^{{commit}}"], text=True
    ).strip()
    data = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{full_revision}:{path}"])
    pins[path] = {"revision": full_revision, **identity(data)}
    return data


def raw_tables(source_dir, manifest, archive_tool):
    files = {name: checked((source_dir / name).read_bytes(), expected, name)
             for name, expected in manifest["retained_files"].items()}
    archive = "Data_dwarftomato.7z"
    with tempfile.TemporaryDirectory(prefix="w4-topology-dwarf-") as directory:
        (Path(directory) / archive).write_bytes(files[archive])
        listing = subprocess.check_output([archive_tool, "-tf", archive], cwd=directory)
        members = [name for name in listing.decode("ascii").splitlines() if not name.endswith("/")]
        require(sorted(members) == sorted(manifest["members"]), "4TU archive membership differs")
        for name in sorted(members):
            spec = manifest["members"][name]
            content = subprocess.check_output([archive_tool, "-xOf", archive, name], cwd=directory)
            checked(content, spec, name)
            if spec["kind"] == "production":
                continue
            reader = csv.reader(io.StringIO(content.decode("utf-8-sig"), newline=""), delimiter=";", strict=True)
            blanks, headers, rows = 0, [], []
            labels = spec["raw_header"]
            for fields in reader:
                if not any(fields):
                    blanks += 1
                elif fields == labels:
                    headers.append(reader.line_num)
                else:
                    require(len(fields) == len(labels) and all(k or not v for k, v in zip(labels, fields)),
                            f"Malformed physical row {name}:{reader.line_num}")
                    rows.append((f"{name}:{reader.line_num}",
                                 {key: value for key, value in zip(labels, fields) if key}))
            require((blanks, headers, len(rows)) == (
                spec["blank_rows"], spec["header_row_lines"], spec["expected_data_rows"]
            ), f"Row inventory differs for {name}")
            yield name.split("/")[0], spec["kind"], rows


def source_date(token, year):
    first, month, *last = token.lower().split("-")
    if len(first) == 4:
        parsed = date.fromisoformat(token)
    else:
        source_year = int(last[0]) if last else year
        month = int(month) if month.isdigit() else MONTH[month]
        parsed = date(2000 + source_year if source_year < 100 else source_year, month, int(first))
    require(parsed.year == year, f"Unexpected year for {token}")
    return parsed


def source_number(token):
    if token in {"", "NA"}:
        return None
    value = Decimal(token)
    require(value.is_finite(), f"Nonfinite source value {token}")
    return value


def read_source(source_dir, manifest, archive_tool):
    climate, opening, plants = {}, {}, []
    for folder, kind, rows in raw_tables(source_dir, manifest, archive_tool):
        trial, color = folder.removeprefix("Dataset").split("_")
        year = YEARS[trial]
        if kind == "climate":
            hourly = defaultdict(dict)
            for locator, raw in rows:
                when, hour = raw["Datetime "].split()
                day = source_date(when, year)
                clock = time.fromisoformat(hour.zfill(5))
                value = source_number(raw["Tair (oC)"])
                require(clock.minute == clock.second == 0 and clock.hour not in hourly[day]
                        and value is not None, f"Invalid hourly temperature at {locator}")
                hourly[day][clock.hour] = value
            snapshot = {day: float(sum(values.values()) / 24) for day, values in hourly.items()
                        if set(values) == set(range(24))}
            if trial in climate:
                require(climate[trial] == snapshot, f"Cultivar temperature histories differ for {trial}")
            climate[trial] = snapshot
            continue
        for locator, raw in rows:
            sampled = source_date(raw["Date"], year)
            stage = raw["Stage "].strip()
            das = int(raw["DAS"])
            require(raw["Cultivar "] == CULTIVARS[color], f"Wrong cultivar at {locator}")
            if stage == "I":
                anchor = sampled, das
                require(opening.setdefault(folder, anchor) == anchor, f"Conflicting Stage I dates for {folder}")
            plants.append({"folder": folder, "trial": trial, "sampled": sampled, "stage": stage,
                           "das": das, "sample_id": locator, "raw": raw,
                           "role": "validation" if trial in HIGH_DLI else "calibration_adaptation",
                           "group": f"{folder}/{sampled}/{stage}"})
    return plants, opening, climate


def legacy_topology(text):
    axis_definition = re.search(r"axis_ids\{([\d, ]+)\};", text)
    ranks = re.search(r"stem.rank > \(main \? (\d+)u : (\d+)u\)", text)
    supports = re.search(r"stem.axis_id == 0 \? stem.rank >= (\d+) : stem.rank == (\d+);", text)
    issuance = re.search(r"slot <= (\d+) && age", text)
    require(all((axis_definition, ranks, supports, issuance)), "Native topology rules changed")
    axes = list(map(int, axis_definition[1].split(",")))
    main_end, branch_end = map(int, ranks.groups())
    main_start, branch_rank = map(int, supports.groups())
    require(branch_rank <= branch_end, "Branch truss lies beyond the fixed rank")
    sites = {(axes[0], rank) for rank in range(main_start, main_end + 1)}
    sites.update((axis, branch_rank) for axis in axes[1:])
    return sites, int(issuance[1])


def snapshot_counts(snapshot, allowed_sites, slots, prior):
    organs = {organ["id"]: organ for organ in snapshot["organs"]}
    require(len(organs) == len(snapshot["organs"]), "Duplicate native organ ID")
    trusses = {organ["id"]: (organ["axis_id"], organ["rank"])
               for organ in organs.values() if organ["kind"] == "truss_support"}
    registry = {row["truss_id"]: row["issued_fruit_slots"] for row in snapshot["trusses"]}
    require(len(registry) == len(snapshot["trusses"]) and registry.keys() == trusses.keys()
            and len(set(trusses.values())) == len(trusses) and set(trusses.values()) <= allowed_sites,
            "Native truss sites or corresponding registry differ")
    positions = {truss: set() for truss in trusses}
    fruits = {}
    for organ in organs.values():
        if organ["kind"] != "fruit":
            continue
        truss, slot = organ["parent_id"], organ["slot"]
        require(truss in trusses and 1 <= slot <= slots and slot not in positions[truss],
                "Invalid or duplicate native fruit position")
        positions[truss].add(slot)
        fruits[organ["id"]] = (truss, slot)
    require(prior.items() <= fruits.items()
            and all(positions[truss] == set(range(1, count + 1)) for truss, count in registry.items())
            and len(fruits) == sum(registry.values()), "Issued fruit IDs and truss registry differ")
    return (len(fruits), len(trusses), snapshot["plant_age_degree_days"]), fruits


def saved_runs(directory, receipt_bytes, scenarios, opening, climate, sites, slots):
    receipt = json.loads(checked((directory / "thermal_receipt.json").read_bytes(),
                                 identity(receipt_bytes), "accepted thermal receipt"))
    build = receipt["build"]
    require(build["source_revision"] == NATIVE, "Unexpected retained native producer")
    require(receipt["runs"].keys() == {case["case_id"] for case in scenarios["cases"]},
            "Thermal receipt scenario membership differs")
    for record in receipt["version_logs"]:
        checked((directory / record["path"]).read_bytes(), record, record["path"])
    timelines, gross, records = {}, {}, {}
    for case in scenarios["cases"]:
        name, trial = case["case_id"], case["trial"]
        spec = receipt["runs"][name]
        scenario_name, bundle_name = case["scenario"], spec["bundle"]["path"]
        scenario_bytes = checked((directory / scenario_name).read_bytes(), case, scenario_name)
        checked(scenario_bytes, spec["scenario"], scenario_name)
        scenario = json.loads(scenario_bytes)
        bundle = json.loads(checked((directory / bundle_name).read_bytes(), spec["bundle"], bundle_name))
        for record in spec["logs"]:
            checked((directory / record["path"]).read_bytes(), record, record["path"])
        snapshots = bundle["snapshots"]
        runtime = bundle["implementation"]["build"]
        require(bundle["format"] == "cropsim-w4-plant-run-1"
                and runtime["git_hash"] == build["reported_git_hash"]
                and runtime["git_dirty"] == build["git_dirty"]
                and runtime["compiler"] == build["compiler"]
                and runtime["build_type"] == build["configuration"]
                and all(bundle["scenario"][field] == scenario[field] for field in
                        ("format", "model_profile", "parameter_set", "initial", "days"))
                and bundle["committed_day"] == case["days"] == len(scenario["days"])
                and len(snapshots) == len(bundle["daily_hashes"]) == case["days"] + 1
                and bundle["closing_state"] == snapshots[-1], f"Inconsistent saved bundle {bundle_name}")
        anchor = opening[f"Dataset{trial}_Red"]
        require(anchor == opening[f"Dataset{trial}_Orange"], f"Cultivar Stage I clocks differ for {trial}")
        for offset, forcing in enumerate(scenario["days"]):
            observed = climate[trial].get(anchor[0] + offset * CLIMATE_DAY)
            require(observed == forcing["mean_temperature_c"] and forcing["day"] == offset + 1
                    and not forcing["events"] and bool(forcing["intervals"]) == name.endswith("-parity"),
                    f"Saved forcing differs from observed complete day {name} DAT {offset + 1}")
        prior, daily = {}, []
        for index, snapshot in enumerate(snapshots):
            require(snapshot["day"] == index, f"Out-of-order snapshot in {bundle_name}")
            counts, prior = snapshot_counts(snapshot, sites, slots, prior)
            daily.append(counts)
        first = snapshots[0]
        starting_organs = Counter(organ["kind"] for organ in first["organs"])
        require(first["plant_age_degree_days"] == 390 and starting_organs["leaf"] == 3
                and starting_organs["cotyledon"] == 2, f"Unexpected transplant state in {bundle_name}")
        timelines[name] = daily
        gross[name] = snapshots[-1]["cumulative"]["gross_ch2o_mg"]
        records[name] = {"snapshot_count": len(daily), "scenario": spec["scenario"], "bundle": spec["bundle"]}
    require(timelines["trial-2a-thermal"] == timelines["trial-2a-nominal-light-parity"],
            "Trial 2a dark/lit issued counts, truss counts or thermal ages differ")
    return timelines, records, gross


def summarize_population(rows):
    return {"plants": len(rows), "groups": len({row["group"] for row in rows}),
            "high_dli_plants": sum(row["role"] == "validation" for row in rows),
            "high_dli_groups": len({row["group"] for row in rows if row["role"] == "validation"})}


def group_counts(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    result = {}
    for group, records in sorted(groups.items()):
        first = records[0]
        expected = (first["prior_capacity"], first["predicted"], first["late_capacity"])
        require(all((row["prior_capacity"], row["predicted"], row["late_capacity"]) == expected
                    for row in records), f"Count timing varies within {group}")
        result[group] = {
            "group": group, "role": first["role"], "plants": len(records),
            "observed_median": median(row["observed"] for row in records),
            "issued_previous_sampling_next_midnight": list(expected),
            "next_midnight_median_excess": median(row["late_shortfall"] for row in records),
        }
    return result


def compare_rows(actual, frozen, label):
    def keyed(rows):
        result = {row["sample_id"]: row for row in rows}
        require(len(result) == len(rows), f"Duplicate observation in {label}")
        return result

    require(keyed(actual) == keyed(frozen), f"Frozen {label} operands differ")


def check_group_sensitivities(actual, frozen):
    groups = defaultdict(list)
    for row in actual:
        groups[row["group"]].append(row)
    require(groups.keys() == {row["group"] for row in frozen}, "Frozen sensitivity groups differ")
    for record in frozen:
        members = groups[record["group"]]
        for timing, operand in (("primary", "shortfall"), ("early", "prior_shortfall"), ("late", "late_shortfall")):
            values = [row[operand] for row in members]
            summary = {"n": len(values), "median": median(values), "range": [min(values), max(values)],
                       "above_zero": sum(value > 0 for value in values)}
            require(summary == record[timing], f"Frozen {timing} group differs for {record['group']}")


def count_evidence(plants, opening, climate, timelines, frozen, source_audit, eventual):
    initial, post = [], []
    primary, component_only, restored, excluded, foliage = [], [], [], [], []
    seedling_signatures = defaultdict(set)
    dry_totals, dry_disagreements = 0, {}
    dry_label_disagreements = Counter()
    for plant in plants:
        raw = plant["raw"]
        base = {key: plant[key] for key in ("sample_id", "group")}
        if plant["stage"] == "I":
            signature = (plant["sampled"], plant["das"], raw["Cultivar "], raw["Sample n. "],
                         tuple(sorted((k, v) for k, v in raw.items()
                                      if k not in IDENTITY_COLUMNS | FORCING_COLUMNS)))
            seedling_signatures[signature].add(plant["role"])
            initial.append(plant)
        else:
            post.append(plant)

        dry = [source_number(raw[column]) for column in DRY_TISSUES]
        total_dry = source_number(raw["DW Whole plants calc (g)"])
        if None not in dry and total_dry is not None:
            dry_totals += 1
            if (difference := abs(sum(dry) - total_dry)) > Decimal("0.6"):
                dry_disagreements[plant["sample_id"]] = difference
        fresh_green, fresh_ripe = (source_number(raw[field]) for field in ("FW green Fruits (g)", "FW ripen Fruits (g)"))
        for label, pairs in (("csv_header", ((dry[3], fresh_green), (dry[4], fresh_ripe))),
                             ("readme_swapped", ((dry[3], fresh_ripe), (dry[4], fresh_green)))):
            dry_label_disagreements[label] += sum(a is not None and b is not None and a > b for a, b in pairs)

        if plant["stage"] == "I":
            continue
        area = source_number(raw["Leaf Area measured (cm²/plant)"])
        if area is not None and dry[0] is not None and min(area, dry[0]) > 0:
            foliage.append({**base, "role": plant["role"], "stage": plant["stage"]})
        start, start_das = opening[plant["folder"]]
        sampled, trial = plant["sampled"], plant["trial"]
        dat = (sampled - start).days
        require(dat == plant["das"] - start_das and dat > 0, f"Calendar and DAS differ for {base['sample_id']}")
        temps = climate[trial]
        if any(start + n * CLIMATE_DAY not in temps for n in range(dat)):
            excluded.append({**base, "reason": "incomplete_temperature_history"})
            continue
        require(sampled in temps and plant["stage"] != "V", f"Unexpected covered crop date for {base['sample_id']}")
        ripe, green, reported = (source_number(raw[key]) for key in (RIPE, GREEN, TOTAL))
        require(all(value is not None and value >= 0 and value == value.to_integral_value()
                    for value in (ripe, green)), f"Invalid standing count for {base['sample_id']}")
        observed = int(ripe + green)
        timeline = timelines[f"trial-{trial}-thermal"]
        prior, aligned, late = (timeline[day][0] for day in (dat - 1, dat, dat + 1))
        row = {**base, "role": plant["role"], "observed": observed, "dat": dat,
               "prior_capacity": prior, "predicted": aligned, "late_capacity": late,
               "prior_shortfall": observed - prior, "shortfall": observed - aligned, "late_shortfall": observed - late}
        component_only.append(row)
        if reported is not None and reported != observed:
            excluded.append({**base, "reason": "uses_different_reported_total_count",
                             "component_sum": observed, "reported_total": str(reported)})
            restored.append(row)
        else:
            primary.append(row)

    count_test = frozen["tests"]["dwarf_standing_fruit_capacity"]
    area_test = frozen["tests"]["dwarf_foliage_area_capacity"]
    compare_rows(primary, count_test["rows"], "primary count")
    compare_rows(excluded, count_test["excluded"], "count exclusions")
    compare_rows(restored, count_test["component_only_extra_rows"], "component-only restorations")
    check_group_sensitivities(primary, count_test["groups"])
    check_group_sensitivities(component_only, count_test["component_only_groups"])
    compare_rows(
        [{k: row[k] for k in ("sample_id", "group", "role")} for row in foliage],
        [{k: row[k] for k in ("sample_id", "group", "role")} for row in area_test["rows"]],
        "foliage pairing",
    )
    source_counts = source_audit["counts"]
    shared = sum(len(roles) == 2 for roles in seedling_signatures.values())
    require((len(initial), len(post), len(seedling_signatures), shared) ==
            (source_counts["seedling_rows"], source_counts["post_seedling_rows"],
             source_counts["seedling_exact_groups"],
             sum(len(group["source_roles"]) == 2 for group in source_audit["seedling_groups"])),
            "Stage-I population or exact signatures differ")
    source_dry = source_audit["dry_component_audit"]
    require(dry_totals == source_dry["complete_five_component_and_total_rows"]
            and dry_disagreements == {
                row["row"]: abs(Decimal(row["published_minus_components_g"]))
                for row in source_dry["differences_over_0_6_g"]
            } and dry_label_disagreements == {
                label: len(rows) for label, rows in source_dry["fruit_dry_above_paired_fresh_by_label_hypothesis"].items()
            }, "Source dry-mass ambiguities differ")

    ordinary, sensitivity = map(group_counts, (primary, component_only))
    crossing_groups = []
    sensitivity_only = []
    for group, recovered in sensitivity.items():
        typical = ordinary.get(group)
        primary_crosses = (typical is not None and typical["role"] == "validation"
                           and typical["plants"] >= 3 and typical["next_midnight_median_excess"] >= 1)
        component_crosses = (recovered["role"] == "validation" and recovered["plants"] >= 3
                             and recovered["next_midnight_median_excess"] >= 1)
        if not (primary_crosses or component_crosses):
            continue
        matching = [plant for plant in post if plant["group"] == group]
        exemplar = matching[0]
        dat = (exemplar["sampled"] - opening[exemplar["folder"]][0]).days
        timeline = timelines[f"trial-{exemplar['trial']}-thermal"]
        truss_counts = [timeline[day][1] for day in (dat - 1, dat, dat + 1)]
        common = {"initiated_trusses_previous_sampling_next_midnight": truss_counts,
                  "eventual_capacity": eventual,
                  "component_only_plants": recovered["plants"],
                  "component_only_observed_median": recovered["observed_median"],
                  "component_only_next_midnight_median_excess": recovered["next_midnight_median_excess"]}
        if primary_crosses:
            chosen = {row["sample_id"] for row in primary if row["group"] == group}
            source_rows = [{"source_row": plant["sample_id"],
                            "ripe_fruit": int(Decimal(plant["raw"][RIPE])),
                            "green_fruit": int(Decimal(plant["raw"][GREEN])),
                            "reported_total": plant["raw"][TOTAL],
                            "reported_trusses": plant["raw"]["n. of trusses (#)"],
                            "reported_average_fruit_per_truss": plant["raw"]["Avg fruits/truss (#/truss)"]}
                           for plant in matching if plant["sample_id"] in chosen]
            crossing_groups.append({**typical, **common, "primary_source_rows": source_rows,
                                    "eventual_median_excess": typical["observed_median"] - eventual})
        else:
            sensitivity_only.append({**recovered, **common, "primary_plants": typical["plants"] if typical else 0})
    require([row["group"] for row in crossing_groups] == count_test["incompatible_groups"],
            "Primary incompatibility decision differs from the frozen result")

    chronology = [row for row in excluded if row["reason"] == "incomplete_temperature_history"]
    contradictory = [row for row in excluded if row["reason"] == "uses_different_reported_total_count"]
    require(all(row["group"].endswith("/V") for row in chronology), "Chronology exclusions include a pre-V sample")
    foliage_without_discrepancies = [row for row in foliage if row["sample_id"] not in dry_disagreements]
    return {
        "primary_crossings": crossing_groups,
        "component_only_additional_crossings": sensitivity_only,
        "populations": {"stage_i_initialization_only": len(initial), "stage_i_exact_signatures": len(seedling_signatures),
                        "stage_i_signatures_shared_between_source_roles": shared,
                        "post_stage_i": summarize_population(post),
                        "primary_count": summarize_population(primary),
                        "component_only": summarize_population(component_only),
                        "reported_count_disagreements": len(contradictory),
                        "high_dli_reported_count_disagreements": sum(row["role"] == "validation" for row in restored),
                        "stage_v_chronology_exclusion_plants": len(chronology),
                        "stage_v_chronology_exclusion_groups": len({row["group"] for row in chronology}),
                        "foliage_pairs": summarize_population(foliage),
                        "high_dli_stage_v_foliage_pairs": sum(row["stage"] == "V" and row["role"] == "validation"
                                                            for row in foliage),
                        "foliage_without_discrepant_dry_totals": summarize_population(foliage_without_discrepancies)},
        "count_exclusions": excluded,
        "dry_mass_ambiguities": {"complete_component_and_total_rows": dry_totals,
                                 "absolute_disagreements_over_0_6_g": len(dry_disagreements),
                                 "maximum_absolute_disagreement_g": float(max(dry_disagreements.values())),
                                 "fruit_class_dw_above_paired_fw": dict(dry_label_disagreements)},
    }


def audit(source_dir, thermal_dir, archive_tool):
    git_pins = {}
    files = {name: pinned_blob(f"{DWARF}/{name}.json", BASE, git_pins) for name in SOURCES}
    exposure = json.loads(pinned_blob("research/wave4/model_correction/contracts/exposure-v1.json", EXPOSURE, git_pins))
    decision = json.loads(pinned_blob("examples/research/model_correction/leaf_count/decision.json", BASE, git_pins))
    pinned_blob("research/wave4/public_validation/contracts/dwarf.json",
                json.loads(files["details"])["contract"]["source_commit"], git_pins)
    topology = pinned_blob("core/src/sim/w4_plant.cpp", NATIVE, git_pins).decode("utf-8")
    sites, slots = legacy_topology(topology)
    eventual = len(sites) * slots
    manifest = json.loads(files["source_manifest"])
    plants, opening, climate = read_source(source_dir, manifest, archive_tool)
    timelines, runs, gross = saved_runs(thermal_dir, files["thermal_receipt"],
                                       json.loads(files["scenario_manifest"]), opening, climate, sites, slots)
    frozen = json.loads(files["details"])
    for case, timeline in timelines.items():
        require([{"day": day, "issued_fruit_slots": issued, "plant_age_degree_days": age}
                 for day, (issued, _, age) in enumerate(timeline)] == frozen["thermal_timelines"][case],
                f"Frozen timeline differs for {case}")
    counts = count_evidence(plants, opening, climate, timelines, frozen, json.loads(files["source_audit"]), eventual)
    old = next(row["result"] for row in decision["endpoints"] if row["id"] == "dwarf_standing_fruit_capacity")
    published = {row["group"]: row for row in old["counts_by_group"]}
    for row in counts["primary_crossings"] + counts["component_only_additional_crossings"]:
        recorded = published[row["group"]]
        for field, reconstructed in (
            ("issued_previous_sampling_next_midnight", "issued_previous_sampling_next_midnight"),
            ("component_only_n", "component_only_plants"),
            ("component_only_median_excess_next_midnight", "component_only_next_midnight_median_excess"),
        ):
            require(row[reconstructed] == recorded[field],
                    f"W4-74 {field} differs for {row['group']}")
    require(eventual == old["primary_crossings_fixed_inventory_sensitivity"]["maximum_issued_with_all_existing_slots_filled"]
            and [row["observed_median"] for row in counts["primary_crossings"]] ==
            old["primary_crossings_fixed_inventory_sensitivity"]["primary_group_standing_medians_above_that_ceiling"],
            "W4-74 fixed-inventory operands differ")
    require(all(row["initiated_trusses_previous_sampling_next_midnight"] == [len(sites)] * 3
                for row in counts["primary_crossings"]), "A primary crossing does not have the full fixed inventory")

    register = exposure["cohort_register"]
    cohorts = (register["dwarf"]["cohorts"] + register["hoogstraten_fruit"]["cohorts"]
               + [register["leuven_leaf"]] + register["agc_axiany"]["compartments"])
    ids = {row["cohort_id"] for row in cohorts}
    require(len(ids) == len(cohorts) and all(row["analyst_exposures"] and not row["prospective_eligible"]
                                            for row in cohorts)
            and not exposure["prospective_status"]["eligible_cohort_ids"], "Exposure classification changed")
    return {"schema_version": 1, "units": "fruit per plant unless specified", **counts,
            "legacy_topology": {"truss_sites_axis_rank": sorted(sites), "positions_per_truss": slots,
                                "eventual_capacity": eventual, "transplant_thermal_age_degree_days": 390},
            "native_readback": {"run_count": len(runs),
                                "snapshot_count": sum(spec["snapshot_count"] for spec in runs.values()),
                                "trial_2a_dark_lit_snapshot_pairs": len(timelines["trial-2a-thermal"]),
                                "trial_2a_gross_source_mg_ch2o": {
                                    "dark": gross["trial-2a-thermal"], "lit": gross["trial-2a-nominal-light-parity"]},
                                "cases": runs},
            "exposure": {"registered_cohorts": len(cohorts), "exposed_cohorts": len(ids), "new_blind_cohorts": 0,
                         "registered_cohort_ids": sorted(ids)},
            "provenance": {"dataset_doi": manifest["dataset_doi"], "dataset_license": manifest["dataset_license"],
                           "paper_doi": manifest["paper_doi"], "native_producer_revision": NATIVE,
                           "source_files": manifest["retained_files"], "verified_csv_members": len(manifest["members"]),
                           "git_blobs": git_pins}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True, help="Retained 4TU archive and source metadata directory")
    parser.add_argument("--thermal-dir", type=Path, required=True, help="Retained accepted dwarf bundle directory")
    parser.add_argument("--archive-tool", default="tar", help="bsdtar executable with 7z support")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Compare against the committed audit without writing")
    mode.add_argument("--out", type=Path, help="Write to a new file without replacing an existing artifact")
    args = parser.parse_args()
    try:
        payload = audit(args.source_dir, args.thermal_dir, args.archive_tool)
        data = (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")
        if args.check:
            require(Path(__file__).with_suffix(".json").read_bytes() == data, "Committed evidence audit differs")
        else:
            with args.out.open("xb") as output:
                output.write(data)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Evidence audit failed: {error}\n")


if __name__ == "__main__":
    main()
