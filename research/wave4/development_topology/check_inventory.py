"""Compare a prescribed-architecture result with an independently authored oracle."""

import argparse
import json
from pathlib import Path


APPEARANCE_KINDS = {"shoots": "appear_shoot", "nodes": "appear_node", "trusses": "appear_truss"}
ORGANS = tuple(APPEARANCE_KINDS)
EXIT_STATES = ("aborted", "shed", "removed", "harvested")
SET_STATES = ("green", "ripe", *EXIT_STATES)
UNSET_STATES = ("planned", "bud", "flower", "floral_aborted")


def require_equal(label, actual, expected):
    # JSON serialization preserves the distinction between true, 1, and 1.0.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError(f"{label}: expected {expected!r}, got {actual!r}")


def snapshot_from_frame(frame, planned_ids):
    states = {}
    for state, ids in frame["by_state"].items():
        if state not in (*SET_STATES, *UNSET_STATES, "unknown") or state == "planned":
            raise ValueError(f"unexpected explicit oracle state {state}")
        for position_id in ids:
            if position_id not in planned_ids or position_id in states:
                raise ValueError(f"invalid oracle position partition at {position_id}")
            states[position_id] = state
    return {
        **{organ: sorted(frame[organ]) for organ in ORGANS},
        "positions": [
            {"id": position_id, "state": states.get(position_id, "planned")}
            for position_id in sorted(planned_ids)
        ],
    }


def position_sets(snapshot):
    states = (*SET_STATES, *UNSET_STATES, "unknown")
    ids_by_state = {state: set() for state in states}
    for row in snapshot["positions"]:
        ids_by_state[row["state"]].add(row["id"])
    return ids_by_state


def ids_with_states(by_state, states):
    return set().union(*(by_state[state] for state in states))


def expected_summary(day, snapshot, opening_snapshot, complete):
    by_state = position_sets(snapshot)
    opening_by_state = position_sets(opening_snapshot)
    set_ids = ids_with_states(by_state, SET_STATES)
    opening_set_ids = ids_with_states(opening_by_state, SET_STATES)
    standing_ids = ids_with_states(by_state, ("green", "ripe"))
    opening_standing_ids = ids_with_states(opening_by_state, ("green", "ripe"))
    run_set_ids = set_ids - opening_set_ids
    opening_exits = {state: len(opening_by_state[state]) for state in EXIT_STATES}
    run_exits = {state: len(by_state[state] - opening_by_state[state]) for state in EXIT_STATES}
    lifetime_exits = {state: len(by_state[state]) for state in EXIT_STATES}
    for state in EXIT_STATES:
        require_equal(f"day {day} surviving opening {state}",
                      sorted(opening_by_state[state] & by_state[state]),
                      sorted(opening_by_state[state]))
    require_equal(f"day {day} frozen unknown positions", sorted(by_state["unknown"]),
                  sorted(opening_by_state["unknown"]))
    require_equal(f"day {day} run balance", len(standing_ids) + sum(run_exits.values()),
                  len(opening_standing_ids) + len(run_set_ids))
    require_equal(f"day {day} identified-set balance", len(set_ids),
                  len(standing_ids) + sum(lifetime_exits.values()))
    return {
        "day": day,
        **{f"appeared_{organ}": len(snapshot[organ]) for organ in ORGANS},
        "planned_capacity": len(snapshot["positions"]),
        "appeared_positions": len(snapshot["positions"]) - len(by_state["planned"]) - len(by_state["unknown"]),
        "planned_positions": len(by_state["planned"]),
        "unknown_positions": len(by_state["unknown"]),
        "buds": len(by_state["bud"]),
        "flowers": len(by_state["flower"]),
        "floral_aborted": len(by_state["floral_aborted"]),
        "attached_green": len(by_state["green"]),
        "attached_ripe": len(by_state["ripe"]),
        "standing": len(standing_ids),
        "never_issued": len(ids_with_states(by_state, UNSET_STATES)),
        "opening_standing": len(opening_standing_ids),
        "run_set": len(run_set_ids),
        "opening_known_exits": opening_exits,
        "run_exits": run_exits,
        "known_lifetime_set": len(set_ids),
        "lifetime_set": len(set_ids) if complete else None,
        "lifetime_exits": lifetime_exits if complete else None,
    }


def expected_ledger(scenario, oracle):
    transition_by_event = {}
    for group in oracle["ledger"]:
        for event_id in group["ids"]:
            if event_id in transition_by_event:
                raise ValueError(f"duplicate oracle event {event_id}")
            transition_by_event[event_id] = (group["before"], group["after"])
    rows = []
    for phase, events in (("opening", scenario["opening"]["events"]), ("run", scenario["events"])):
        for event in events:
            before, after = transition_by_event.pop(event["id"])
            rows.append({**event, "phase": phase, "before": before, "after": after})
    require_equal("unmatched oracle events", list(transition_by_event), [])
    return sorted(rows, key=lambda row: (row["day"], row["order"]))


