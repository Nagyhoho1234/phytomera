"""Pre-registered sensitivities of the v2.2 tomato S seedling (docs/science/V2_2_SEEDLING_DESIGN.md sections 5.5 and 6).

S1: count lag L = 210 degCd instead of 270 (the audit [D] value) with the stage origin re-derived, s_init = -L / (16 x 59).
S2: Paul's seedling primordium initiation rate (0.040 per degCd above 4 degC, tomato-048 p5 Table 4) until the first truss node,
    then 3 x FR (optional record leaf_initiation_early_rate_per_degC_day, absent in the shipped template).
Each scenario runs in a temporary copy of ``data/``; the committed template is never touched. Report only.

Usage: python -I -X utf8 tests/plausibility/seedling_sensitivity.py <cropsim.exe> <baseline_results.json> <out_dir> [S1|S2]
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plausibility_lib as lib  # noqa: E402
import seedling_report as rep  # noqa: E402


def scenario(name: str, edits: dict[str, str], extra: str = "") -> Path:
    tmp = Path(tempfile.mkdtemp(prefix=f"cropsim_{name}_"))
    shutil.copytree(lib.ROOT / "data", tmp / "data")
    template = tmp / "data" / "crops" / "tomato" / "tomato.yaml"
    text = template.read_text(encoding="utf-8")
    for key, value in edits.items():
        text, count = re.subn(rf"(\n    {key}:\n      v: )[^\n]+", rf"\g<1>{value}", text, count=1)
        if count != 1:
            raise SystemExit(f"record {key} not found")
    if extra:
        text = text.replace("\n    leaf_initiation_stage_offset:", "\n" + extra + "\n    leaf_initiation_stage_offset:", 1)
    template.write_text(text, encoding="utf-8", newline="\n")
    return tmp


def main() -> int:
    exe, baseline, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    os.environ["CROPSIM_NATIVE_EXE"] = exe
    base = {r["key"]: r for r in json.loads(baseline.read_text(encoding="utf-8"))}
    scenarios = {
        "S1_L210": scenario("s1", {"first_leaf_delay_degC_day": "210", "leaf_initiation_stage_offset": f"{-210 / (16 * 59):.4f}"}),
        "S2_paul": scenario("s2", {}, "    leaf_initiation_early_rate_per_degC_day:\n      v: 0.040\n      unit: per_degC_day\n      conf: E\n      note: \"sensitivity only\""),
    }
    only = sys.argv[4] if len(sys.argv) > 4 else ""
    for name, tmp in scenarios.items():
        if only and only not in name:
            shutil.rmtree(tmp, ignore_errors=True)
            continue
        lib.CROPS = tmp / "data" / "crops"
        lib._cache.clear()  # noqa: SLF001
        lib.prefetch_all()
        results = [c.evaluate() for c in lib.all_checks() + lib.conservation_checks()]
        (out / f"{name}.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
        flips = [(r["key"], base[r["key"]]["value"], r["value"], r["pass"]) for r in results if base[r["key"]]["pass"] != r["pass"]]
        print(f"{name}: {sum(r['pass'] for r in results)}/{len(results)} pass; {len(flips)} flips against the v2.2 baseline")
        for f in flips:
            print("   flip", f)
        for temperature in (16.0, 20.0):
            data = rep.report(exe, "calypso", temperature, 6.0)
            print(f"   calypso {temperature:g} C PAR 6: cot {data['rows'][0]['cotyledon_cm2']:.2f} cm2, DM440 {data['dm_g']['440']:.3f} g, "
                  f"DM690 {data['dm_g']['690']:.2f} g, DM1035 {data['dm_g']['1035']:.1f} g, zero days {data['zero_assimilation_days']}, "
                  f"first anthesis day {data['first_anthesis_day']}")
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
