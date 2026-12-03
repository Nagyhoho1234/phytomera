"""Executable W4-86 fixture gate and commands for its frozen receipt."""
from __future__ import annotations

import argparse
import copy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = Path("research/wave4/development_topology")
FIXTURES = Path("examples/research/development_topology")
RESULTS = FIXTURES / "results/reference"
CONTRACT = Path("docs/science/W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md")
CONTRACT_REVISION = "357fa6733a6ff0560e512949df37af1d274f2da0"
FIXTURE_REVISION = "4c59ec14bb49a214799c2f1f1829bf112a391f11"
SCRIPTS = {
    "reference": MODULE / "reference.py",
    "oracle": MODULE / "check_inventory.py",
    "materializer": FIXTURES / "materialize_invalid.py",
}


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *(str(arg) for arg in args)],
        cwd=ROOT, capture_output=True, timeout=30, check=False,
    )


def success(process):
    assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")
    assert not process.stderr


def digest(data):
    return sha256(data).hexdigest()


def reversed_arrays(value):
    if isinstance(value, dict):
        return {key: reversed_arrays(item) for key, item in reversed(value.items())}
    if isinstance(value, list):
        return [reversed_arrays(item) for item in reversed(value)]
    return value


def case_matrix(scratch):
    valid_cases = {}
    outputs = {}
    for scenario_path in sorted((ROOT / FIXTURES).glob("*.scenario.json")):
        case = scenario_path.name.removesuffix(".scenario.json")
        scenario = FIXTURES / scenario_path.name
        oracle = FIXTURES / f"{case}.oracle.json"
        destination = scratch / f"{case}.result.json"
        invocation = (SCRIPTS["reference"], scenario, "--out", destination)

        process = run(*invocation)
        success(process)
        assert not process.stdout
        output = destination.read_bytes()
        outputs[case] = output

        success(run(SCRIPTS["oracle"], scenario, oracle, destination))
        success(run(*invocation))
        assert destination.read_bytes() == output

        original = (ROOT / scenario).read_bytes()
        shuffled = scratch / f"{case}.shuffled.json"
        shuffled.write_text(json.dumps(reversed_arrays(json.loads(original))), encoding="utf-8")
        success(run(SCRIPTS["reference"], shuffled, "--out", destination))
        assert json.loads(destination.read_bytes()) == json.loads(output)

        valid_cases[case] = {
            "scenario": scenario.as_posix(),
            "oracle": oracle.as_posix(),
            "result": (RESULTS / f"{case}.result.json").as_posix(),
            "input_sha256": digest(original),
            "oracle_sha256": digest((ROOT / oracle).read_bytes()),
            "output_sha256": digest(output),
            "independent_check": "pass",
            "replay": "byte-identical",
            "shuffled_replay": "parsed-equal",
        }

    assert len(valid_cases) == 7
    baseline = scratch / "one-set.result.json"
    assert baseline.read_bytes() == outputs["one-set"]
    stdout = run(SCRIPTS["reference"], FIXTURES / "one-set.scenario.json")
    success(stdout)
    assert stdout.stdout == outputs["one-set"]
    materializer = runpy.run_path(str(ROOT / SCRIPTS["materializer"]))
    invalid = scratch / "invalid.json"
    invalid_cases = {}
    for case, data in materializer["materialize_cases"](ROOT / FIXTURES):
        invalid.write_bytes(data)
        process = run(SCRIPTS["reference"], invalid, "--out", baseline)
        expected = case["expected"]
        context = {
            "envelope": ("envelope", "parse"),
            "bounds": ("envelope", "parse", "topology"),
        }.get(expected, (expected,))
        diagnostic = process.stderr.decode("utf-8").strip()
        assert process.returncode == 1, (case["id"], diagnostic)
        assert any(token in diagnostic for token in context), (case["id"], diagnostic)
        assert not process.stdout
        assert baseline.read_bytes() == outputs["one-set"]
        assert not list(scratch.glob(".prescribed-*.tmp"))
        if case.get("check_atomicity"):
            rejected_stdout = run(SCRIPTS["reference"], invalid)
            assert rejected_stdout.returncode == 1
            assert not rejected_stdout.stdout
            absent = scratch / "must-remain-absent.json"
            rejected_file = run(SCRIPTS["reference"], invalid, "--out", absent)
            assert rejected_file.returncode == 1
            assert not absent.exists()
        invalid_cases[case["id"]] = {
            "expected": expected,
            "exit_code": process.returncode,
            "input_sha256": digest(data),
            "diagnostic": diagnostic,
            "last_good_preserved": True,
        }
    assert len(invalid_cases) == 50
    return valid_cases, invalid_cases, outputs


