"""Run every scenario spec of examples/yield/scenarios through `cropsim run` and write a summary (json + markdown table).

    python -I -X utf8 research/yield/calibrate/run_scenarios.py [--out examples/yield/scenarios/SUMMARY.json]
Exit code 0 only if every spec runs.  Yields are model output for the stated scenario, not measurements.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calibrate.common import ROOT, find_exe  # noqa: E402

import subprocess  # noqa: E402
import tempfile  # noqa: E402

SCEN = ROOT / "examples/yield/scenarios"


def run_spec(exe: Path, spec: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="c4scen-") as td:
        out = Path(td) / "o.json"
        p = subprocess.run([str(exe), "run", str(spec), "--out", str(out)], capture_output=True, text=True, timeout=900,
                           creationflags=0x08000000 if sys.platform == "win32" else 0)
        if p.returncode != 0:
            raise RuntimeError(f"{spec.name}: exit {p.returncode}: {p.stderr.strip()[:300]}")
        b = json.loads(out.read_text(encoding="utf-8"))
    last = b["closing_frame"]
    return {"days": len(b["yield"]), "dm_har_g_m2": last["DM_Har_g_m2"], "fresh_kg_m2_eta_dmfm": last["fresh_yield_kg_m2"],
            "lai_end": last["LAI"], "carbon_residual_max": max(f["carbon_residual"] for f in b["yield"]),
            "T_mean_season": sum(f["T_mean"] for f in b["yield"]) / len(b["yield"]), "params_id": b["params_id"],
            "provenance_counts": b["parameter_provenance_counts"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=SCEN / "SUMMARY.json")
    a = ap.parse_args(argv)
    exe = find_exe()
    res = {}
    for spec in sorted(SCEN.glob("*.json")):
        if spec.name in ("MANIFEST.json", "SUMMARY.json"):
            continue
        info = json.loads(spec.read_text(encoding="utf-8"))["scenario_info"]
        r = run_spec(exe, spec)
        r["label"] = info["label"]
        res[spec.stem] = r
        print(f"{spec.stem:52s} DM {r['dm_har_g_m2']:8.1f} g/m2  T {r['T_mean_season']:.1f}  {info['label']}")
    a.out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
