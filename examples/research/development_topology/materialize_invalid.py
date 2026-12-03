"""Materialize the pinned W4-86 invalid cases for black-box CLI tests."""

import argparse
import json
from pathlib import Path


FIXTURE_DIR = Path(__file__).resolve().parent


def serialize(data):
    return (json.dumps(data, ensure_ascii=True) + "\n").encode("ascii")


def edit_document(document, edits):
    for edit in edits:
        container = document
        for key in edit["path"][:-1]:
            container = container[key]
        key = edit["path"][-1]
        action = edit["action"]
        if action == "replace":
            container[key] = edit["value"]
        elif action == "delete":
            del container[key]
        elif action == "append":
            container[key].append(edit["value"])
        elif action == "extend_to":
            entries = container[key]
            for i in range(len(entries), edit["length"]):
                entries.append({**edit["value"], "id": f"expanded-{i}"})
        else:
            raise ValueError(f"unknown invalid-case action {action}")


def case_bytes(case, fixture_dir):
    if "literal" in case:
        return case["literal"].encode("utf-8")
    if "hex" in case:
        return bytes.fromhex(case["hex"])
    base = fixture_dir / f"{case['base']}.scenario.json"
    data = base.read_bytes()
    if "pad_to" in case:
        return data.ljust(case["pad_to"], b" ")
    if "substitute_bytes" in case:
        old, new = (text.encode("ascii") for text in case["substitute_bytes"])
        if data.count(old) != 1:
            raise ValueError(f"non-unique raw edit in {case['id']}")
        return data.replace(old, new)
    scenario = json.loads(data)
    edit_document(scenario, case["edits"])
    return serialize(scenario)


def materialize_cases(fixture_dir=FIXTURE_DIR):
    cases = json.loads((fixture_dir / "invalid-cases.json").read_text(encoding="utf-8"))
    for case in cases:
        yield case, case_bytes(case, fixture_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="directory for newly generated invalid JSON files")
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    count = 0
    for case, data in materialize_cases():
        with (args.destination / f"{case['id']}.invalid.json").open("xb") as output:
            output.write(data)
        count += 1
    print(f"Materialized {count} invalid inputs")


if __name__ == "__main__":
    main()