def test_frozen_fixture_matrix(tmp_path):
    actual_valid, actual_invalid, outputs = case_matrix(tmp_path)
    receipt = json.loads((ROOT / RESULTS / "manifest.json").read_bytes())
    assert receipt["valid_cases"] == actual_valid
    for name, actual in actual_invalid.items():
        historical = receipt["invalid_cases"][name]
        # Contract allows wording to differ across Python versions.
        assert historical["diagnostic"]
        assert {k: v for k, v in actual.items() if k != "diagnostic"} == {
            k: v for k, v in historical.items() if k != "diagnostic"
        }
    assert set(receipt["invalid_cases"]) == set(actual_invalid)
    for name, output in outputs.items():
        assert (ROOT / RESULTS / f"{name}.result.json").read_bytes() == output
    for path, expected in receipt["artifact_sha256"].items():
        assert digest((ROOT / path).read_bytes()) == expected, path


@pytest.fixture
def reference_module(monkeypatch):
    name = "_prescribed_reference_under_test"
    spec = importlib.util.spec_from_file_location(name, ROOT / SCRIPTS["reference"])
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


def test_parse_and_lexical_limits(reference_module):
    reference = reference_module

    data = (ROOT / FIXTURES / "one-set.scenario.json").read_bytes()
    padded = data.ljust(reference.MAX_BYTES, b" ")
    assert reference.evaluate(padded) == reference.evaluate(data)
    with pytest.raises(reference.ReferenceError, match="exceeds"):
        reference.evaluate(padded + b" ")
    depth8 = b'{"a":' + b"[" * 7 + b'"{}[]\\""' + b"]" * 7 + b"}"
    assert reference.parse(depth8)
    depth9 = b'{"a":' + b"[" * 8 + b"0" + b"]" * 8 + b"}"
    with pytest.raises(reference.ReferenceError, match="depth"):
        reference.parse(depth9)

    invalid = (
        b'{"a":0,\0"b":0}',
        b'{"a":"\xed\xa0\x80"}',
        br'{"a":[{"x":0,"\u0078":1}]}',
        br'{"a":"\udfff"}',
        b'{"a":/* comment */1}',
        b'{"a":01}',
        b'{"a":NaN}',
        b'{"a":Infinity}',
        b'{"a":' + b"9" * 10_000 + b"}",
    )
    for sample in invalid:
        with pytest.raises(reference.ReferenceError, match="^parse"):
            reference.parse(sample)

    scenario = json.loads(data)
    evidence = scenario["provenance"][0]
    evidence["source"] = "\U0001f345" * 1024
    raw = json.dumps(scenario, ensure_ascii=False).encode("utf-8")
    escaped = json.dumps(scenario, ensure_ascii=True).encode("ascii")
    assert reference.evaluate(raw) == reference.evaluate(escaped)
    assert reference.evaluate(escaped)["provenance"][0]["source"] == evidence["source"]

    for source in (evidence["source"] + "x", "line\nbreak", "embedded\0control", "DEL\x7f"):
        evidence["source"] = source
        with pytest.raises(reference.ReferenceError, match=r"envelope .*\.source"):
            reference.evaluate(json.dumps(scenario).encode("utf-8"))
    scenario["scenario_id"] += "\n"
    with pytest.raises(reference.ReferenceError, match="envelope scenario_id"):
        reference.evaluate(json.dumps(scenario).encode("utf-8"))


