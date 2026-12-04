"""C6 post-review soil input change: rescore with site soils (rule SITE_SOIL_RULE_v1), parameters frozen.

Stage 'train'   : rerun the training cases (served through FitData) with the new soil assignment; they must reproduce the old
                  outputs (maize training cases are all PP, potato training soils are dataset soils and unchanged).
Stage 'heldout' : ONE held-out scoring look through the HeldOut guard (frozen fitted hash from report.json, every access appended
                  to the audit log with purpose 'post-review soil input change, rule fixed before the look').  A second run is refused.
Nothing is refitted and no soil, rooting-depth or water value can be changed here: soils come from soils/sites/*.yaml only.
Soil assignment per case:  potato -> unchanged (dataset soil, or none for PP);  maize PP -> unchanged (soil unused);
  maize wlp_fd, DROPS -> site soil by coordinates;  maize wlp_fd, Welcker -> generic soil kept (no site coordinates) [E].
Run: python -I -X utf8 score_sites.py --stage train|heldout --out <json>
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calibrate_field as cf  # noqa: E402
import field_runner as fr  # noqa: E402
import heldout_overlap as ho  # noqa: E402

ROOT = fr.ROOT
REPORT = ROOT / "examples/yield/wofost/calibration/report.json"
PROFILES = ROOT / "data/params/yield/wofost/soils/site_profiles"
PURPOSE = "post-review soil input change, rule fixed before the look"
cf.WORKERS = 16
VARIANTS = ("default", "pheno_only", "calibrated")


def site_index():
    idx = {}
    for p in sorted(PROFILES.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        if d["site"].endswith("_scenario") or d["profile"] is None:
            continue
        idx[(round(d["lat"], 3), round(d["lon"], 3))] = d["site"]
    return idx


def with_site_soil(crop, case, idx):
    """Return (case copy, soil label).  Soil assignment follows the fixed rule; no observation is read."""
    c = dict(case)
    if crop == "potato" or c["mode"] == "pp":
        return c, "unchanged (" + ("dataset soil" if c.get("soil") else "soil unused / generic") + ")"
    if c["dataset"] == "DROPS":
        site = idx.get((round(c["lat"], 3), round(c["lon"], 3)))
        if site:
            c["soil"] = f"data/params/yield/wofost/soils/sites/{site}_maize.yaml"
            return c, f"site soil {site}"
    return c, "generic soil kept (no site coordinates or unresolved pixel) [E]"


def overrides_for(rep, crop):
    cr = rep["crops"][crop]
    return {"default": {}, "pheno_only": cr["overrides_pheno_only"], "calibrated": cr["overrides_calibrated"]}


def frozen_hash(rep, crop):
    cr = rep["crops"][crop]
    h = cf.canon_hash(cr["fitted"])
    if h != cr["fitted_sha256"]:
        raise cf.HeldOutLeakageError("fitted parameters in report.json do not match their stored hash")
    return h


def stage_train(rep, split, idx):
    out = {}
    for crop in ("potato", "maize"):
        cases = cf.Cases(crop, split)
        fd = cf.FitData(cases)
        ov = overrides_for(rep, crop)
        train = [with_site_soil(crop, fd.get(i), idx) for i in fd.train_ids]
        rows = {v: cf.evaluate(crop, [c for c, _ in train], ov[v]) for v in VARIANTS}
        old = {v: {r["id"]: r["sim_kg_ha"] for r in rep["crops"][crop]["groups"]["train"][v]} for v in VARIANTS}
        diff = max(abs(r["sim_kg_ha"] - old[v][r["id"]]) for v in VARIANTS for r in rows[v])
        out[crop] = {"n_train": len(train), "soil_changed": [l for _, l in train if not l.startswith("unchanged")],
                     "max_abs_diff_sim_kg_ha_vs_old": diff, "rows": rows}
        print(crop, "train n", len(train), "soil changed", len(out[crop]["soil_changed"]), "max |new-old| kg/ha", diff, flush=True)
    return out


def stage_heldout(rep, split, idx):
    if cf.AUDIT.exists() and PURPOSE in cf.AUDIT.read_text(encoding="utf-8"):
        raise SystemExit("this held-out look was already taken (audit log has the purpose string); a repeat is refused")
    out = {}
    for crop in ("potato", "maize"):
        cases = cf.Cases(crop, split)
        h = frozen_hash(rep, crop)
        guard = cf.HeldOut(cases, h, f"{PURPOSE}; {crop}")
        ov = overrides_for(rep, crop)
        groups, labels = {}, {}
        for g in cf.HELD[crop]:
            got = [with_site_soil(crop, guard.get(i, h), idx) for i in cases.ids_by_group.get(g, [])]
            labels.update({c["id"]: l for c, l in got})
            groups[g] = {v: cf.evaluate(crop, [c for c, _ in got], ov[v]) for v in VARIANTS}
            print(crop, g, "n", len(got), flush=True)
        out[crop] = {"groups": groups, "soil_label": labels, "heldout_accesses": guard.n_access}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["train", "heldout"], required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    split = cf.load_split()
    idx = site_index()
    res = stage_train(rep, split, idx) if a.stage == "train" else stage_heldout(rep, split, idx)
    res = {"rule": "SITE_SOIL_RULE_v1", "stage": a.stage, "purpose": PURPOSE, "engine": rep["engine"], "crops": res}
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