def ledger_snapshot(opening_snapshot, run_ledger, day):
    # Treat a reported event as a row in a log. Group by identity and read
    # the last reported state at the checkpoint without applying transitions.
    last_state = {row["target_id"]: row["after"] for row in run_ledger if row["day"] <= day}
    return {
        **{
            organ: sorted(set(opening_snapshot[organ]) | {
                row["target_id"] for row in run_ledger
                if row["day"] <= day and row["kind"] == APPEARANCE_KINDS[organ]
            })
            for organ in ORGANS
        },
        "positions": [
            {"id": row["id"], "state": last_state.get(row["id"], row["state"])}
            for row in opening_snapshot["positions"]
        ],
    }


def check_result(scenario, oracle, result):
    require_equal("oracle scenario ID", oracle["scenario_id"], scenario["scenario_id"])
    for key in ("scenario_id", "start_day", "end_day", "schedule_provenance"):
        require_equal(key, result[key], scenario[key])
    require_equal("schema", result["schema"], "cropsim.prescribed_architecture.result.v1")
    expected_keys = (
        "schema", "scenario_id", "start_day", "end_day", "schedule_provenance", "provenance",
        "history", "opening_provenance", "opening", "opening_state", "closing_state", "daily", "ledger",
    )
    require_equal("result fields", sorted(result), sorted(expected_keys))
    provenance = [
        {**entry, "inputs": sorted(entry["inputs"])} if "inputs" in entry else entry
        for entry in sorted(scenario["provenance"], key=lambda row: row["id"])
    ]
    require_equal("provenance", result["provenance"], provenance)
    history = scenario["opening"]["history"]
    require_equal("opening history", result["history"], history)
    require_equal("opening provenance", result["opening_provenance"], scenario["opening"]["provenance"])
    hand_ledger = expected_ledger(scenario, oracle)
    require_equal("ledger size", len(result["ledger"]), len(hand_ledger))
    for actual_row, hand_row in zip(result["ledger"], hand_ledger):
        require_equal(f"ledger event {hand_row['id']}", actual_row, hand_row)

    planned_ids = {row["id"] for row in scenario["inventory"]["positions"]}
    snapshots = {}
    for frame in oracle["frames"]:
        snapshot = snapshot_from_frame(frame, planned_ids)
        for day in frame["days"]:
            if day in snapshots:
                raise ValueError(f"duplicate oracle checkpoint {day}")
            snapshots[day] = snapshot
    days = list(range(scenario["start_day"], scenario["end_day"] + 1))
    require_equal("oracle checkpoint days", list(snapshots), [None, *days])
    require_equal("result checkpoint days", [row["day"] for row in result["daily"]], days)

    opening_snapshot = snapshots[None]
    require_equal("opening inventory", result["opening_state"], opening_snapshot)
    require_equal("closing inventory", result["closing_state"], snapshots[days[-1]])
    opening = scenario["opening"]
    asserted_states = {row["id"]: row["state"] for row in opening["positions"]}
    asserted_opening = {
        **{organ: sorted(row["id"] for row in opening[organ]) for organ in ORGANS},
        "positions": [
            {"id": position_id, "state": asserted_states.get(position_id, "planned")}
            for position_id in sorted(planned_ids)
        ],
    }
    require_equal("declared opening inventory", asserted_opening, opening_snapshot)
    if history == "complete":
        all_planned = snapshot_from_frame({**dict.fromkeys(ORGANS, []), "by_state": {}}, planned_ids)
        prefix = [row for row in result["ledger"] if row["phase"] == "opening"]
        require_equal("opening inventory from ledger",
                      ledger_snapshot(all_planned, prefix, days[0] - 1), opening_snapshot)
    require_equal("opening summary", result["opening"],
                  expected_summary(None, opening_snapshot, opening_snapshot, history == "complete"))
    run_ledger = [row for row in result["ledger"] if row["phase"] == "run"]
    for day, actual in zip(days, result["daily"]):
        snapshot = snapshots[day]
        require_equal(f"day {day} inventory from result ledger", ledger_snapshot(opening_snapshot, run_ledger, day), snapshot)
        require_equal(f"day {day} inventory summary", actual,
                      expected_summary(day, snapshot, opening_snapshot, history == "complete"))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    try:
        scenario, oracle, result = map(read_json, (args.scenario, args.oracle, args.result))
        check_result(scenario, oracle, result)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"inventory check failed: {error}\n")
    print(f"Inventory matched hand-derived oracle for {scenario['scenario_id']}")


if __name__ == "__main__":
    main()