def test_publication_preserves_input_alias_and_previous_result(tmp_path, monkeypatch, reference_module):
    reference = reference_module

    original = tmp_path / "input.json"
    data = (ROOT / FIXTURES / "one-set.scenario.json").read_bytes()
    original.write_bytes(data)
    alias = tmp_path / "hardlink.json"
    os.link(original, alias)
    folder = tmp_path / "directory"
    folder.mkdir()
    contents = reference.encode_result(reference.evaluate(data))
    identity = original.stat()

    symlink = tmp_path / "symlink.json"
    paths = [(original, "aliases"), (alias, "aliases"), (folder, "regular")]
    try:
        symlink.symlink_to(folder / "absent.json")
    except OSError as error:
        if os.name != "nt" or error.winerror not in (5, 1314):
            raise
        # The Windows privilege is optional. Verify the reparse-point gate with
        # injected attributes in sessions that cannot create native symlinks.
        with monkeypatch.context() as patch:
            patch.setattr(reference, "windows_attributes", lambda path: 0x400)
            with pytest.raises(reference.ReferenceError, match="reparse point"):
                reference.publish(symlink, contents, identity)
    else:
        paths.append((symlink, "reparse point|regular"))

    for target, diagnostic in paths:
        with pytest.raises(reference.ReferenceError, match=diagnostic):
            reference.publish(target, contents, identity)
    assert original.read_bytes() == data

    destination = tmp_path / "result.json"
    reference.publish(destination, contents, identity)

    def rejected_replace(temporary, output):
        assert Path(temporary).read_bytes() == contents + b"\n"
        assert Path(temporary).parent == output.parent
        raise PermissionError("test replacement failure")

    monkeypatch.setattr(reference.os, "replace", rejected_replace)
    with pytest.raises(reference.ReferenceError, match="publication: test replacement failure"):
        reference.publish(destination, contents + b"\n", identity)
    assert destination.read_bytes() == contents
    assert not list(tmp_path.glob(".prescribed-*.tmp"))


