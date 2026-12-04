"""Seedling diagnostic report for the tomato S model (docs/science/V2_2_SEEDLING_DESIGN.md section 5.2). Report only: no pass/fail.

For calypso (and optionally every parameter set) at 16/20/24 degC x PAR 3/6 it prints, at 270 degCd after emergence and at
days 14, 21 and 30 after emergence: cotyledon pair area, leaves initiated / >= 1 cm / >= 5 cm (drawn length, template
shape) / counted, largest leaf length, true-leaf area, drawn versus exported area, the sink satisfaction R, the free
reserve, root:shoot and the stage at the count; plus plant dry matter at 440/690/800/1035 degCd and the number of
zero-assimilation days. Corpus columns are for reading only (A2-006 p4/p20 evidence brief, tomato-060 p3 Table 1, tomato-053
p4 Table 3, tomato-048 p3 Table 2); none of them is a window or a fitted value.

Usage: python -I -X utf8 tests/plausibility/seedling_report.py <cropsim.exe> [--paramset calypso ...] [--json out.json]
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plausibility_lib as lib  # noqa: E402

LEAF_BASE = 4.0
DAYS = 140


def run_bundle(exe: str, spec: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="seedling_") as tmp:
        spec_path, out_path = Path(tmp) / "spec.json", Path(tmp) / "run.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        result = subprocess.run([exe, "run", str(spec_path), "--days", str(DAYS), "--out", str(out_path)],
                                capture_output=True, text=True, encoding="utf-8", timeout=300,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise RuntimeError(f"run failed ({result.returncode}): {result.stderr[-800:]}")
        return json.loads(out_path.read_text(encoding="utf-8"))


def full_blade(o: dict) -> float:
    a, b = o["start"], o["end"]
    return math.hypot(b[0] - a[0], b[1] - a[1]) * o["width_m"] * 0.65


def drawn_length(o: dict) -> float:
    a, b = o["start"], o["end"]
    return o["growth"] * math.dist(a, b)


def row(frame: dict, label: str) -> dict:
    organs = frame["organs"]
    cot = [o for o in organs if o["type"] == "cotyledon" and not o["removed"]]
    leaves = [o for o in organs if o["type"] == "leaf" and not o["removed"]]
    cot_area = sum(o["leaf_area_m2"] for o in cot) * 1e4
    lengths = [drawn_length(o) for o in leaves]
    drawn = sum(o["growth"] ** 2 * full_blade(o) for o in leaves + cot)
    exported = sum(o["leaf_area_m2"] for o in leaves + cot)
    shoot = sum(o["dry_mass_g"] for o in organs if o["type"] in ("leaf", "cotyledon", "stem") and not o["removed"])
    root = sum(o["dry_mass_g"] for o in organs if o["type"] == "root")
    metrics = frame["metrics"]
    return {
        "at": label, "day": frame["day"], "cotyledon_cm2": cot_area,
        "initiated": len(leaves), "ge1cm": sum(1 for x in lengths if x >= 0.01), "ge5cm": sum(1 for x in lengths if x >= 0.05),
        "counted": int(metrics["leaf_count"]), "largest_leaf_cm": 100 * max(lengths, default=0.0),
        "true_leaf_cm2": sum(o["leaf_area_m2"] for o in leaves) * 1e4, "drawn_over_exported": drawn / exported if exported else 1.0,
        "R": metrics["sink_satisfaction"], "reserve_mg": 1e3 * metrics["nonstructural_reserve_dry_g"],
        "root_shoot": root / shoot if shoot else math.nan, "dm_mg": 1e3 * metrics["total_dry_matter_g"],
    }


def stage_at_count(frames: list[dict]) -> float | None:
    seen = {}
    values = []
    for f in frames:
        for o in f["organs"]:
            if o["type"] != "leaf" or "counted" not in o:
                continue
            if o["counted"] and not seen.get(o["id"]):
                values.append(o["unit_stage"])
            seen[o["id"]] = o["counted"]
    return sum(values) / len(values) if values else None


def report(exe: str, paramset: str, temperature: float, par: float) -> dict:
    spec = lib.make_spec("tomato", paramset, "S", temperature=temperature, par=par)
    bundle = run_bundle(exe, spec)
    frames = bundle["frames"]
    emerge = int(frames[-1]["lifecycle"]["actual_emergence_day"])
    per_day_tt = max(1e-9, temperature - LEAF_BASE)
    rows = []
    for label, day in (("270 degCd", emerge + math.ceil(270 / per_day_tt)), ("d14", emerge + 14), ("d21", emerge + 21),
                       ("d30", emerge + 30)):
        rows.append(row(frames[day], label))
    dm, dm_total = {}, {}

    def at_fraction(name: str, day: float) -> float:  # as plausibility_lib.Series.at: linear between daily frames
        day = min(max(day, 0.0), len(frames) - 1)
        lo = int(math.floor(day))
        hi = min(lo + 1, len(frames) - 1)
        w = day - lo
        return frames[lo]["metrics"][name] * (1 - w) + frames[hi]["metrics"][name] * w

    for tt in (440, 690, 800, 1035):
        # T3 metric: standing structural dry matter (dry_biomass_g) at the interpolated day emergence + tt / (T - 4)
        dm[str(tt)] = at_fraction("dry_biomass_g", emerge + tt / per_day_tt)
        # earlier report metric, kept for comparison: total_dry_matter_g (incl. free reserve) at the day rounded up
        day = min(len(frames) - 1, emerge + math.ceil(tt / per_day_tt))
        dm_total[str(tt)] = frames[day]["metrics"]["total_dry_matter_g"]
    first_anthesis = next((f["day"] for f in frames if any(e.get("kind") == "anthesis" for e in f["events"])), None)
    zero = 0  # zero-assimilation days after the emergence day up to first anthesis (the seedling window)
    for d in range(emerge + 1, first_anthesis if first_anthesis else len(frames)):
        if frames[d]["metrics"]["assimilated_dry_g"] - frames[d - 1]["metrics"]["assimilated_dry_g"] <= 0:
            zero += 1
    return {"paramset": paramset, "temperature": temperature, "par": par, "emergence_day": emerge, "rows": rows,
            "dm_g": dm, "dm_total_incl_reserve_g": dm_total, "zero_assimilation_days": zero, "stage_at_count": stage_at_count(frames),
            "first_anthesis_day": first_anthesis, "days_to_first_anthesis_from_sowing": first_anthesis}


def main() -> int:
    exe = sys.argv[1]
    os.environ["CROPSIM_NATIVE_EXE"] = exe
    sets = sys.argv[sys.argv.index("--paramset") + 1:] if "--paramset" in sys.argv else ["calypso"]
    sets = [s for s in sets if not s.startswith("--") and not s.endswith(".json")]
    results = []
    for paramset in sets:
        for temperature in (16.0, 20.0, 24.0):
            for par in (3.0, 6.0):
                results.append(report(exe, paramset, temperature, par))
    print("| set | T | PAR | at | day | cot cm2 | init | >=1cm | >=5cm | counted | largest cm | leaf cm2 | drawn/exp | R | reserve mg | root:shoot | DM mg |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in results:
        for x in r["rows"]:
            print(f"| {r['paramset']} | {r['temperature']:g} | {r['par']:g} | {x['at']} | {x['day']} | {x['cotyledon_cm2']:.2f} | "
                  f"{x['initiated']} | {x['ge1cm']} | {x['ge5cm']} | {x['counted']} | {x['largest_leaf_cm']:.1f} | "
                  f"{x['true_leaf_cm2']:.1f} | {x['drawn_over_exported']:.6f} | {x['R']:.2f} | {x['reserve_mg']:.1f} | "
                  f"{x['root_shoot']:.3f} | {x['dm_mg']:.1f} |")
    print("\n| set | T | PAR | structural DM@440 g (T3 metric) | @690 | @800 | @1035 | zero-assimilation days | stage at count | first anthesis day |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in results:
        d = r["dm_g"]
        stage = "n/a" if r["stage_at_count"] is None else f"{r['stage_at_count']:.3f}"
        print(f"| {r['paramset']} | {r['temperature']:g} | {r['par']:g} | {d['440']:.3f} | {d['690']:.2f} | {d['800']:.2f} | "
              f"{d['1035']:.1f} | {r['zero_assimilation_days']} | {stage} | {r['first_anthesis_day']} |")
    print("\nCorpus (reading only): cotyledon pair 0.91-2.17 cm2 at unfolding and canopy 15.9-72.6 cm2 with 3-5 true leaves after "
          "14 d (A2-006 p4/p20, adoption pending); 5.0-5.3 leaves, largest leaf 12.8-15.3 cm at 21 d (tomato-060 p3 Table 1); "
          "leaf DM 234 mg at 30 d after sowing, 16 C minimum (tomato-053 p4 Table 3); days to first anthesis 39.0-44.4 d from "
          "germination (tomato-060 p3), 57-62 d (tomato-028 p4), 35-70 d after sowing (tomato-072 p25).")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
