"""Calibration-dependence probe (track E review F.5 method).

Reverts one calibrated [C] tomato record at a time in a temporary copy of ``data/`` and lists the tomato checks that pass with
the committed template but fail with the reverted value. Those checks depend on a value chosen to pass a benchmark and are
tagged ``calibrated`` (``plausibility_lib.CALIBRATED_KEYS``). Review aid only; it never changes the committed template.

Usage: python -I -X utf8 tests/plausibility/probe_calibration.py <cropsim.exe> <results.json from run_benchmarks> <out.json>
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

PROBES = {
    "anthesis_delay_25": {"anthesis_delay_days": "25"},  # version 1 value
    "rank_ramp_off": {"leaf_rank_first_length_fraction": "1", "leaf_rank_full_size_rank": "1"},  # no young-leaf ramp
}


def main() -> int:
    exe, baseline, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    os.environ["CROPSIM_NATIVE_EXE"] = exe
    base = {r["key"]: r for r in json.loads(baseline.read_text(encoding="utf-8"))}
    result: dict[str, list[str]] = {}
    for name, edits in PROBES.items():
        tmp = Path(tempfile.mkdtemp(prefix="cropsim_probe_"))
        try:
            shutil.copytree(lib.ROOT / "data", tmp / "data")
            template = tmp / "data" / "crops" / "tomato" / "tomato.yaml"
            text = template.read_text(encoding="utf-8")
            for key, value in edits.items():  # first occurrence = the simulation_v2 record
                text, count = re.subn(rf"(\n    {key}:\n      v: )[^\n]+", rf"\g<1>{value}", text, count=1)
                if count != 1:
                    raise SystemExit(f"record {key} not found")
            template.write_text(text, encoding="utf-8", newline="\n")
            lib.CROPS = tmp / "data" / "crops"
            lib._cache.clear()  # noqa: SLF001
            checks = lib.tomato_checks()
            lib.prefetch([(c.crop, c.paramset, c.variant, {}) for c in checks])
            result[name] = [c.key for c in checks
                            if base.get(c.key, {}).get("pass") and not c.evaluate()["pass"]]
            print(name, len(result[name]), result[name])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
