"""Independent CLI boundary checks for the W4 prescribed architecture module."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time


def encoded(document):
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def seed():
    def organ(identity, **parent):
        return {"id": identity, "provenance": "p", **parent}

    return {
        "schema": "cropsim.prescribed_architecture.v1",
        "scenario_id": "engineering-1",
        "start_day": 0,
        "end_day": 2,
        "provenance": [{"id": "p", "kind": "synthetic", "source": 'Review \U0001f331 \"[{\\\"', "locator": "v1"}],
        "schedule_provenance": "p",
        "inventory": {
            "shoots": [organ("root", parent_node_id=None)],
            "nodes": [organ("node", shoot_id="root")],
            "trusses": [organ("truss", node_id="node")],
            "positions": [organ("fruit", truss_id="truss")],
        },
        "opening": {
            "history": "partial",
            "provenance": "p",
            "shoots": [organ("root")],
            "nodes": [organ("node")],
            "trusses": [organ("truss")],
            "positions": [organ("fruit", state="flower")],
            "events": [],
        },
        "events": [
            {"id": "set", "day": 0, "order": 0, "kind": "set", "target_id": "fruit", "provenance": "p"},
            {"id": "ripe", "day": 1, "order": 0, "kind": "ripen", "target_id": "fruit", "provenance": "p"},
        ],
    }


def dense_graph(document):
    """Compose a maximum-shoot chain and a shared-subpath derivation DAG."""
    first = document["provenance"][0]
    document["provenance"] = [first] + [
        {"id": f"p{i:03}", "kind": "derived", "source": "Synthetic graph", "locator": "review",
         "inputs": ["p" if j == 0 else f"p{j:03}" for j in range(max(0, i - 32), i)]}
        for i in range(1, 256)
    ]
    document["provenance"].reverse()
    document["schedule_provenance"] = "p255"
    for i in range(1, 256):
        parent = "node" if i == 1 else f"n{i-1:03}"
        shoot, node = f"s{i:03}", f"n{i:03}"
        document["inventory"]["shoots"].append({"id": shoot, "parent_node_id": parent, "provenance": "p"})
        document["inventory"]["nodes"].append({"id": node, "shoot_id": shoot, "provenance": "p"})
        document["opening"]["shoots"].append({"id": shoot, "provenance": "p"})
        document["opening"]["nodes"].append({"id": node, "provenance": "p"})
    for block in ("inventory", "opening"):
        document[block]["shoots"].reverse()
        document[block]["nodes"].reverse()
    return document


def stress_scenario():
    """Use all daily slots and organ bounds with the maximum legal event count."""
    document = seed()
    document["scenario_id"] = "engineering-stress"
    document["end_day"] = 4095
    inventory = {name: [] for name in document["inventory"]}
    document["inventory"] = inventory
    document["opening"].update({name: [] for name in inventory}, history="complete")
    events = []
    document["events"] = events

    def add_organ(group, identity, **parent):
        inventory[group].append({"id": identity, "provenance": "p", **parent})

    def event(day, kind, target):
        events.append({"id": f"e{len(events):05}", "day": day, "order": len(events),
                       "kind": kind, "target_id": target, "provenance": "p"})

    for i in range(256):
        shoot, node = f"s{i:04}", f"n{i:04}"
        add_organ("shoots", shoot, parent_node_id=None if i == 0 else f"n{i-1:04}")
        add_organ("nodes", node, shoot_id=shoot)
        event(0, "appear_shoot", shoot)
        event(0, "appear_node", node)
    for i in range(256, 2048):
        node = f"n{i:04}"
        add_organ("nodes", node, shoot_id=f"s{i % 256:04}")
        event(0, "appear_node", node)
    for i in range(2048):
        truss = f"t{i:04}"
        add_organ("trusses", truss, node_id=f"n{i:04}")
        event(0, "appear_truss", truss)
    for i in range(4096):
        position = f"f{i:04}"
        add_organ("positions", position, truss_id=f"t{i // 2:04}")
        event(0, "appear_position", position)
        event(1, "anthesis", position)
        event(2, "set", position)
        event(3, "ripen", position)
        event(4095, "harvest", position)
    return document


def invalid_cases(document):
    data = encoded(document)
    escaped_id = b'"engineering-1"'
    yield "raw-nul-trailer", data + b"\x00 trailing"
    yield "embedded-nul", data.replace(b"engineering-1", b"engineer\x00ing-1", 1)
    yield "bom", b"\xef\xbb\xbf" + data
    yield "invalid-utf8", data.replace(b"engineering-1", b"e\xc0\xaf", 1)
    yield "escaped-unpaired-high-surrogate", data.replace(escaped_id, br'"\uD800"', 1)
    yield "escaped-unpaired-low-surrogate", data.replace(escaped_id, br'"\uDC00"', 1)
    yield "duplicate-decoded-key", data.replace(b'"start_day":0', br'"start_day":0,"start_d\u0061y":0', 1)
    yield "duplicate-nested-key", data.replace(b'"id":"fruit"', b'"id":"fruit","id":"fruit"', 1)
    yield "non-ascii-id", data.replace(escaped_id, br'"\u00E9"', 1)
    yield "trailing-newline-id", data.replace(escaped_id, br'"r\n"', 1)
    yield "escaped-nul-id", data.replace(escaped_id, br'"r\u0000"', 1)
    yield "float-day", data.replace(b'"start_day":0', b'"start_day":0.0', 1)
    yield "exponent-day", data.replace(b'"start_day":0', b'"start_day":0e0', 1)
    yield "boolean-day", data.replace(b'"start_day":0', b'"start_day":false', 1)
    yield "nonfinite-number", data.replace(b'"start_day":0', b'"start_day":NaN', 1)
    yield "signed-zero-day", data.replace(b'"start_day":0', b'"start_day":-0', 1)
    yield "huge-integer", data.replace(b'"start_day":0', b'"start_day":' + b"9" * 5000, 1)
    yield "structural-depth", b'{"nested":' + b"[" * 10000 + b"0" + b"]" * 10000 + b"}"
    yield "above-byte-limit", data.ljust(16 * 1024 * 1024 + 1, b" ")
    changed = copy.deepcopy(document)
    changed["events"].append({**document["events"][0], "id": "late", "day": 2, "order": 0})
    yield "late-second-set", encoded(changed)
    changed = copy.deepcopy(document)
    changed["provenance"][0]["source"] = "\U0001f331" * 1025
    yield "too-many-unicode-scalars", encoded(changed)
    changed = dense_graph(copy.deepcopy(document))
    # The attachment at s001 loops back through the node on s255.
    changed["inventory"]["shoots"][-2]["parent_node_id"] = "n255"
    yield "deep-shoot-cycle", encoded(changed)
    changed = dense_graph(copy.deepcopy(document))
    changed["provenance"][-2]["inputs"] += ["p255"]
    yield "deep-source-cycle", encoded(changed)


def result_document(data):
    def unique_keys(pairs):
        value = dict(pairs)
        assert len(value) == len(pairs), "duplicate object keys in result"
        return value

    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)


def canonical_json(data):
    return json.dumps(result_document(data), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def run_stress(argv, root):
    import psutil

    source, target = root / "stress-input.json", root / "stress-output.json"
    source.write_bytes(encoded(stress_scenario()))
    args = [arg.replace("{input}", str(source)).replace("{output}", str(target)) for arg in argv]
    started = time.perf_counter()
    sampled_peak = 0
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as runner:
        process = psutil.Process(runner.pid)
        while runner.poll() is None:
            if time.perf_counter() - started > 60:
                runner.kill()
                raise TimeoutError("stress scenario exceeded 60 seconds")
            resident = 0
            try:
                members = [process, *process.children(recursive=True)]
            except psutil.NoSuchProcess:
                break
            for member in members:
                try:
                    resident += member.memory_info().rss
                except psutil.NoSuchProcess:
                    pass
            sampled_peak = max(sampled_peak, resident)
            time.sleep(0.01)
        stdout, stderr = runner.communicate()
        assert runner.returncode == 0, (runner.returncode, stdout, stderr)
    elapsed = time.perf_counter() - started
    output = target.read_bytes()
    result = result_document(output)
    rows = result["daily"]
    assert len(rows) == 4096
    assert len(result["ledger"]) == 24832
    assert rows[0]["appeared_shoots"] == 256 and rows[0]["appeared_nodes"] == 2048
    assert rows[0]["appeared_trusses"] == 2048 and rows[0]["buds"] == 4096
    assert rows[1]["flowers"] == rows[2]["attached_green"] == rows[3]["attached_ripe"] == 4096
    assert rows[-2]["standing"] == rows[-1]["lifetime_set"] == rows[-1]["lifetime_exits"]["harvested"] == 4096
    assert rows[-1]["standing"] == 0
    assert [row["day"] for row in rows] == list(range(4096))
    frozen = {key: value for key, value in rows[3].items() if key != "day"}
    assert all({key: value for key, value in row.items() if key != "day"} == frozen for row in rows[4:-1])
    print(f"PASS stress 4096 days, 8448 identities, 24832 events in {elapsed:.3f}s, "
          f"sampled peak aggregate RSS {sampled_peak / (1024 * 1024):.1f} MiB; {len(output)} output bytes; "
          f"SHA-256={sha256(output)}; canonical JSON SHA-256={sha256(canonical_json(output))}")


def run_checks(argv, stress):
    assert any("{input}" in arg for arg in argv), "missing {input} placeholder"
    assert any("{output}" in arg for arg in argv), "missing {output} placeholder"
    with tempfile.TemporaryDirectory(prefix="w4-architecture-review-") as temp:
        root = Path(temp)
        source, target = root / "input.json", root / "output.json"

        def run(data, output=target):
            source.write_bytes(data)
            args = [arg.replace("{input}", str(source)).replace("{output}", str(output)) for arg in argv]
            return subprocess.run(args, capture_output=True, timeout=30, check=False)

        def assert_valid(result):
            assert result.returncode == 0, (result.args, result.returncode, result.stderr)

        def assert_rejected(name, result):
            assert result.returncode != 0, (name, result.args, result.stdout)
            assert result.stderr.strip(), (name, result.returncode, "missing diagnostic")

        def assert_clean(expected=("input.json", "output.json")):
            assert sorted(p.name for p in root.iterdir()) == sorted(expected)

        document = seed()
        data = encoded(document)
        assert_valid(run(data))
        last_good = target.read_bytes()
        result_document(last_good)
        assert_valid(run(data))
        assert target.read_bytes() == last_good, "existing-target deterministic replacement"
        assert_clean()
        modified = {**document, "scenario_id": "engineering-2"}
        assert_valid(run(encoded(modified)))
        assert result_document(target.read_bytes())["scenario_id"] == "engineering-2"
        assert_valid(run(data))
        assert target.read_bytes() == last_good
        print(f"PASS deterministic output and changed existing-target publish SHA-256={sha256(last_good)}")

        reordered = copy.deepcopy(document)
        reordered["events"].reverse()
        assert_valid(run(encoded(reordered).replace(b'"root"', br'"r\u006fot"')))
        assert canonical_json(target.read_bytes()) == canonical_json(last_good), "order/escape equivalent inputs"
        print("PASS allowed event-array permutation and equivalent ID escape")
        escaped = json.dumps(document, ensure_ascii=True).encode("ascii")
        assert_valid(run(escaped.ljust(16 * 1024 * 1024, b" ")))
        assert canonical_json(target.read_bytes()) == canonical_json(last_good)
        print("PASS legal Unicode surrogate pair and exactly 16 MiB input")

        assert_valid(run(data))
        assert target.read_bytes() == last_good
        for name, bad in invalid_cases(document):
            assert_rejected(name, run(bad))
            assert target.read_bytes() == last_good, f"{name} overwrote last good output"
            assert_clean()
            print(f"PASS {name} rejection and last-good preservation")

        assert_rejected("same-input-output", run(data, source))
        assert source.read_bytes() == data
        alias = root / "hard-link.json"
        os.link(source, alias)
        try:
            assert_rejected("hard-link-input-output", run(data, alias))
            assert source.read_bytes() == alias.read_bytes() == data
        finally:
            alias.unlink()
        assert_clean()
        print("PASS input path and hard-link alias publication rejection")

        symlink = root / "symlink.json"
        try:
            symlink.symlink_to(target)
        except OSError as error:
            if os.name != "nt" or getattr(error, "winerror", None) != 1314:
                raise
            print("SKIP symlink rejection, Windows symlink creation privilege unavailable")
        else:
            try:
                assert_rejected("symlink-output", run(data, symlink))
                assert symlink.is_symlink() and symlink.read_bytes() == last_good
            finally:
                symlink.unlink()
            assert_clean()
            print("PASS existing output symlink rejected without replacement")

        failed_target = root / "blocked.json"
        failed_target.mkdir()
        sentinel = failed_target / "keep.txt"
        sentinel.write_bytes(b"keep")
        assert_rejected("replace-directory", run(data, failed_target))
        assert sentinel.read_bytes() == b"keep"
        assert target.read_bytes() == last_good
        assert_clean(("input.json", "output.json", "blocked.json"))
        print("PASS non-regular output rejected and directory contents preserved")
        if os.name == "nt":
            with target.open("rb") as locked:
                assert_rejected("locked-regular-target", run(encoded(modified)))
                assert locked.read() == last_good
            assert target.read_bytes() == last_good
            assert_clean(("input.json", "output.json", "blocked.json"))
            print("PASS Windows locked-target replacement failure retains last good and clears staging")

        document = dense_graph(seed())
        document["provenance"][-1]["source"] = "\U0001f331" * 1024
        started = time.perf_counter()
        assert_valid(run(encoded(document)))
        dense = target.read_bytes()
        dense_result = result_document(dense)
        assert dense_result["opening"]["appeared_shoots"] == 256
        assert dense_result["opening"]["appeared_nodes"] == 256
        assert [row["attached_green"] for row in dense_result["daily"]] == [1, 0, 0]
        assert [row["attached_ripe"] for row in dense_result["daily"]] == [0, 1, 1]
        assert len(dense_result["provenance"]) == 256
        print(f"PASS maximum shoot/provenance graph {time.perf_counter()-started:.3f}s "
              f"{len(dense)} bytes SHA-256={sha256(dense)}; canonical JSON SHA-256={sha256(canonical_json(dense))}")
        if stress:
            run_stress(argv, root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="measure the maximum legal workload using psutil")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="command with {input} and {output} placeholders")
    args = parser.parse_args()
    run_checks(args.command[1:] if args.command[:1] == ["--"] else args.command, args.stress)


if __name__ == "__main__":
    main()
