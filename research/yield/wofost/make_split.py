"""Write the C6 calibration / held-out split BEFORE any fitting (YIELD_MODEL_Y_POTATO_MAIZE.md section 4).

Group assignment uses metadata only (site, country, cultivar, treatment code, irrigation record, presence of dates);
no yield or phenology value decides a group.  Output: data/params/yield/wofost/field_split_v1.json with the id lists,
the rules in words, and a SHA-256 of the canonical id lists; calibrate_field.py refuses to run if the hash differs.
Run: python -I -X utf8 make_split.py --raw-potato <Raymundo dir> --raw-drops <DROPS dir> --raw-welcker <Welcker dir> --out <json>
"""
import argparse
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import field_cases_maize as cm  # noqa: E402
import field_cases_potato as cp  # noqa: E402

RULES = {
    "potato": [
        "Source: Raymundo et al. 2018 global potato set (CC0), AgMIP format, doi:10.7910/DVN/4KJ5ME; site-split.",
        "train: CHIP ambient-CO2 Bintje at Jokioinen FI, Gothenburg SE, Carlow IE, Sutton Bonington UK, plus Bintje at "
        "Jyndevad and Tylstrup DK (memo section 4).",
        "heldout_central_eu: CHIP ambient-CO2 Bintje at Tervuren BE and Rapolano IT. Giessen DE is listed but has no planting "
        "date in the set (excluded for that reason, not by choice).",
        "heldout_cultivar: Maris Piper at Dundee UK and non-Bintje Danish cultivars (cultivar-transfer test).",
        "heldout_elevated_co2: every elevated-CO2 CHIP treatment (treatment code '+' in the CO2 token [E decoding]); not scored "
        "because co2_mode is a WOFOST 7.3 table extension and the CO2 level is unverified [?].",
        "unused: tropical/Andean, other-continent and non-Bintje non-Danish experiments (outside the Potato_701 domain [D]).",
        "Replicate treatments with identical weather and management are merged into one case (observations averaged).",
        "Kooman 1995 Wageningen 1991/92 (potato-033 Table 4.2): reported-only independent PP check, never fitted.",
    ],
    "maize": [
        "Source: DROPS network (CC BY-SA 4.0), doi:10.15454/IASSTN; Welcker et al. 2022 panel (CC BY 4.0), doi:10.15454/KLD0GH.",
        "train: non-Hungarian WATERED DROPS experiments (experiment means over hybrids).",
        "heldout_hu: ALL Hungarian DROPS experiments, watered and rainfed (Debrecen 2011-13, Martonvasar 2013, Murony 2013).",
        "heldout_rainfed: all non-Hungarian rainfed DROPS experiments.",
        "heldout_welcker: all 30 environments of the Welcker panel (experiment means over 66 hybrids; modern-release subset also reported).",
        "excluded by rule (metadata): Kar12 (emergence date not recoverable from D20cum.air).",
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-potato", required=True)
    ap.add_argument("--raw-drops", required=True)
    ap.add_argument("--raw-welcker", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pcases, pskipped = cp.collect(a.raw_potato)
    dcases, dskipped = cm.drops_cases(a.raw_drops, None, None)
    wcases, wskipped = cm.welcker_cases(a.raw_welcker)
    groups = {}
    for c in pcases + dcases + wcases:
        groups.setdefault(c["crop"], {}).setdefault(c["group"], []).append(c["id"])
    for crop in groups:
        for g in groups[crop]:
            groups[crop][g] = sorted(groups[crop][g])
    canon = json.dumps(groups, sort_keys=True, separators=(",", ":"))
    out = {"format": "cropsim-wofost-field-split-1", "written_before_fitting": True, "rules": RULES,
           "groups": groups, "excluded_before_fitting": {"potato": pskipped, "maize": dskipped + wskipped},
           "group_reasons": {c["id"]: c["group_reason"] for c in pcases + dcases + wcases},
           "sizes": {crop: {g: len(v) for g, v in gs.items()} for crop, gs in groups.items()},
           "groups_sha256": hashlib.sha256(canon.encode()).hexdigest()}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["sizes"]), out["groups_sha256"])


if __name__ == "__main__":
    main()
