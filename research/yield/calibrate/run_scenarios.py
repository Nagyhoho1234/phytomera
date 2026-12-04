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

from calibrate import agc_data as A  # noqa: E402
from calibrate import dwarf_data as D  # noqa: E402
from calibrate.common import ROOT, find_exe  # noqa: E402

import subprocess  # noqa: E402
import tempfile  # noqa: E402

SCEN = ROOT / "examples/yield/scenarios"


DEFAULT_DMC = 1.0 / 15.95  # Vanthoor 2011 Table 5.1 eta_dmfm 15.95e-6 kg FM mg-1 DM = 6.27 % [M02 p.126]


def dmc_for(stem: str) -> dict:
    """Fruit dry-matter fraction used to turn simulated DM into fresh yield, per scenario, with its provenance.

    Dataset-measured where the scenario is driven by a dataset that reports it, else the literature default."""
    if stem.startswith("dutch_agc_reference"):
        return {"dmc": A.read_dmc("Reference"), "label": "[M]",
                "source": "mean of measured DMC_fruit in AGC2 Reference/TomQuality.csv (CC0)"}
    if stem.startswith("dwarf_chamber_reference_"):
        color = "red" if "f12414" in stem else "orange"
        v, n = D.read_dmc_weighted(D.folder_for("1", color))
        return {"dmc": v, "label": "[M]",
                "source": f"FW-weighted 'Fruit DM content' of the 4TU folder-1 Production file, {D.CULTIVAR[color]}, {n} harvests"}
    return {"dmc": DEFAULT_DMC, "label": "[M]",
            "source": "literature default, Vanthoor 2011 Table 5.1 (eta_dmfm 15.95e-6 kg FM mg-1 DM = 6.27 %), M02 p.126; no measured DMC for this site/scenario"}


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
        d = dmc_for(spec.stem)
        r["fruit_dmc_used"] = d["dmc"]
        r["fruit_dmc_label"] = d["label"]
        r["fruit_dmc_source"] = d["source"]
        r["fresh_kg_m2"] = r["dm_har_g_m2"] / 1000.0 / d["dmc"]
        r["fresh_kg_m2_default_dmc_6.27pct"] = r["fresh_kg_m2_eta_dmfm"]
        r["fresh_comparable_with_measured_fw"] = d["source"].startswith(("mean of measured", "FW-weighted"))
        res[spec.stem] = r
        print(f"{spec.stem:46s} DM {r['dm_har_g_m2']:8.1f} g/m2  FW {r['fresh_kg_m2']:5.1f} kg/m2 "
              f"(DMC {100 * d['dmc']:.2f} % {d['label']}; default 6.27 %: {r['fresh_kg_m2_eta_dmfm']:.1f})  {info['label']}")
    a.out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
