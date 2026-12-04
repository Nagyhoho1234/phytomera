"""Driver: dwarf chamber calibration (stage `cal`) and the single held-out evaluation (stage `heldout`).

    python -I -X utf8 research/yield/calibrate/run_dwarf.py --stage cal      [--maxiter 30 --popsize 12 --workers 12]
    python -I -X utf8 research/yield/calibrate/run_dwarf.py --stage heldout

`cal` touches calibration folders 1-4 only (the guard in protocol.FitData refuses 1a/2a/3a); it writes
data/params/yield/tomato/dwarf_<cv>_c4.yaml and out/dwarf_calibration_<cv>.json.  `heldout` re-checks the parameter hash
against the frozen record, appends an entry to out/heldout_audit_log.jsonl and scores folders 1a/2a/3a.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import yaml  # noqa: E402

from calibrate import calibrate_dwarf as C  # noqa: E402
from calibrate import dwarf_data as D  # noqa: E402
from calibrate import paramsets as PS  # noqa: E402
from calibrate.common import OUT_DIR, PARAM_DIR, sha256_file  # noqa: E402
from calibrate.protocol import canonical_hash  # noqa: E402

COLORS = ("red", "orange")
HDR_R = ["Righini et al. 2026 (A2-030) dwarf-tomato set on the Vanthoor 2011 base, written by research/yield/calibrate/paramsets.py.",
         "Changed values cite A2-030 + physical page [M]; the extension switches are design decisions [D]. Paper content is data."]
HDR_C = ["C4 calibrated dwarf-tomato set (Righini 2026 structure; five parameters re-fitted on 4TU folders 1-4 only, flag [C]).",
         "Written by research/yield/calibrate/run_dwarf.py; record: research/yield/calibrate/out/dwarf_calibration_<cv>.json. Held-out folders 1a/2a/3a were never used."]


def calibrated_name(color: str) -> str:
    return f"dwarf_{D.CULTIVAR[color].lower()}_c4"


def stage_cal(args) -> int:
    run = C.Runner(args.workers)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for color in COLORS:  # Righini-as-published sets (no fitting)
        PS.write_set(f"righini2026_{D.CULTIVAR[color].lower()}", color, PS.righini_nodes(color), HDR_R)
    for color in COLORS:
        rec = C.calibrate_cultivar(run, color, args.maxiter, args.popsize)
        stage_ids = {"stage1": "1", "stage2": "1-4"}
        nodes = PS.calibrated_nodes(color, rec["fitted"], stage_ids)
        sha = PS.write_set(calibrated_name(color), color, nodes, HDR_C)
        rec["params_file"] = f"data/params/yield/tomato/{calibrated_name(color)}.yaml"
        rec["params_file_sha256"] = sha
        # calibration-folder metrics only (held-out untouched in this stage)
        rec["calibration_metrics"] = C.evaluate(run, color, PARAM_DIR / f"{calibrated_name(color)}.yaml", D.CAL_IDS)
        rec["righini_published_set_calibration_metrics"] = C.evaluate(run, color, C.set_path(color), D.CAL_IDS)
        (OUT_DIR / f"dwarf_calibration_{D.CULTIVAR[color].lower()}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        print(color, rec["fitted"], "stage-2 mean RRMSE", rec["stage2"]["rrmse_mean_pct"], flush=True)
    return 0


def fitted_from_yaml(path: Path) -> dict:
    d = yaml.safe_load(path.read_text(encoding="utf-8"))["params"]
    return {k: float(d[k]["v"]) for k in PS.FITTED}


def stage_heldout(args) -> int:
    run = C.Runner(args.workers)
    results = {"par_factor_umol_per_W": run.factor, "archive_sha256": run.custody["archive_sha256"], "cultivars": {}}
    for color in COLORS:
        cv = D.CULTIVAR[color]
        rec = json.loads((OUT_DIR / f"dwarf_calibration_{cv.lower()}.json").read_text(encoding="utf-8"))
        cal_yaml = PARAM_DIR / f"{calibrated_name(color)}.yaml"
        if sha256_file(cal_yaml) != rec["params_file_sha256"]:
            raise SystemExit(f"{cal_yaml.name} changed after calibration; refusing the held-out evaluation")
        fitted = fitted_from_yaml(cal_yaml)
        ho = C.evaluate_heldout(run, rec, color, cal_yaml, fitted)  # guard + audit log
        rig = C.set_path(color)
        base_override = {"t_base_dev": PS.TABLE4[color]["t_base"]}
        out = {
            "calibrated": {"folders": C.evaluate(run, color, cal_yaml, D.CAL_IDS), "heldout": ho},
            "righini_published": {"folders": C.evaluate(run, color, rig, D.CAL_IDS),
                                  "heldout": C.evaluate(run, color, rig, D.HOLDOUT_IDS)},
            "righini_published_base_subtracted_tsum": {"folders": C.evaluate(run, color, rig, D.CAL_IDS, base_override),
                                                       "heldout": C.evaluate(run, color, rig, D.HOLDOUT_IDS, base_override)},
            "righini_published_literal_eq912": {"folders": C.evaluate(run, color, rig, D.CAL_IDS, {"gross_mode": 0}),
                                                "heldout": C.evaluate(run, color, rig, D.HOLDOUT_IDS, {"gross_mode": 0})},
            "calibrated_incremental_dmc_observation": {
                "folders": C.evaluate(run, color, cal_yaml, D.CAL_IDS, obs_key="obs_cum_dm_incremental"),
                "heldout": C.evaluate(run, color, cal_yaml, D.HOLDOUT_IDS, obs_key="obs_cum_dm_incremental")},
            "fitted": fitted, "fitted_sha256": canonical_hash(fitted), "record_fitted_sha256": rec["fitted_sha256"],
            "righini_fixed": PS.TABLE4[color],
        }
        results["cultivars"][cv] = out
        print(cv, {i: round(m["rrmse_pct"], 1) for i, m in ho.items()}, flush=True)
    (OUT_DIR / "dwarf_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["cal", "heldout"], required=True)
    ap.add_argument("--maxiter", type=int, default=30)
    ap.add_argument("--popsize", type=int, default=12)
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args(argv)
    return stage_cal(args) if args.stage == "cal" else stage_heldout(args)


if __name__ == "__main__":
    raise SystemExit(main())
