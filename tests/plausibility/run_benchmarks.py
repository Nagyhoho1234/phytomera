"""Evaluate every plausibility benchmark and write a JSON result file (input of the before/after report).

Usage: python -I -X utf8 tests/plausibility/run_benchmarks.py <cropsim.exe> <model_version 1|2> <out.json> [--series-dir DIR]
With --series-dir the daily trajectories of the nominal runs are written next to the results for plotting.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plausibility_lib as lib  # noqa: E402


def main() -> int:
    exe, version, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    os.environ["CROPSIM_NATIVE_EXE"] = exe
    os.environ["CROPSIM_PLAUSIBILITY_MODEL_VERSION"] = version
    lib.prefetch_all()
    results = [c.evaluate() for c in lib.all_checks() + lib.conservation_checks()]
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    passed = sum(r["pass"] for r in results)
    print(f"{passed}/{len(results)} benchmarks pass (model version {version})")
    if "--series-dir" in sys.argv:
        directory = Path(sys.argv[sys.argv.index("--series-dir") + 1])
        directory.mkdir(parents=True, exist_ok=True)
        for key, s in lib._cache.items():  # noqa: SLF001
            spec = s.spec
            env = spec["environment"]
            tag = f"{s.crop}_{s.paramset}_{s.variant}_T{env['temperature']:g}_P{env['par_mj_m2_day']:g}_W{env['water_stress']:g}_N{env['nitrogen_stress']:g}"
            payload = {"crop": s.crop, "paramset": s.paramset, "variant": s.variant, "spec": spec, "days": s.days,
                       "m": s.m, "agg": s.agg, "emergence_day": s.emergence_day,
                       "events": s.events, "lifecycle": s.lifecycle}
            (directory / f"{tag}.json").write_text(json.dumps(payload), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