def test_maximum_inventory_and_active_lifecycle(tmp_path):
    scenario = json.loads((ROOT / FIXTURES / "one-set.scenario.json").read_bytes())
    scenario["start_day"] = 1
    scenario["end_day"] = 4095
    scenario["scenario_id"] = "limit-synthetic"
    prefix = scenario["opening"]["events"]
    scenario["events"] = []
    scenario["inventory"] = {name: [] for name in scenario["inventory"]}
    provenance = scenario["provenance"][0]["id"]
    inventory = scenario["inventory"]

    def declare(group, name, field, parent):
        inventory[group].append({"id": name, field: parent, "provenance": provenance})

    def event(rows, day, order, kind, target):
        rows.append({
            "id": f"e{day}-{order}", "day": day, "order": order, "kind": kind,
            "target_id": target, "provenance": provenance,
        })

    def appear(group, kind, name, field, parent):
        declare(group, name, field, parent)
        event(prefix, 0, len(prefix), kind, name)
        scenario["opening"][group].append({"id": name, "provenance": provenance})

    for i in range(256):
        appear("shoots", "appear_shoot", f"s{i:04}", "parent_node_id", f"n{i - 1:04}" if i else None)
        appear("nodes", "appear_node", f"n{i:04}", "shoot_id", f"s{i:04}")
    for i in range(256, 2048):
        appear("nodes", "appear_node", f"n{i:04}", "shoot_id", "s0255")
    for i in range(2048):
        appear("trusses", "appear_truss", f"t{i:04}", "node_id", f"n{i:04}")
    transitions = ("appear_position", "anthesis", "set", "ripen", "harvest")
    for i in range(4096):
        name = f"p{i:04}"
        declare("positions", name, "truss_id", f"t{i // 2:04}")
        for offset, kind in enumerate(transitions):
            event(scenario["events"], 1 + i // 2, i % 2 * len(transitions) + offset, kind, name)
    # Dense derived graph of 256 records, each with up to 32 backward edges.
    for i in range(1, 256):
        older = [provenance] + [f"prov{j:04}" for j in range(1, i)]
        scenario["provenance"].append({
            "id": f"prov{i:04}", "kind": "derived", "source": "synthetic limit check",
            "locator": f"record {i}", "inputs": older[-32:],
        })
    scenario["schedule_provenance"] = "prov0255"
    destination = tmp_path / "result.json"
    path = tmp_path / "limit.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    success(run(SCRIPTS["reference"], path, "--out", destination))
    result = json.loads(destination.read_bytes())
    assert len(result["daily"]) == 4095
    assert len(result["ledger"]) == 256 + 2048 + 2048 + 5 * 4096
    assert result["opening"]["planned_positions"] == 4096
    assert result["opening"]["appeared_shoots"] == 256
    assert result["opening"]["appeared_nodes"] == result["opening"]["appeared_trusses"] == 2048
    closing = result["daily"][-1]
    assert closing["day"] == 4095
    assert closing["lifetime_set"] == closing["lifetime_exits"]["harvested"] == 4096
    assert closing["standing"] == closing["never_issued"] == 0

    # Compare latest finite stress against the same valid topology without a run.
    root_only = copy.deepcopy(scenario)
    root_only["start_day"] = 0
    root_only["opening"]["events"] = []
    for group in root_only["inventory"]:
        root_only["opening"][group] = []
    root_only["events"] = []
    path.write_text(json.dumps(root_only), encoding="utf-8")
    success(run(SCRIPTS["reference"], path, "--out", destination))
    assert len(json.loads(destination.read_bytes())["daily"]) == 4096


def freeze(implementation_revision):
    source_paths = [
        CONTRACT, MODULE / "schema.json", MODULE / "__init__.py",
        SCRIPTS["reference"], SCRIPTS["oracle"], SCRIPTS["materializer"],
        FIXTURES / "invalid-cases.json", FIXTURES / "SHA256SUMS",
    ]
    for path in (MODULE / "__init__.py", SCRIPTS["reference"]):
        frozen = subprocess.check_output(
            ["git", "show", f"{implementation_revision}:{path.as_posix()}"], cwd=ROOT,
        )
        assert (ROOT / path).read_bytes() == frozen, f"{path} differs from pinned revision"
    with tempfile.TemporaryDirectory(prefix="cropsim-prescribed-gate-") as directory:
        valid, invalid, outputs = case_matrix(Path(directory))
    destination = ROOT / RESULTS
    destination.mkdir(parents=True, exist_ok=True)
    for case, entry in valid.items():
        source_paths.extend(Path(entry[key]) for key in ("scenario", "oracle", "result"))
        (ROOT / entry["result"]).write_bytes(outputs[case])
    receipt = {
        "schema": "cropsim.prescribed_architecture.reference_receipt.v1",
        "contract_revision": CONTRACT_REVISION,
        "fixture_revision": FIXTURE_REVISION,
        "implementation_revision": implementation_revision,
        "commands": {
            "reference": f"python {SCRIPTS['reference'].as_posix()} SCENARIO --out RESULT",
            "oracle": f"python {SCRIPTS['oracle'].as_posix()} SCENARIO ORACLE RESULT",
            "materializer": f"python {SCRIPTS['materializer'].as_posix()} TEMP_DIRECTORY",
            "reproduce_receipt": (
                f"python tests/test_prescribed_architecture_reference.py --freeze {implementation_revision}"
            ),
            "verify": "python -m pytest -q tests/test_prescribed_architecture_reference.py",
        },
        "artifact_sha256": {
            path.as_posix(): digest((ROOT / path).read_bytes()) for path in sorted(source_paths)
        },
        "valid_cases": valid,
        "invalid_cases": invalid,
    }
    text = json.dumps(receipt, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    (destination / "manifest.json").write_bytes(text.encode("utf-8"))
    print(f"Froze {len(valid)} valid results and {len(invalid)} rejected invocations")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", required=True, metavar="IMPLEMENTATION_REVISION")
    args = parser.parse_args()
    freeze(args.freeze)
