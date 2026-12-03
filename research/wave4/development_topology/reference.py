"""Independent executable reference for the prescribed architecture v1 contract."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from typing import Any, NoReturn

INPUT_SCHEMA = "cropsim.prescribed_architecture.v1"
RESULT_SCHEMA = "cropsim.prescribed_architecture.result.v1"
MAX_BYTES = 16 * 1024 * 1024
MAX_DEPTH = 8
MAX_DAY = 4095
MAX_ORDER = 32767
MAX_EVENTS = 32768
MAX_PROVENANCE = 256
MAX_PROVENANCE_INPUTS = 32
ORGAN_LIMITS = {"shoots": 256, "nodes": 2048, "trusses": 2048, "positions": 4096}
PARENT_FIELDS = {
    "shoots": ("parent_node_id", "nodes"),
    "nodes": ("shoot_id", "shoots"),
    "trusses": ("node_id", "nodes"),
    "positions": ("truss_id", "trusses"),
}
EXITS = ("aborted", "shed", "removed", "harvested")
FLORAL = ("bud", "flower", "floral_aborted")
STANDING = ("green", "ripe")
OPENING_POSITION_STATES = (*FLORAL, *STANDING, *EXITS, "unknown")

# Event kinds are indexed by target class, allowed prior states and next state.
TRANSITIONS = {
    "appear_shoot": ("shoots", ("planned",), "appeared"),
    "appear_node": ("nodes", ("planned",), "appeared"),
    "appear_truss": ("trusses", ("planned",), "appeared"),
    "appear_position": ("positions", ("planned",), "bud"),
    "anthesis": ("positions", ("bud",), "flower"),
    "floral_abort": ("positions", ("bud", "flower"), "floral_aborted"),
    "set": ("positions", ("flower",), "green"),
    "ripen": ("positions", ("green",), "ripe"),
    "abort": ("positions", ("green",), "aborted"),
    "shed": ("positions", STANDING, "shed"),
    "remove": ("positions", STANDING, "removed"),
    "harvest": ("positions", STANDING, "harvested"),
}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_EVIDENCE = re.compile(r"[^\x00-\x1f\x7f]{1,1024}")
_SURROGATE = re.compile(r"[\ud800-\udfff]")
_JSON_MARK = re.compile(r'["\\{}\[\]]')
_INTEGER_TOKEN = re.compile(r"0|[1-9][0-9]*")


class ReferenceError(ValueError):
    """Invalid reference input or failed publication."""


def fail(context: str, message: str) -> NoReturn:
    raise ReferenceError(f"{context}: {message}")


def check_depth(text: str) -> None:
    """Scan JSON delimiters before json.loads constructs a recursive DOM."""
    depth = 0
    in_string = False
    escaped_through = -1
    for mark in _JSON_MARK.finditer(text):
        if mark.start() <= escaped_through:
            continue
        token = mark[0]
        if token == '"':
            in_string = not in_string
        elif in_string:
            if token == "\\":
                escaped_through = mark.start() + 1
        elif token in "{[":
            depth += 1
            if depth > MAX_DEPTH:
                fail("parse", f"container depth exceeds {MAX_DEPTH}")
        elif token in "}]":
            depth -= 1
            if depth < 0:
                fail("parse", "unexpected closing delimiter")


def integer_token(token: str) -> int:
    upper = str(MAX_ORDER)
    if len(token) > len(upper) or _INTEGER_TOKEN.fullmatch(token) is None:
        fail("parse", "integer token is outside the unsigned v1 lexical domain")
    if len(token) == len(upper) and token > upper:
        fail("parse", f"integer token exceeds {MAX_ORDER}")
    return int(token)


def reject_number(_token: str) -> None:
    fail("parse", "only unsigned integer tokens are permitted")


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = {}
    for key, value in pairs:
        if key in obj:
            fail("parse", f"duplicate object key {key[:80]!r}")
        obj[key] = value
    return obj


def check_scalars(value: Any) -> None:
    # Depth is already bounded. Iterate container contents without copying them.
    if isinstance(value, str):
        if _SURROGATE.search(value):
            fail("parse", "unpaired escaped surrogate")
    elif isinstance(value, dict):
        for key, child in value.items():
            check_scalars(key)
            check_scalars(child)
    elif isinstance(value, list):
        for child in value:
            check_scalars(child)


def parse(data: bytes) -> dict[str, Any]:
    """Parse input bytes using the contract's stricter UTF-8 and number domain."""
    if len(data) > MAX_BYTES:
        fail("parse", f"input exceeds {MAX_BYTES} bytes")
    if data.startswith(b"\xef\xbb\xbf") or b"\0" in data:
        fail("parse", "UTF-8 BOM and raw NUL are prohibited")
    try:
        # str input prevents the JSON decoder from guessing UTF-16 or UTF-32.
        text = data.decode("utf-8", errors="strict")
        check_depth(text)
        value = json.loads(
            text,
            object_pairs_hook=unique_object,
            parse_int=integer_token,
            parse_float=reject_number,
            parse_constant=reject_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        fail("parse", str(error))
    check_scalars(value)
    if not isinstance(value, dict):
        fail("envelope", "root must be an object")
    return value


def object_fields(value: Any, required: tuple[str, ...], context: str) -> dict:
    if not isinstance(value, dict):
        fail(context, "expected object")
    expected = set(required)
    if missing := expected.difference(value):
        fail(context, f"missing fields {sorted(missing)!r}")
    if extra := value.keys() - expected:
        first = min(extra)
        fail(context, f"unexpected field {first[:80]!r}")
    return value


def bounded_array(value: Any, minimum: int, maximum: int, context: str) -> list:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        fail(context, f"expected array with {minimum} to {maximum} entries")
    return value


def identifier(value: Any, context: str) -> str:
    if not isinstance(value, str) or _ID.fullmatch(value) is None:
        fail(context, "expected a 1–64 character ASCII ID")
    return value


def integer_field(value: Any, limit: int, context: str) -> int:
    if type(value) is not int or not 0 <= value <= limit:
        fail(context, f"expected an integer between 0 and {limit}")
    return value


def enum_field(value: Any, choices: Any, context: str) -> str:
    if not isinstance(value, str):
        fail(context, "expected a string")
    if value not in choices:
        fail(context, f"invalid value {value[:80]!r}")
    return value


def reference(value: Any, records: dict, context: str) -> str:
    name = identifier(value, context)
    if name not in records:
        fail(context, f"undeclared reference {name!r}")
    return name


def check_dependencies(dependencies: dict[str, list[str]], context: str) -> None:
    """Visit zero-dependency vertices first. Any residual component has a cycle."""
    remaining = {node: len(parents) for node, parents in dependencies.items()}
    children = defaultdict(list)
    for node, parents in dependencies.items():
        for parent in parents:
            children[parent].append(node)
    ready = deque(node for node, count in remaining.items() if count == 0)
    while ready:
        for child in children[ready.popleft()]:
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    if blocked := next((node for node, count in remaining.items() if count), None):
        fail(context, f"cyclic dependencies prevent ordering {blocked!r}")


def provenance_records(rows: list) -> dict:
    records = {}
    for index, row in enumerate(rows):
        context = f"envelope provenance[{index}]"
        fields = ("id", "kind", "source", "locator")
        if isinstance(row, dict) and row.get("kind") == "derived":
            fields += ("inputs",)
        object_fields(row, fields, context)
        name = identifier(row["id"], f"{context}.id")
        if name in records:
            fail(context, f"duplicate provenance ID {name!r}")
        kind = enum_field(
            row["kind"], ("synthetic", "user_prescribed", "measured", "derived"),
            f"{context}.kind",
        )
        for field in ("source", "locator"):
            value = row[field]
            if not isinstance(value, str) or _EVIDENCE.fullmatch(value) is None:
                fail(f"{context}.{field}", "expected 1–1024 scalar values without ASCII controls")
        record = dict(row)
        if kind == "derived":
            inputs = bounded_array(
                row["inputs"], 1, MAX_PROVENANCE_INPUTS, f"{context}.inputs",
            )
            ids = [identifier(item, f"{context}.inputs") for item in inputs]
            if len(set(ids)) != len(ids):
                fail(context, f"duplicate derived input for {name!r}")
            record["inputs"] = sorted(ids)
        records[name] = record
    return records


@dataclass(frozen=True)
class Organ:
    group: str
    parent: str | None


def inventory_records(inventory: dict, provenance: dict) -> dict[str, Organ]:
    organs = {}
    for group, rows in inventory.items():
        parent_field, _ = PARENT_FIELDS[group]
        for index, row in enumerate(rows):
            context = f"topology {group}[{index}]"
            object_fields(row, ("id", parent_field, "provenance"), context)
            name = identifier(row["id"], f"{context}.id")
            if name in organs:
                fail(context, f"duplicate organ ID {name!r}")
            reference(row["provenance"], provenance, f"{context}.provenance")
            parent = row[parent_field]
            if group != "shoots" or parent is not None:
                parent = identifier(parent, f"{context}.{parent_field}")
            organs[name] = Organ(group, parent)
    for name, organ in organs.items():
        if organ.parent is not None:
            parent = organs.get(organ.parent)
            _, parent_group = PARENT_FIELDS[organ.group]
            if parent is None or parent.group != parent_group:
                fail("topology", f"{name!r} requires an existing {parent_group} parent, got {organ.parent!r}")
    if sum(organ.parent is None for organ in organs.values()) != 1:
        fail("topology", "exactly one root shoot is required")
    return organs


def declared_opening(opening: dict, organs: dict[str, Organ], provenance: dict) -> dict[str, str]:
    states = {}
    for group in ORGAN_LIMITS:
        fields = ("id", "provenance")
        if group == "positions":
            fields += ("state",)
        for index, row in enumerate(opening[group]):
            context = f"opening {group}[{index}]"
            object_fields(row, fields, context)
            name = reference(row["id"], organs, f"{context}.id")
            if organs[name].group != group:
                fail(context, f"organ {name!r} is in the wrong opening array")
            if name in states:
                fail(context, f"duplicate opening ID {name!r}")
            reference(row["provenance"], provenance, f"{context}.provenance")
            if group == "positions":
                state = enum_field(row["state"], OPENING_POSITION_STATES, f"{context}.state")
                if state == "unknown" and opening["history"] == "complete":
                    fail(context, f"complete history cannot open {name!r} in unknown state")
            else:
                state = "appeared"
            states[name] = state
    for name in states:
        parent = organs[name].parent
        if parent is not None and states.get(parent) != "appeared":
            fail("opening", f"organ {name!r} requires its parent {parent!r} to be appeared")
    return {name: states.get(name, "planned") for name in organs}


def ordered_events(
    opening: dict, scenario: dict, organs: dict[str, Organ], provenance: dict,
) -> tuple[list[dict], list[dict]]:
    start = scenario["start_day"]
    end = scenario["end_day"]
    seen_ids = set()
    seen_keys = set()
    for phase, rows, first, last in (
        ("opening", opening["events"], 0, start - 1),
        ("run", scenario["events"], start, end),
    ):
        for index, row in enumerate(rows):
            context = f"{phase} event[{index}]"
            object_fields(row, ("id", "day", "order", "kind", "target_id", "provenance"), context)
            event_id = identifier(row["id"], f"{context}.id")
            context = f"{phase} event {event_id!r}"
            if event_id in seen_ids:
                fail(context, "duplicate event ID")
            seen_ids.add(event_id)
            day = integer_field(row["day"], MAX_DAY, f"{context}.day")
            order = integer_field(row["order"], MAX_ORDER, f"{context}.order")
            if not first <= day <= last:
                fail(context, f"day {day} is outside the {phase} window")
            key = (day, order)
            if key in seen_keys:
                fail(context, f"conflicting event key {key}")
            seen_keys.add(key)
            kind = enum_field(row["kind"], TRANSITIONS, f"{context}.kind")
            target = reference(row["target_id"], organs, f"{context}.target_id")
            if organs[target].group != TRANSITIONS[kind][0]:
                fail(context, f"event kind {kind!r} cannot target {target!r}")
            reference(row["provenance"], provenance, f"{context}.provenance")

    def key(event: dict) -> tuple[int, int]:
        return event["day"], event["order"]

    return sorted(opening["events"], key=key), sorted(scenario["events"], key=key)


@dataclass(frozen=True)
class ValidatedScenario:
    organs: dict[str, Organ]
    provenance: dict
    opening_states: dict[str, str]
    prefix: list[dict]
    run: list[dict]


def validate(scenario: dict) -> ValidatedScenario:
    object_fields(
        scenario,
        ("schema", "scenario_id", "start_day", "end_day", "provenance",
         "schedule_provenance", "inventory", "opening", "events"),
        "envelope",
    )
    if scenario["schema"] != INPUT_SCHEMA:
        fail("envelope schema", f"expected {INPUT_SCHEMA}")
    identifier(scenario["scenario_id"], "envelope scenario_id")
    start = integer_field(scenario["start_day"], MAX_DAY, "envelope start_day")
    end = integer_field(scenario["end_day"], MAX_DAY, "envelope end_day")
    if start > end:
        fail("envelope", "start_day exceeds end_day")
    inventory = object_fields(scenario["inventory"], tuple(ORGAN_LIMITS), "topology inventory")
    opening = object_fields(
        scenario["opening"], ("history", "provenance", *ORGAN_LIMITS, "events"), "opening",
    )
    history = enum_field(opening["history"], ("complete", "partial"), "opening history")
    for group, maximum in ORGAN_LIMITS.items():
        bounded_array(inventory[group], int(group == "shoots"), maximum, f"topology {group}")
        bounded_array(opening[group], 0, maximum, f"opening {group}")
    prefix = bounded_array(opening["events"], 0, MAX_EVENTS, "opening events")
    run = bounded_array(scenario["events"], 0, MAX_EVENTS, "run events")
    if len(prefix) + len(run) > MAX_EVENTS:
        fail("envelope events", f"combined event count exceeds {MAX_EVENTS}")
    if history == "partial" and prefix:
        fail("opening", "partial history requires an empty event prefix")

    rows = bounded_array(scenario["provenance"], 1, MAX_PROVENANCE, "envelope provenance")
    provenance = provenance_records(rows)
    reference(scenario["schedule_provenance"], provenance, "envelope schedule_provenance")
    reference(opening["provenance"], provenance, "opening provenance")
    prov_dependencies = {}
    for name, record in provenance.items():
        prov_dependencies[name] = [
            reference(dependency, provenance, f"envelope provenance {name!r} inputs")
            for dependency in record.get("inputs", [])
        ]
    organs = inventory_records(inventory, provenance)
    states = declared_opening(opening, organs, provenance)
    prefix, run = ordered_events(opening, scenario, organs, provenance)

    check_dependencies(prov_dependencies, "envelope provenance")
    organ_dependencies = {
        name: [] if organ.parent is None else [organ.parent] for name, organ in organs.items()
    }
    check_dependencies(organ_dependencies, "topology")
    return ValidatedScenario(organs, provenance, states, prefix, run)


class Inventory:
    """Reduce named states and increment independent event counters."""

    def __init__(self, organs: dict[str, Organ], states: dict[str, str]):
        self.organs = organs
        self.states = states.copy()
        self.counts = {group: Counter() for group in ORGAN_LIMITS}
        for name, state in states.items():
            self.counts[organs[name].group][state] += 1
        self.capacity = sum(self.counts["positions"].values())
        self.opening_standing = sum(self.counts["positions"][state] for state in STANDING)
        self.opening_exits = {state: self.counts["positions"][state] for state in EXITS}
        self.run_set = 0
        self.run_exits = dict.fromkeys(EXITS, 0)

    def apply(self, event: dict, phase: str) -> dict:
        name = event["target_id"]
        organ = self.organs[name]
        kind = event["kind"]
        before = self.states[name]
        _, allowed, after = TRANSITIONS[kind]
        context = f"{phase} event {event['id']!r} at ({event['day']}, {event['order']})"
        if before not in allowed:
            fail(context, f"{kind!r} cannot change {name!r} from {before!r}")
        if before == "planned" and organ.parent is not None and self.states[organ.parent] != "appeared":
            fail(context, f"{name!r} requires its parent {organ.parent!r} to be appeared")
        self.states[name] = after
        self.counts[organ.group][before] -= 1
        self.counts[organ.group][after] += 1
        if kind == "set":
            self.run_set += 1
        if after in self.run_exits:
            self.run_exits[after] += 1
        return {**event, "phase": phase, "before": before, "after": after}

    def census(self) -> dict:
        census = {group: [] for group in ORGAN_LIMITS}
        for name, state in sorted(self.states.items()):
            group = self.organs[name].group
            if group == "positions":
                census[group].append({"id": name, "state": state})
            elif state == "appeared":
                census[group].append(name)
        return census

    def summary(self, day: int | None, complete: bool) -> dict:
        positions = self.counts["positions"]
        # Partition actual state classes and compare against independent event totals.
        appeared = sum(positions[state] for state in (*FLORAL, *STANDING, *EXITS))
        planned = positions["planned"]
        unknown = positions["unknown"]
        standing = sum(positions[state] for state in STANDING)
        floral = sum(positions[state] for state in FLORAL)
        known_set = self.opening_standing + sum(self.opening_exits.values()) + self.run_set
        never_issued = planned + floral
        lifetime_exits = {state: self.opening_exits[state] + self.run_exits[state] for state in EXITS}
        identities = (
            standing == positions["green"] + positions["ripe"],
            self.capacity == appeared + planned + unknown,
            appeared == floral + known_set,
            self.capacity == never_issued + known_set + unknown,
            self.opening_standing + self.run_set == standing + sum(self.run_exits.values()),
            known_set == standing + sum(self.opening_exits.values()) + sum(self.run_exits.values()),
            not complete or known_set == standing + sum(lifetime_exits.values()),
            all(positions[state] == lifetime_exits[state] for state in EXITS),
        )
        if not all(identities):
            fail("ledger", f"inventory identity failed at day {day!r}")
        return {
            "day": day,
            "appeared_shoots": self.counts["shoots"]["appeared"],
            "appeared_nodes": self.counts["nodes"]["appeared"],
            "appeared_trusses": self.counts["trusses"]["appeared"],
            "planned_capacity": self.capacity,
            "appeared_positions": appeared,
            "planned_positions": planned,
            "unknown_positions": unknown,
            "buds": positions["bud"],
            "flowers": positions["flower"],
            "floral_aborted": positions["floral_aborted"],
            "attached_green": positions["green"],
            "attached_ripe": positions["ripe"],
            "standing": standing,
            "never_issued": never_issued,
            "opening_standing": self.opening_standing,
            "run_set": self.run_set,
            "opening_known_exits": self.opening_exits.copy(),
            "run_exits": self.run_exits.copy(),
            "known_lifetime_set": known_set,
            "lifetime_set": known_set if complete else None,
            "lifetime_exits": lifetime_exits if complete else None,
        }


def evaluate(data: bytes) -> dict:
    """Return one complete validated result, or raise ReferenceError."""
    scenario = parse(data)
    valid = validate(scenario)
    opening = scenario["opening"]
    complete = opening["history"] == "complete"
    ledger = []
    if complete:
        prefix = Inventory(valid.organs, dict.fromkeys(valid.organs, "planned"))
        for event in valid.prefix:
            ledger.append(prefix.apply(event, "opening"))
            prefix.summary(event["day"], complete=True)
        for name, expected in valid.opening_states.items():
            actual = prefix.states[name]
            if actual != expected:
                fail("opening", f"{name!r} declared {expected!r}, opening replay gives {actual!r}")

    run = Inventory(valid.organs, valid.opening_states)
    opening_state = run.census()
    opening_summary = run.summary(None, complete)
    daily = []
    events = iter(valid.run)
    event = next(events, None)
    for day in range(scenario["start_day"], scenario["end_day"] + 1):
        while event is not None and event["day"] == day:
            ledger.append(run.apply(event, "run"))
            run.summary(day, complete)
            event = next(events, None)
        daily.append(run.summary(day, complete))
    return {
        "schema": RESULT_SCHEMA,
        "scenario_id": scenario["scenario_id"],
        "start_day": scenario["start_day"],
        "end_day": scenario["end_day"],
        "history": opening["history"],
        "schedule_provenance": scenario["schedule_provenance"],
        "opening_provenance": opening["provenance"],
        "provenance": [valid.provenance[name] for name in sorted(valid.provenance)],
        "opening": opening_summary,
        "opening_state": opening_state,
        "closing_state": run.census(),
        "daily": daily,
        "ledger": ledger,
    }


def encode_result(result: dict) -> bytes:
    text = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (text + "\n").encode("utf-8")


def windows_attributes(path: Path) -> int | None:
    """Read Windows attributes without following reparse points."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    get_attributes = kernel.GetFileAttributesW
    get_attributes.argtypes = [wintypes.LPCWSTR]
    get_attributes.restype = wintypes.DWORD
    attributes = get_attributes(os.fspath(path))
    if attributes == 0xFFFFFFFF:
        error = ctypes.get_last_error()
        if error not in (2, 3):
            raise ctypes.WinError(error)
        return None
    return attributes


def check_output(path: Path, input_stat: os.stat_result) -> None:
    attributes = windows_attributes(path)
    if attributes is not None and attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        fail("publication", f"destination {str(path)!r} is a reparse point")
    try:
        target = path.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISREG(target.st_mode):
        fail("publication", f"destination {str(path)!r} must be a regular file")
    if os.path.samestat(target, input_stat):
        fail("publication", f"destination {str(path)!r} aliases the input")


def publish(path: Path, contents: bytes, input_stat: os.stat_result) -> None:
    """Write and close an exclusive sibling before atomic same-directory replace."""
    temporary = None
    try:
        check_output(path, input_stat)
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=".prescribed-", suffix=".tmp", dir=path.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            if stream.write(contents) != len(contents):
                fail("publication", "short write to temporary file")
            stream.flush()
            os.fsync(stream.fileno())
        check_output(path, input_stat)
        os.replace(temporary, path)
        temporary = None
    except OSError as error:
        fail("publication", str(error))
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                fail("publication", f"could not clean up temporary file {str(temporary)!r}: {error}")


def read_input(path: Path) -> tuple[bytes, os.stat_result]:
    try:
        with path.open("rb") as stream:
            input_stat = os.fstat(stream.fileno())
            if not stat.S_ISREG(input_stat.st_mode):
                fail("parse input", "expected a regular scenario file")
            return stream.read(MAX_BYTES + 1), input_stat
    except OSError as error:
        fail("parse input", str(error))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--out", type=Path, help="result file, defaults to stdout")
    args = parser.parse_args(argv)
    try:
        data, input_stat = read_input(args.scenario)
        result = evaluate(data)
        try:
            contents = encode_result(result)
        except (TypeError, ValueError) as error:
            fail("publication serialization", str(error))
        if args.out is None:
            try:
                if sys.stdout.buffer.write(contents) != len(contents):
                    fail("publication", "short write to stdout")
                sys.stdout.buffer.flush()
            except OSError as error:
                fail("publication stdout", str(error))
        else:
            publish(args.out, contents, input_stat)
    except ReferenceError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
