"""Replay, resource and crop parity checks through the public native CLI."""

import copy
import json
import math
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "tests/data/single_plant/event_acceptance/rx958-reference.json"
RIPE = 1 - 1e-9


@pytest.fixture(scope="module")
def native(tmp_path_factory):
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI under test")
    executable = Path(configured).resolve()
    assert executable.is_file(), f"native CLI is missing: {executable}"

    def run(source, day=None, *, reject=None):
        directory = tmp_path_factory.mktemp("management-cli")
        input_path = directory / "input.json"
        input_path.write_text(json.dumps(source), encoding="utf-8")
        output = directory / "output.json"
        command = [str(executable), "run", str(input_path), "--out", str(output), "--hash-every-day"]
        if day is not None:
            command.extend(("--days", str(day)))
        result = subprocess.run(
            command, cwd=directory, capture_output=True, encoding="utf-8", timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if reject is not None:
            assert result.returncode == 2, f"expected validation refusal, got {result.returncode}\n{result.stderr}"
            assert reject.lower() in result.stderr.lower(), result.stderr
            assert not output.exists()
            return None
        assert result.returncode == 0, f"{command}\n{result.stderr[-3000:]}\n{result.stdout[-3000:]}"
        return json.loads(output.read_text(encoding="utf-8"))

    return run


def reference_spec(variant="S"):
    source = json.loads(FIXTURE.read_text(encoding="utf-8"))
    source["template"] = str((FIXTURE.parent / source["template"]).resolve())
    source["variant"] = variant
    # day numbers and organ ids in these acceptance tests belong to the frozen version-1 architecture
    source["model_profile"] = {"id": {"S": "reduced-dm", "B": "botanical", "F": "fractal-anchored"}[variant], "version": 1}
    return source


def event(label, day, phase, action, organ_id=None):
    target = {"kind": "primary_shoot"} if organ_id is None else {"kind": "organ", "id": organ_id}
    return {"id": label, "day": day, "phase": phase, "action": action, "target": target}


def scheduled(source, events, **management):
    return source | {"management": {"events": events, **management}}


def by_id(frame):
    return {organ["id"]: organ for organ in frame["organs"]}


def live(organ):
    return not organ["harvested"] and not organ["removed"]


def is_foliage(organ):
    return organ["type"] in {"leaf", "cotyledon"}


def first_ripe(frames, excluded_truss=None):
    return next(
        (frame["day"], organ)
        for frame in frames for organ in frame["organs"]
        if organ["type"] == "fruit" and live(organ) and organ["maturity"] >= RIPE
        and organ["parent"] != excluded_truss
    )


def management_records(frame):
    return [record for record in frame["events"] if record["kind"] == "management"]


def approximately(expected):
    return pytest.approx(expected, rel=1e-10, abs=1e-9)


def per_organ_masses(organs):
    return [math.fsum(item[field] for item in organs) for field in ("mass_g", "dry_mass_g")]


def check_stocks(frames, variant):
    previous_stock = 0.0
    previous_fluxes = (0.0,) * 5
    for frame in frames:
        day = frame["day"]
        metrics = frame["metrics"]
        organs = frame["organs"]
        assert all(not (organ["removed"] and organ["harvested"]) for organ in organs)
        standing_wet, standing_dry = per_organ_masses([organ for organ in organs if live(organ)])
        harvested_wet, harvested_dry = per_organ_masses([organ for organ in organs if organ["harvested"]])
        _, removed_dry = per_organ_masses([organ for organ in organs if organ["removed"]])
        assert metrics["biomass_g"] == approximately(standing_wet), day
        assert metrics["dry_biomass_g"] == approximately(standing_dry), day
        assert metrics["harvest_g"] == approximately(harvested_wet), day
        assert metrics["harvest_dry_g"] == approximately(harvested_dry), day
        assert metrics["removed_dry_g"] == approximately(removed_dry), day

        seed, assimilated, respired, reserve = (
            metrics[key] for key in ("seed_source_dry_g", "assimilated_dry_g", "respired_dry_g", "reserve_dry_g")
        )
        if variant != "S":
            assert (seed, assimilated, respired, reserve) == (0, 0, 0, 0), day
            continue
        assert reserve >= -1e-9, day
        stock = math.fsum((standing_dry, reserve))
        assert math.fsum((seed, assimilated)) == approximately(
            math.fsum((stock, respired, harvested_dry, removed_dry))
        ), day
        fluxes = (seed, assimilated, respired, harvested_dry, removed_dry)
        seed_in, source_in, maintenance, harvested_out, removed_out = (
            value - prior for value, prior in zip(fluxes, previous_fluxes, strict=True)
        )
        assert min(seed_in, source_in, maintenance, harvested_out, removed_out) >= -1e-9, day
        assert stock - previous_stock == approximately(
            math.fsum((seed_in, source_in, -maintenance, -harvested_out, -removed_out))
        ), day
        previous_stock, previous_fluxes = stock, fluxes


def test_partial_opening_prune_changes_source_against_closing_prune_control(native):
    source = reference_spec() | {
        "environment": {
            "mode": "chamber", "temperature": 20, "par_mj_m2_day": 8.2, "radiation_mj_m2_day": 40,
            "ground_area_m2": .37, "water_stress": .85, "nitrogen_stress": .9,
        },
    }
    reference = native(source, 35)
    frames = reference["frames"]
    day = next(
        frame["day"] for frame in frames[23:]
        if any(organ["type"] == "leaf" and organ["birth_day"] == frame["day"] for organ in frame["organs"])
    )
    opening = frames[day - 1]
    live_foliage = [organ for organ in opening["organs"] if live(organ) and is_foliage(organ)]
    leaf = max((organ for organ in live_foliage if organ["type"] == "leaf"), key=lambda organ: organ["leaf_area_m2"])
    cotyledon = max(
        (organ for organ in live_foliage if organ["type"] == "cotyledon"), key=lambda organ: organ["leaf_area_m2"],
    )
    removed = {leaf["id"], cotyledon["id"]}
    events = [event(f"prune-{organ_id}", day, "start_of_day", "prune", organ_id) for organ_id in sorted(removed)]
    # Reverse the submission to verify numeric ordering independently of source calculations.
    start = native(scheduled(source, list(reversed(events))), day)
    end = native(scheduled(source, [entry | {"phase": "end_of_day"} for entry in events]), day)
    assert start["frames"][:-1] == end["frames"][:-1] == frames[:day]
    records = management_records(start["frames"][day])
    assert [record["target"]["id"] for record in records] == sorted(removed)
    for record in records:
        organ_id = record["target"]["id"]
        old = by_id(opening)[organ_id]
        assert record["affected_organ_ids"] == [organ_id]
        assert (record["fresh_mass_g"], record["dry_mass_g"]) == approximately((old["mass_g"], old["dry_mass_g"]))
        assert by_id(start["frames"][day])[organ_id]["removed"]
    assert any(
        organ["type"] == "leaf" and organ["birth_day"] == day and organ["leaf_area_m2"] > 0
        for organ in start["frames"][day]["organs"]
    )

    used = reference["manifest"]["used_parameters"]
    rue = used["assimilation_rue_g_mj"]["used_si_value"]
    extinction = used["light_extinction_coefficient"]["used_si_value"]
    respiration = used["maintenance_respiration_per_day"]["used_si_value"]
    open_metrics = opening["metrics"]
    fluxes = []
    for result, excluded in ((start, removed), (end, set())):
        foliage_area = math.fsum(organ["leaf_area_m2"] for organ in live_foliage if organ["id"] not in excluded)
        standing_dry = math.fsum(
            organ["dry_mass_g"] for organ in opening["organs"] if live(organ) and organ["id"] not in excluded
        )
        assert foliage_area > 0 and standing_dry > 0
        # Beer-Lambert interception driven by the explicit PAR and the tighter water multiplier.
        gross = -.37 * 8.2 * .85 * rue * math.expm1(-extinction * foliage_area / .37)
        expected_maintenance = min(open_metrics["reserve_dry_g"] + gross, standing_dry * respiration)
        assert expected_maintenance == standing_dry * respiration
        metrics = result["frames"][day]["metrics"]
        assert metrics["assimilated_dry_g"] - open_metrics["assimilated_dry_g"] == approximately(gross)
        assert metrics["respired_dry_g"] - open_metrics["respired_dry_g"] == approximately(expected_maintenance)
        fluxes.append(gross)
        check_stocks(result["frames"], "S")
    assert 0 < fluxes[0] < fluxes[1]
    for field in ("assimilated_dry_g", "respired_dry_g"):
        assert end["frames"][day]["metrics"][field] == frames[day]["metrics"][field]


@pytest.mark.parametrize("variant", ["F", "B", "S"])
def test_harvest_then_subtree_prune_books_only_remaining_organs(native, variant):
    source = reference_spec(variant)
    reference = native(source, 145)
    frames = reference["frames"]
    ripe_day, fruit = first_ripe(frames)
    truss = fruit["parent"]
    automatic_day, _ = first_ripe(frames, truss)
    prune_day = ripe_day + 1
    assert prune_day < automatic_day
    source["scenario"]["harvest"] = "remove_ripe"
    events = [
        event("remove-picked-truss", prune_day, "start_of_day", "prune", truss),
        event("pick-one", ripe_day, "end_of_day", "harvest", fruit["id"]),
    ]
    managed = native(scheduled(source, events, first_harvest_day=automatic_day), automatic_day + 1)
    frames = managed["frames"]
    harvest, = management_records(frames[ripe_day])
    prune, = management_records(frames[prune_day])
    assert harvest["affected_organ_ids"] == [fruit["id"]]
    assert (harvest["fresh_mass_g"], harvest["dry_mass_g"]) == approximately((fruit["mass_g"], fruit["dry_mass_g"]))
    assert harvest["dry_mass_g"] > 0
    dry_fraction = reference["manifest"]["used_parameters"]["fruit_dry_matter_fraction"]["used_si_value"]
    assert fruit["dry_mass_g"] == approximately(fruit["mass_g"] * dry_fraction)
    if variant in {"F", "B"}:
        assert fruit["mass_g"] == fruit["potential_mass_g"]
    else:
        assert fruit["mass_g"] < fruit["potential_mass_g"]
    opening = by_id(frames[ripe_day])
    # These are the direct truss descendants in this fixture, including the flower.
    child_ids = {organ["id"] for organ in opening.values() if organ["parent"] == truss}
    assert not any(organ["parent"] in child_ids for organ in opening.values())
    subtree = [organ for organ in opening.values() if truss in (organ["id"], organ["parent"]) and live(organ)]
    assert any(organ["type"] == "flower" for organ in subtree)
    assert any(organ["type"] == "fruit" and organ["maturity"] >= RIPE for organ in subtree)
    assert prune["affected_organ_ids"] == sorted(organ["id"] for organ in subtree)
    assert (prune["fresh_mass_g"], prune["dry_mass_g"]) == approximately(per_organ_masses(subtree))
    for frame in frames[prune_day:]:
        organs = by_id(frame)
        picked = organs[fruit["id"]]
        assert picked["harvested"] and not picked["removed"]
        assert picked["dry_mass_g"] == opening[fruit["id"]]["dry_mass_g"]
        for before in subtree:
            after = organs[before["id"]]
            assert after["removed"] and not after["harvested"]
            for field in ("parent", "birth_day", "mass_g", "dry_mass_g", "maturity"):
                assert after[field] == before[field]
        assert {organ["id"] for organ in organs.values() if organ["parent"] == truss} == {
            organ["id"] for organ in opening.values() if organ["parent"] == truss
        }
    automatic = [record for record in frames[automatic_day]["events"] if record["kind"] == "harvest"]
    assert len(automatic) == 1 and automatic[0]["mass_g"] > 0
    previous_picks = {organ["id"] for organ in frames[automatic_day - 1]["organs"] if organ["harvested"]}
    automatic_picks = [
        organ for organ in frames[automatic_day]["organs"] if organ["harvested"] and organ["id"] not in previous_picks
    ]
    assert automatic[0]["mass_g"] == approximately(math.fsum(organ["mass_g"] for organ in automatic_picks))
    assert frames[prune_day]["metrics"]["harvest_g"] == frames[ripe_day]["metrics"]["harvest_g"]
    assert managed["run_spec"]["management"]["events"] == events
    assert managed["manifest"]["resolved_inputs"]["management_events"] == events[::-1]
    check_stocks(frames, variant)


def test_scheduled_harvest_precedes_automatic_harvest_and_exports_the_target_once(native):
    source = reference_spec("B")
    reference = native(source, 145)
    day, fruit = first_ripe(reference["frames"])
    source["scenario"]["harvest"] = "remove_ripe"
    pick = event("pick-before-automatic", day, "end_of_day", "harvest", fruit["id"])
    managed = native(scheduled(source, [pick], first_harvest_day=day), day)
    frame = managed["frames"][day]
    scheduled_record, automatic_record = [
        record for record in frame["events"] if record["kind"] in {"management", "harvest"}
    ]
    siblings = [
        organ for organ in frame["organs"] if organ["harvested"] and organ["id"] != fruit["id"]
    ]
    assert siblings and scheduled_record["affected_organ_ids"] == [fruit["id"]]
    assert scheduled_record["fresh_mass_g"] == approximately(fruit["mass_g"])
    assert automatic_record["kind"] == "harvest"
    assert automatic_record["mass_g"] == approximately(math.fsum(organ["mass_g"] for organ in siblings))
    check_stocks(managed["frames"], "B")


def test_opening_prune_of_unopened_truss_prevents_births_there_only(native):
    source = reference_spec("B")
    reference = native(source, 90)
    day, fruit = next(
        (frame["day"], organ)
        for frame in reference["frames"] for organ in frame["organs"] if organ["type"] == "fruit"
    )
    opening = by_id(reference["frames"][day - 1])
    truss = opening[fruit["parent"]]
    assert truss["type"] == "inflorescence" and not truss["reproductive_started"]
    assert not any(organ["parent"] == truss["id"] for organ in opening.values())
    other_trusses = {organ["id"] for organ in opening.values()
                     if organ["type"] == "inflorescence" and organ["id"] != truss["id"]}
    assert other_trusses
    result = native(scheduled(source, [event("clip-before-birth", day, "start_of_day", "prune", truss["id"])]), 90)
    for frame in result["frames"][day:]:
        assert by_id(frame)[truss["id"]]["removed"]
        assert not any(organ["parent"] == truss["id"] for organ in frame["organs"])
    assert any(
        organ["type"] == "fruit" and organ["parent"] in other_trusses
        for organ in result["frames"][-1]["organs"]
    )


@pytest.mark.parametrize("when", ["before-first-cohort", "between-cohorts"])
def test_topping_arrests_nodes_and_resumes_through_surviving_cohort_harvest(native, when):
    source = reference_spec()
    reference = native(source, 145)
    truss_birth, first_truss = next(
        (frame["day"], organ)
        for frame in reference["frames"] for organ in frame["organs"] if organ["type"] == "inflorescence"
    )
    first_cohort = next(
        frame["day"] for frame in reference["frames"] if any(organ["type"] == "fruit" for organ in frame["organs"])
    )
    assert truss_birth + 1 < first_cohort
    top_day = truss_birth + 1 if when == "before-first-cohort" else first_cohort + 1
    top = event("arrest-apex", top_day, "start_of_day", "top")
    topped_reference = native(scheduled(source, [top]), 145)
    ripe_day, fruit = first_ripe(topped_reference["frames"])
    assert fruit["parent"] == first_truss["id"]
    assert top_day < ripe_day
    harvest = event("pick-ripe", ripe_day, "end_of_day", "harvest", fruit["id"])
    events = [harvest, top]
    start = scheduled(source, events) | {
        "scenario_info": {
            "id": "acceptance-cohort",
            "label": "Exploratory cohort management",
            "evidence": [{"path": "/management/events/0", "conf": "D", "note": "Targets the first ripe survivor."}],
        },
    }
    continuous = native(start, ripe_day + 1)
    frames = continuous["frames"]
    assert frames[:top_day] == reference["frames"][:top_day]
    assert frames[:ripe_day] == topped_reference["frames"][:ripe_day]
    topping, = management_records(frames[top_day])
    assert topping["affected_organ_ids"] == []
    assert (topping["fresh_mass_g"], topping["dry_mass_g"]) == (0, 0)
    assert continuous["run_spec"]["management"]["events"] == events
    assert continuous["run_spec"]["scenario_info"] == start["scenario_info"]
    assert continuous["manifest"]["resolved_inputs"]["management_events"] == events[::-1]
    opening = by_id(frames[top_day - 1])
    remaining_trusses = {organ["id"] for organ in opening.values() if organ["type"] == "inflorescence"}
    for frame in frames[top_day:]:
        assert frame["metrics"]["leaf_count"] == frames[top_day - 1]["metrics"]["leaf_count"]
        assert not frame["lifecycle"]["terminal"]
        assert all(
            organ["id"] in opening for organ in frame["organs"]
            if organ["type"] == "stem" and organ["parent"] == 0
        )
    finishing_organs = frames[-1]["organs"]
    assert any(
        organ["type"] == "fruit" and organ["birth_day"] > top_day and organ["parent"] in remaining_trusses
        for organ in finishing_organs
    )
    picked = by_id(frames[-1])[fruit["id"]]
    assert picked["harvested"] and picked["maturity"] >= RIPE
    assert [record["id"] for frame in frames for record in management_records(frame)] == ["arrest-apex", "pick-ripe"]
    check_stocks(frames, "S")

    # Cross each event from a saved prefix immediately before, on and after execution.
    for target in (top_day - 1, top_day, top_day + 1, ripe_day - 1, ripe_day, ripe_day + 1):
        prefix = native(start, target)
        assert prefix["format"] == "cropsim-run-3"
        assert prefix["frames"] == frames[:target + 1]
        assert prefix["daily_hashes"] == continuous["daily_hashes"][:target + 1]
        assert prefix["continuation"]["management"]["next_event"] == sum(entry["day"] <= target for entry in events)
        assert prefix["continuation"]["management"]["primary_shoot_topped"] is (target >= top_day)
        assert prefix["continuation"]["management"]["schedule_hash"] == (
            continuous["continuation"]["management"]["schedule_hash"]
        )
        # A resumed prefix must use embedded parameters, even after its original paths disappear.
        prefix["run_spec"]["template"] = "missing-inputs/template.yaml"
        prefix["run_spec"]["paramset"] = "missing-inputs/paramset.yaml"
        start = prefix
    assert start["continuation"] == continuous["continuation"]
    assert start["manifest"]["used_parameters"] == continuous["manifest"]["used_parameters"]


def test_cross_phase_same_day_conflicts_and_repeated_topping_refuse(native):
    source = reference_spec()
    reference = native(source, 145)
    day, fruit = first_ripe(reference["frames"])
    truss = fruit["parent"]
    leaf = next(
        organ for organ in reference["frames"][day - 1]["organs"] if organ["type"] == "leaf" and live(organ)
    )
    harvest = event("late-fruit", day, "end_of_day", "harvest", fruit["id"])
    prune = event("early-truss", day, "start_of_day", "prune", truss)
    native(scheduled(source, [harvest]), day)
    native(scheduled(source, [prune]), day)
    native(scheduled(source, [harvest, prune]), day, reject="subtree pruned")
    native(scheduled(source, [
        event("close", day, "end_of_day", "prune", leaf["id"]),
        event("open", day, "start_of_day", "prune", leaf["id"]),
    ]), day, reject="duplicate same-day target")
    native(scheduled(source, [
        event("topped-later", day + 1, "start_of_day", "top"),
        event("topped-earlier", day, "start_of_day", "top"),
    ]), day, reject="topped once")
    native(scheduled(source, [
        event("same-id", day, "start_of_day", "prune", leaf["id"]),
        event("same-id", day + 1, "end_of_day", "harvest", fruit["id"]),
    ]), day, reject="duplicate event identifier")


@pytest.fixture(scope="module")
def checkpoint(native):
    source = reference_spec()
    reference = native(source, 31)
    opening = reference["frames"][-1]
    leaf = next(organ for organ in opening["organs"] if organ["type"] == "leaf" and live(organ))
    day = opening["day"] + 1
    events = [
        event("prune-opening-leaf", day, "start_of_day", "prune", leaf["id"]),
        event("top-existing-stem", day, "start_of_day", "top"),
    ]
    return native(scheduled(source, events), day + 1), day, leaf["id"]


def test_identical_reordered_plan_reopens_without_reinterpreting_history(native, checkpoint):
    saved, day, _ = checkpoint
    unchanged = native(saved, day + 2)
    reordered = copy.deepcopy(saved)
    reordered["run_spec"]["management"]["events"].reverse()
    resumed = native(reordered, day + 2)
    for key in ("frames", "daily_hashes", "continuation"):
        assert resumed[key] == unchanged[key], key
    assert resumed["run_spec"]["management"]["events"] == reordered["run_spec"]["management"]["events"]


@pytest.mark.parametrize("mutation, diagnostic", [
    ("cursor", "next_event"),
    ("topping-flag", "primary_shoot_topped"),
    ("schedule", "schedule_hash"),
    ("event-mass", "management history"),
    ("record-float-id", "management history"),
    ("missing-effect", "management history"),
    ("resurrected-leaf", "inactive tissue"),
    ("harvest-ledger", "/continuation/cumulative_harvest"),
    ("removed-ledger", "ledger does not match organ stocks"),
    ("manifest-plan", "/manifest/resolved_inputs/management_events"),
    ("incompatible-codec", "run_spec_version"),
    ("downgraded-history", "cropsim-run-2 cannot contain versioned management"),
])
def test_replay_rejects_corrupted_plan_history_and_continuation(native, checkpoint, mutation, diagnostic):
    saved, day, leaf = checkpoint
    edited = copy.deepcopy(saved)
    continuation = edited["continuation"]
    records = edited["frames"][day]["events"]
    match mutation:
        case "cursor":
            continuation["management"]["next_event"] -= 1
        case "topping-flag":
            continuation["management"]["primary_shoot_topped"] = False
        case "schedule":
            edited["run_spec"]["management"]["events"][0]["id"] = "edited-leaf"
        case "event-mass":
            next(record for record in records if record.get("id") == "prune-opening-leaf")["dry_mass_g"] += 1
        case "record-float-id":
            record = next(record for record in records if record.get("id") == "prune-opening-leaf")
            record["target"]["id"] = float(leaf)
        case "missing-effect":
            records[:] = [record for record in records if record.get("id") != "prune-opening-leaf"]
        case "resurrected-leaf":
            frame = edited["frames"][day + 1]
            organ = by_id(frame)[leaf]
            organ["removed"] = False
            # Keep the independent stock identities intact while reinstating inactive tissue.
            frame["metrics"]["removed_dry_g"] -= organ["dry_mass_g"]
            frame["metrics"]["dry_biomass_g"] += organ["dry_mass_g"]
            frame["metrics"]["biomass_g"] += organ["mass_g"]
            frame["metrics"]["fresh_biomass_g"] += organ["mass_g"]
        case "harvest-ledger":
            continuation["cumulative_harvest"] += 123
        case "removed-ledger":
            edited["frames"][day]["metrics"]["removed_dry_g"] += 1
        case "manifest-plan":
            edited["manifest"]["resolved_inputs"]["management_events"].reverse()
        case "incompatible-codec":
            edited["format"] = "cropsim-run-2"
        case "downgraded-history":
            edited["format"] = "cropsim-run-2"
            edited["run_spec"]["run_spec_version"] = 1
            del edited["run_spec"]["management"]["events"]
            del continuation["management"]
            del edited["manifest"]["resolved_inputs"]["management_events"]
    native(edited, day + 2, reject=diagnostic)


def test_event_target_rejects_integral_json_float(native):
    source = reference_spec()
    prefix = native(source, 18)
    leaf = next(organ for organ in prefix["frames"][-1]["organs"] if organ["type"] == "leaf" and live(organ))
    trim = event("fractionally-typed-target", 19, "start_of_day", "prune", float(leaf["id"]))
    native(scheduled(source, [trim]), 19, reject="/management/events/0/target/id")


@pytest.mark.parametrize("crop,paramset", [
    ("tomato", "rx958_managed_reference"), ("potato", "bintje"), ("maize", "modern_hybrid"),
])
@pytest.mark.parametrize("variant", ["F", "B", "S"])
def test_eventless_v2_keeps_retained_crop_and_variant_hashes(native, crop, paramset, variant):
    template = ROOT / f"data/crops/{crop}/{crop}.yaml"
    source = {"template": str(template), "paramset": paramset, "seed": 2**64 - 1, "variant": variant}
    v1 = native(source | {"run_spec_version": 1})
    v2_input = source | {"run_spec_version": 2}
    if variant != "B":
        v2_input = scheduled(v2_input, [])
    v2 = native(v2_input)
    assert v1["format"] == "cropsim-run-2" and v2["format"] == "cropsim-run-3"
    assert v2["manifest"]["resolved_inputs"]["management_events"] == []
    for key in ("last_day", "daily_hashes", "snapshot", "frames"):
        assert v2[key] == v1[key], key
    assert v2["manifest"]["used_parameters"] == v1["manifest"]["used_parameters"]
    continuation = v2["continuation"].copy()
    management = continuation.pop("management")
    assert management["next_event"] == 0 and management["primary_shoot_topped"] is False
    assert continuation == v1["continuation"]
