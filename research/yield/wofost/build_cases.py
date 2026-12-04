"""Build forcing CSVs, soil files and the case tables for C6 calibration from the fetched field datasets.

Writes (all under the worktree root):
  data/weather/field/potato/<id>.csv, data/weather/field/maize/<id>.csv   daily field forcing CSV v1
  data/params/yield/wofost/soils/field/<soil_id>.yaml                       DSSAT-profile soils [E]
  data/weather/field/cases_potato.json, cases_maize.json                    metadata + observations + SHA-256 of each forcing
Cases of the split group heldout_elevated_co2 are listed in the split but not built (not scored).  A case that fails the
weather QC is recorded under "dropped_after_split" with the reason; it never changes group.
Run: python -I -X utf8 build_cases.py --raw-potato D --raw-drops D --raw-welcker D --om-cache D --om-manifest F
"""
import argparse
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import field_cases_maize as cm  # noqa: E402
import field_cases_potato as cp  # noqa: E402
import field_weather as fw  # noqa: E402

ROOT = HERE.parents[2]
WX = ROOT / "data/weather/field"
SOILS = ROOT / "data/params/yield/wofost/soils/field"
SPLIT = ROOT / "data/params/yield/wofost/field_split_v1.json"


def finish(case, fc, sub):
    path = WX / sub / f"{case['id']}.csv"
    sha = fw.write(path, fc)
    case["forcing"] = str(path.relative_to(ROOT)).replace("\\", "/")
    case["forcing_sha256"] = sha
    case["forcing_span"] = list(fc.span())
    for k in ("_rec", "_obs_recs", "_env", "_dates"):
        case.pop(k, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-potato", required=True)
    ap.add_argument("--raw-drops", required=True)
    ap.add_argument("--raw-welcker", required=True)
    ap.add_argument("--om-cache", required=True)
    ap.add_argument("--om-manifest", required=True)
    a = ap.parse_args()
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    ingroup = {cid: g for crop in split["groups"].values() for g, ids in crop.items() for cid in ids}
    SOILS.mkdir(parents=True, exist_ok=True)

    # ---- potato
    pcases, _ = cp.collect(a.raw_potato)
    built, dropped = [], []
    for c in pcases:
        if ingroup.get(c["id"]) != c["group"]:
            raise SystemExit(f"{c['id']}: group differs from the written split")
        if c["group"] == "heldout_elevated_co2":
            continue
        try:
            fc = cp.build_forcing(c, a.raw_potato, a.om_cache, a.om_manifest)
        except (fw.ForcingError, RuntimeError, KeyError) as e:
            dropped.append({"id": c["id"], "group": c["group"], "reason": str(e)})
            continue
        obs = c["_obs_recs"]
        c["obs"] = {"emergence": cp.mean_date([o["obs_emergence"] for o in obs]),
                    "tuber_init": cp.mean_date([o["obs_tuber_init"] for o in obs]),
                    "tuber_dw_kg_ha": cp.mean_or_none([o["obs_tuber_dw_kg_ha"] for o in obs]),
                    "n_treatments": len(obs)}
        c["mode"] = "pp" if c["irrigated"] else "wlp_fd"
        c["soil"] = None
        if c["mode"] == "wlp_fd":
            sid = c["soil_id"]
            layers = cp.read_sol(a.raw_potato, sid) if sid else None
            if layers:
                (SOILS / f"{sid}.yaml").write_text(cp.soil_yaml(sid, layers, "Raymundo 2018 soils/*.SOL, CC0"), encoding="utf-8")
                c["soil"] = f"data/params/yield/wofost/soils/field/{sid}.yaml"
            else:
                dropped.append({"id": c["id"], "group": c["group"], "reason": f"no soil profile for {sid!r}"})
                continue
        finish(c, fc, "potato")
        built.append(c)
    (WX / "cases_potato.json").write_text(json.dumps({"format": "cropsim-wofost-field-cases-1", "crop": "potato", "cases": built,
                                                        "dropped_after_split": dropped}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("potato built", len(built), "dropped", len(dropped))

    # ---- maize
    built, dropped, ratios = [], [], {}
    dcases, _ = cm.drops_cases(a.raw_drops, None, None)
    for c in dcases:
        if ingroup.get(c["id"]) != c["group"]:
            raise SystemExit(f"{c['id']}: group differs from the written split")
        try:
            fc, ratio = cm.drops_forcing(c, a.om_cache, a.om_manifest)
        except (fw.ForcingError, RuntimeError, KeyError, TypeError) as e:
            dropped.append({"id": c["id"], "group": c["group"], "reason": str(e)})
            continue
        ratios[c["env"]] = ratio
        o = c["_obs"]
        c["obs"] = {"grain_dm_kg_ha": o["yield_t_ha_15pct"] * cm.YIELD_DM_FACTOR * 1000.0,
                    "anthesis_d20": o["anthesis_d20"], "silking_d20": o["silking_d20"],
                    "anthesis_date": cm.date_from_d20(c["_env"], o["anthesis_d20"]) if o["anthesis_d20"] else None,
                    "silking_date": cm.date_from_d20(c["_env"], o["silking_d20"]) if o["silking_d20"] else None}
        try:
            finish(c, fc, "maize")
        except fw.ForcingError as e:
            dropped.append({"id": c["id"], "group": c["group"], "reason": str(e)})
            continue
        built.append(c)
    wcases, _ = cm.welcker_cases(a.raw_welcker)
    for c in wcases:
        if ingroup.get(c["id"]) != c["group"]:
            raise SystemExit(f"{c['id']}: group differs from the written split")
        try:
            fc = cm.welcker_forcing(c)
        except (fw.ForcingError, TypeError) as e:
            dropped.append({"id": c["id"], "group": c["group"], "reason": str(e)})
            continue
        o = c["_obs"]
        c["obs"] = {"grain_dm_kg_ha": o["yield_t_ha_mean"] * cm.YIELD_DM_FACTOR * 1000.0,
                    "grain_dm_modern_kg_ha": o["yield_t_ha_modern_mean"] * cm.YIELD_DM_FACTOR * 1000.0 if o["yield_t_ha_modern_mean"] else None,
                    "n_hybrids": c["n_hybrids"], "n_modern": o["n_modern"]}
        try:
            finish(c, fc, "maize")
        except fw.ForcingError as e:
            dropped.append({"id": c["id"], "group": c["group"], "reason": str(e)})
            continue
        built.append(c)
    (WX / "cases_maize.json").write_text(json.dumps({"format": "cropsim-wofost-field-cases-1", "crop": "maize", "cases": built,
                                                       "dropped_after_split": dropped, "drops_rad_over_era5": ratios},
                                                      indent=1, ensure_ascii=False), encoding="utf-8")
    print("maize built", len(built), "dropped", len(dropped))


if __name__ == "__main__":
    main()
