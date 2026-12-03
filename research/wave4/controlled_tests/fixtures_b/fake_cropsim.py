#!/usr/bin/env python3
"""Synthetic test infrastructure. This process performs no crop simulation."""

import hashlib
import json
import os
import sys
import time
from pathlib import Path

REVISION = "123456789abc"
BASE_SHA = "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083"


def snapshot(day, lod, fault):
    def organ(index, kind, parent, rank, mass, **details):
        return {
            "id": index, "kind": kind, "parent_id": parent, "axis_id": 0, "rank": rank, "slot": 0,
            "birth_day": 0, "attached": True, "ripe": False, "removal_day": None,
            "structural_dm_mg": mass, "exported_structural_dm_mg": 0.0, **details,
        }

    organs = [organ(2, "internode", 0, 0, 13.0), organ(16, "internode", 2, 6, 8.0),
              organ(18, "truss_support", 16, 6, 7.0)]
    if day >= 25:
        removed = lod and day >= 28
        organs.append(organ(34, "fruit", 18, 6, 0.0 if removed or fault == "preflight" else 7.0,
                            slot=1, birth_day=25, attached=not removed, ripe=day >= 65 and not removed,
                            removal_day=28 if removed else None, exported_structural_dm_mg=7.0 if removed else 0.0))
    return {"day": day, "organs": organs, "reserve_ch2o_mg": 8.0 if lod and day >= 28 else 10.0,
            "relative_growth_rates_per_day": [0.0] * 5,
            "trusses": [{"truss_id": 18, "issued_fruit_slots": int(day >= 25)}]}


def diagnostics(day, lod, controlled, source, fault):
    events = []
    if day == 25:
        events.append({"kind": "fruit_set", "organ_id": 34})
    if day == 28 and lod and fault != "missing-export":
        events.append({"kind": "thin_fruit", "organ_id": 34, "exported_structural_dm_mg": 7.0,
                       "exported_reserve_ch2o_mg": 2.0})
    if day == 29 and lod and fault == "double-export":
        events.append({"kind": "thin_fruit", "organ_id": 34})
    if day == 65:
        events.append({"kind": "ripe", "organ_id": 37 if lod else 34})
    exported_dm = 7.0 if lod and day == 28 else 0.0
    exported_reserve = 2.0 if lod and day == 28 else 0.0
    item = {
        "day": day, "events": events, "growth": [], "opening_patches": [], "intervals": [],
        "opening_reserve_ch2o_mg": 8.0 if lod and day >= 29 else 10.0,
        "post_management_reserve_ch2o_mg": 8.0 if lod and day >= 28 else 10.0,
        "maintenance_requested_ch2o_mg": 0.0,
        "ledger": {"management": {"structure": {"fruit_dm_mg": exported_dm},
                                  "reserve_ch2o_mg": exported_reserve}},
    }
    if fault == "prefix" and day == 26 and lod:
        item["maintenance_requested_ch2o_mg"] = 1.0
    if fault == "replay" and day == 50:
        item["maintenance_requested_ch2o_mg"] = 1.0
    if controlled:
        item.update({"source_rule": source, "incident_par_mj_m2": 1.0,
                     "beer_intercepted_par_mj_per_plant": 0.01, "beer_model_gross_ch2o_mg": 0.5,
                     "leaf_model_gross_ch2o_mg": 1.1, "beer_opening_lamina_area_m2": 0.002})
    return item


def main():
    cmd, source, target_flag, day, hashes, out_flag, output = sys.argv[1:]
    assert (cmd, target_flag, hashes, out_flag) == ("run", "--days", "--hash-every-day", "--out")
    output = Path(output)
    run_id = output.parent.parent.name
    trigger = os.environ.get("W4_FAKE_TARGET", "--direct")
    fault = os.environ.get("W4_FAKE_FAULT") if run_id.endswith(trigger) else None
    if fault == "timeout":
        time.sleep(10)
    if fault == "disk":
        with output.open("xb") as stream:
            for block in range(160):
                stream.write(bytes([block]) * (128 * 1024))
                stream.flush()
                time.sleep(0.025)
        return 0
    if fault == "nonzero":
        print("synthetic nonzero fault", file=sys.stderr)
        return 17
    if fault == "missing":
        return 0
    if fault == "truncated":
        output.write_text('{\n  "days": [\n    {\n', encoding="utf-8")
        print('{"day":80}')
        return 0
    document = json.loads(Path(source).read_text(encoding="utf-8"))
    scenario = document.get("scenario", document)
    controlled = scenario["format"] == "cropsim-w4-controlled-scenario-1"
    lod = bool(scenario["days"][27]["events"])
    target = int(day) - (fault == "horizon")
    snapshots = [snapshot(i, lod, fault) for i in range(target + 1)]
    days = [diagnostics(i, lod, controlled, scenario.get("source_rule"), fault) for i in range(1, target + 1)]
    raw_snapshot = [json.dumps(s, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode() for s in snapshots]
    cross = Path(__file__).stem.endswith("cross")
    build = {
        "git_hash": "000000000000" if fault == "revision" else REVISION, "git_dirty": False,
        "compiler": "bad compiler" if fault == "build" else "clang fake" if cross else "msvc fake",
        "toolchain": "clang" if cross else "msvc",
    }
    implementation = {"build": build, "profile_revision": 1, "resolved_parameters": {"source": "synthetic"}}
    bundle = {
        "format": "cropsim-w4-controlled-run-1" if controlled else "cropsim-w4-plant-run-1",
        "scenario": scenario, "committed_day": target, "implementation": implementation,
        "daily_hashes": [list(hashlib.sha256(raw).digest()[:16]) for raw in raw_snapshot],
        "days": days, "snapshots": snapshots, "closing_state": snapshots[-1],
    }
    if controlled:
        implementation.update({
            "base_file_sha256": BASE_SHA, "base_revision": "b8fa660",
            "hash_policy": {"case": "sha256-nlohmann-json-compact-utf8-v1",
                            "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1"},
            "resolved_source_parameters": {"source": "synthetic"},
        })
        build["nlohmann_json_version"] = "3.11.3"
        compact = json.dumps(scenario, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        bundle.update({key: scenario[key] for key in ("case_id", "demand_rule", "source_rule")})
        bundle.update({
            "case_sha256": "0" * 64 if fault == "digest" else hashlib.sha256(compact.encode()).hexdigest(),
            "subdivision_depth": scenario["initial"]["subdivision_depth"], "forcing_horizon": 80,
        })
        if fault == "case":
            bundle["case_id"] = "CTRLPLANT-REF-D0S1"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(bundle, stream, indent=2, sort_keys=True, ensure_ascii=False)
    print(json.dumps(snapshots[-1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
