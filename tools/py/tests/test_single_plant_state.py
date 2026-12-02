"""Independent checks of the public v1 daily state and v2 checkpoint exports."""

import json
import math
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "data" / "single_plant" / "state"
CASES = [
    pytest.param(("tomato-managed", "fruit", "inflorescence", "harvest", "management_termination"), id="tomato"),
    pytest.param(("potato-safety", "tuber", "stolon", "tuber_initiation", "safety_limit"), id="potato"),
    pytest.param(("maize-maturity", "kernel", "ear", "silking_and_kernel_set", "physiological_maturity"), id="maize"),
]


@pytest.fixture(scope="module")
def native_cli():
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        pytest.skip("set CROPSIM_NATIVE_EXE to the native CLI under test")
    executable = Path(configured).resolve()
    assert executable.is_file(), f"native CLI is missing: {executable}"

    def run(source, output, day=None):
        command = [str(executable), "run", str(source), "--out", str(output), "--hash-every-day"]
        if day is not None:
            command.extend(("--days", str(day)))
        result = subprocess.run(
            command, cwd=output.parent, capture_output=True, encoding="utf-8", timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert result.returncode == 0, f"{command}\n{result.stderr[-3000:]}\n{result.stdout[-3000:]}"
        return json.loads(output.read_text(encoding="utf-8"))

    return run


@pytest.fixture(scope="module", params=CASES)
def trajectory(request, native_cli, tmp_path_factory):
    name, child, parent, boundary, reason = request.param
    source = FIXTURES / f"{name}.json"
    full = native_cli(source, tmp_path_factory.mktemp(name) / "continuous.json")
    return source, full, child, parent, boundary, reason


def test_daily_graph_identity_and_reproductive_parentage(trajectory):
    _, full, child_type, parent_type, _, _ = trajectory
    identities = {}
    exported = set()
    children = set()
    for day, frame in enumerate(full["frames"]):
        organs = {organ["id"]: organ for organ in frame["organs"]}
        assert len(organs) == len(frame["organs"]), f"duplicate ID on day {day}"
        assert identities.keys() <= organs.keys(), f"missing committed organ on day {day}"
        for organ_id, organ in organs.items():
            parent_id, birth, kind = organ["parent"], organ["birth_day"], organ["type"]
            assert organ_id > 0 and parent_id != organ_id
            if parent_id:
                assert parent_id in organs, f"missing parent {parent_id} of organ {organ_id} on day {day}"
                assert organs[parent_id]["birth_day"] <= birth
            if organ_id in identities:
                assert identities[organ_id] == (parent_id, birth, kind), f"changed identity of organ {organ_id}"
            else:
                assert birth == day, f"organ {organ_id} first appears on day {day} with birth {birth}"
                identities[organ_id] = (parent_id, birth, kind)
            if kind == child_type:
                assert parent_id in organs and organs[parent_id]["type"] == parent_type
                children.add(organ_id)

            flags = (organ["harvested"], organ["removed"])
            if organ_id in exported:
                assert any(flags), f"organ {organ_id} returned to the live graph on day {day}"
            if any(flags):
                exported.add(organ_id)

        # A parent can be born on the same day. Walking identities catches same-day cycles.
        for organ_id in organs:
            seen = set()
            current = organ_id
            while current:
                assert current not in seen, f"cycle through organ {current} on day {day}"
                seen.add(current)
                current = organs[current]["parent"]
    assert children, f"fixture must produce {child_type}"


def test_every_daily_dry_matter_balance_closes_against_organ_stocks(trajectory):
    _, full, _, _, _, reason = trajectory
    previous_stock = 0.0
    previous_fluxes = (0.0, 0.0, 0.0, 0.0, 0.0)
    for day, frame in enumerate(full["frames"]):
        metrics = frame["metrics"]
        live, removed, harvested = [], [], []
        for organ in frame["organs"]:
            mass = organ["dry_mass_g"]
            assert math.isfinite(mass) and mass >= -1e-10
            assert not (organ["removed"] and organ["harvested"])
            if organ["removed"]:
                removed.append(mass)
            elif organ["harvested"]:
                harvested.append(mass)
            else:
                live.append(mass)
        living, out_removed, out_harvest = map(math.fsum, (live, removed, harvested))
        assert metrics["dry_biomass_g"] == pytest.approx(living, rel=1e-10, abs=1e-9)
        assert metrics["removed_dry_g"] == pytest.approx(out_removed, rel=1e-10, abs=1e-9)
        assert metrics["harvest_dry_g"] == pytest.approx(out_harvest, rel=1e-10, abs=1e-9)

        seed, assimilation, respiration = (
            metrics[key] for key in ("seed_source_dry_g", "assimilated_dry_g", "respired_dry_g")
        )
        reserve = metrics["reserve_dry_g"]
        stock = math.fsum((living, reserve))
        fluxes = (seed, assimilation, respiration, out_removed, out_harvest)
        assert all(math.isfinite(value) and value >= -1e-10 for value in (*fluxes, reserve))
        assert math.fsum((seed, assimilation)) == pytest.approx(
            math.fsum((stock, respiration, out_removed, out_harvest)), rel=1e-10, abs=1e-9,
        ), f"cumulative dry-matter imbalance at day {day}"

        changes = [now - before for now, before in zip(fluxes, previous_fluxes, strict=True)]
        assert all(change >= -1e-9 for change in changes), f"cumulative flux regressed on day {day}"
        net_input = math.fsum((changes[0], changes[1], -changes[2], -changes[3], -changes[4]))
        assert stock - previous_stock == pytest.approx(net_input, rel=1e-10, abs=1e-9), f"imbalance at day {day}"
        previous_stock, previous_fluxes = stock, fluxes

    assert previous_fluxes[1] > 0, "fixture must assimilate dry matter after establishment"
    assert previous_fluxes[2] > 0, "fixture must incur respiration"
    if reason == "management_termination":
        assert previous_fluxes[3] > 0 and previous_fluxes[4] > 0, "tomato fixture must remove and harvest tissue"


def test_repeated_resume_crosses_event_once_and_preserves_terminal_meaning(trajectory, native_cli, tmp_path):
    source, full, _, _, boundary, reason = trajectory
    frames = full["frames"]
    terminal_day = full["last_day"]
    assert [frame["day"] for frame in frames] == list(range(terminal_day + 1))
    assert [frame["day"] for frame in frames if frame["lifecycle"]["terminal"]] == [terminal_day]
    first_boundary = next(frame["day"] for frame in frames if any(e["kind"] == boundary for e in frame["events"]))
    assert 1 < first_boundary < terminal_day - 1

    # Cross the chosen event one day at a time, then cross the terminal day from another saved prefix.
    for day in (first_boundary - 1, first_boundary, first_boundary + 1, terminal_day - 1, terminal_day):
        checkpoint = tmp_path / f"day-{day}.json"
        resumed = native_cli(source, checkpoint, day)
        assert resumed["last_day"] == day
        assert resumed["frames"] == frames[:day + 1]
        assert resumed["daily_hashes"] == full["daily_hashes"][:day + 1]
        # Every replay after the first checkpoint uses its embedded crop and parameters.
        resumed["run_spec"]["template"] = "missing-inputs/template.yaml"
        resumed["run_spec"]["paramset"] = "missing-inputs/paramset.yaml"
        checkpoint.write_text(json.dumps(resumed), encoding="utf-8")
        source = checkpoint

    terminal = native_cli(source, tmp_path / "replayed-terminal.json")
    for key in ("last_day", "frames", "snapshot", "daily_hashes", "continuation"):
        assert terminal[key] == full[key], key
    for key in ("template_hash", "used_parameters", "seed", "variants"):
        assert terminal["manifest"][key] == full["manifest"][key], key

    end = frames[-1]
    assert end["lifecycle"]["stop_reason"] == reason
    assert all(event["plant_terminated"] is False
               for frame in frames for event in frame["events"] if event["kind"] == "harvest")
    if reason == "physiological_maturity":
        assert end["lifecycle"]["physiological_maturity_day"] == terminal_day
        assert [event["kind"] for event in end["events"]].count("physiological_maturity") == 1
        assert end["events"][-1] == {
            "kind": "simulation_end", "reason": "physiological_maturity", "day": terminal_day,
            "plant_terminated": False,
        }
    else:
        assert end["events"][-1] == {"kind": reason, "day": terminal_day}


def test_resume_preserves_first_resolved_fallback_across_first_lateral_root(native_cli, tmp_path):
    source = FIXTURES / "maize-fallback-cache.json"
    continuous = native_cli(source, tmp_path / "continuous.json")
    frames = continuous["frames"]
    emergence = next(frame["day"] for frame in frames if any(e["kind"] == "emergence" for e in frame["events"]))
    first_lateral = next(
        organ for frame in frames for organ in frame["organs"] if organ["type"] == "root" and organ["parent"] != 0
    )
    lateral_day = first_lateral["birth_day"]
    assert emergence < lateral_day < continuous["last_day"]
    path = tmp_path / "before-lateral.json"
    prefix = native_cli(source, path, lateral_day - 1)
    assert prefix["resolved_template"]["phenology"]["simulation"]["root_depth_m"]["v"] is None
    selected_depth = prefix["manifest"]["used_parameters"]["root_depth_m"]["used_si_value"]
    assert math.isfinite(selected_depth) and selected_depth > 0

    resumed = native_cli(path, tmp_path / "resumed.json")
    laterals = [organ for organ in resumed["frames"][lateral_day]["organs"] if organ["id"] == first_lateral["id"]]
    assert laterals == [first_lateral]
    assert resumed["manifest"]["used_parameters"]["root_depth_m"]["used_si_value"] == selected_depth
    assert resumed["frames"] == frames
    assert resumed["daily_hashes"] == continuous["daily_hashes"]
    assert resumed["continuation"] == continuous["continuation"]


def test_genuine_legacy_checkpoint_reopens_at_its_original_advertised_budget(native_cli, tmp_path):
    archived = FIXTURES.parent / "baseline" / "weather-checkpoint-v2.json"
    original = json.loads(archived.read_text(encoding="utf-8"))
    assert "run_spec_version" not in original["run_spec"]
    historical_budget = original["manifest"]["state_bytes"]
    assert 1024 <= historical_budget < original["manifest"]["memory_budget_bytes"]
    day = original["last_day"]

    def assert_same_history(reopened):
        for key in ("last_day", "frames", "daily_hashes", "continuation"):
            assert reopened[key] == original[key], key

    untouched = native_cli(archived, tmp_path / "untouched.json", day)
    assert_same_history(untouched)

    # Measure the active build's charge from a fresh run of the same inputs.
    template = ROOT / "data" / "crops" / "tomato" / "tomato.yaml"
    source = original["run_spec"] | {
        "template_path": str(template),
        "paramset": "rx958_managed_reference",
        "environment": {"mode": "weather_file", "path": str(archived.with_name("weather.csv"))},
    }
    fresh_path = tmp_path / "fresh-spec.json"
    fresh_path.write_text(json.dumps(source), encoding="utf-8")
    live = native_cli(fresh_path, tmp_path / "live.json", day)
    assert_same_history(live)
    live_charge = live["manifest"]["state_bytes"]
    assert live_charge > 1024
    assert untouched["manifest"]["state_bytes"] == live_charge

    for label, budget in (("exact", live_charge), ("one-byte-short", live_charge - 1),
                          ("historical", historical_budget)):
        bounded = original | {
            "run_spec": original["run_spec"] | {"memory_budget_bytes": budget},
            "manifest": original["manifest"] | {"memory_budget_bytes": budget},
        }
        bounded_path = tmp_path / f"{label}.json"
        bounded_path.write_text(json.dumps(bounded), encoding="utf-8")
        output = tmp_path / f"{label}-reopened.json"
        if budget >= live_charge:
            reopened = native_cli(bounded_path, output, day)
            assert reopened["manifest"]["memory_budget_bytes"] == budget
            assert reopened["manifest"]["state_bytes"] == live_charge
            assert_same_history(reopened)
        else:
            executable = Path(os.environ["CROPSIM_NATIVE_EXE"]).resolve()
            result = subprocess.run(
                [str(executable), "run", str(bounded_path), "--days", str(day), "--out", str(output)],
                cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=120,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            assert result.returncode == 4, (label, result.returncode, result.stderr)
            assert "bundle exceeds day-store memory budget" in result.stderr, result.stderr
            assert not output.exists()
