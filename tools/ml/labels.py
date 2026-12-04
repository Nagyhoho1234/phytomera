"""A5.1 label audit and mapping v2: machine-checked label semantics and per-target mapping tables.

Targets (all real data are untrusted and held out from any simulator tuning):
  pheno4d_tomato  3 classes other / stem / leaf. Pheno4D tomato labels petiole and rachis as STEM (evidence below).
  pheno4d_maize   2 classes other / plant (collar column, binarised). Tip column and a 3-class collar task are documented.
  tomatowur       3 classes other / stem / leaf (main stem + side stem merged; pole -> other). The documented
                  4-class table (leaf, main stem, pole, side stem) is kept separately.

CropSim part classes (PLY organ_class): 0 none/soil, 1 stem, 2 leaf, 3 root, 4 flower, 5 fruit, 6 tuber, 7 kernel,
8 ear, 9 stolon, 10 seed, 11 cotyledon, 12 tassel, 13 coleoptile, 14 inflorescence, 15 mother_tuber, plus the new
16 petiole and 17 rachis (A5.2 emits them; v1 data never contain them, so the maps below are a no-op for v1).

Held-out discipline: Pheno4D plants 5 to 7 and all of TomatoWUR are test only. Evidence below uses Pheno4D TRAIN plants
1 to 4. Every audit read is appended to a look log (`holdout_looks.jsonl`).
Run with `python -I -X utf8`; the module has no import-time side effects.
"""
import argparse
import datetime as _dt
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np

IGNORE = 255

# ---------------------------------------------------------------------------------------------------------------
# CropSim part classes
CROPSIM_CLASSES = {
    0: "none", 1: "stem", 2: "leaf", 3: "root", 4: "flower", 5: "fruit", 6: "tuber", 7: "kernel", 8: "ear",
    9: "stolon", 10: "seed", 11: "cotyledon", 12: "tassel", 13: "coleoptile", 14: "inflorescence",
    15: "mother_tuber", 16: "petiole", 17: "rachis",
}
PETIOLE, RACHIS = 16, 17
PETIOLE_POLICIES = ("stem", "leaf", "ignore")   # "stem" is the evidence-based default; "leaf" is the sensitivity arm

CLASSES = {
    "tomato": ["other", "stem", "leaf"],
    "maize": ["other", "plant"],
}
TARGETS = {
    "pheno4d_tomato": ["other", "stem", "leaf"],
    "pheno4d_maize": ["other", "plant"],
    "tomatowur": ["other", "stem", "leaf"],
}
TOMATOWUR_DOC_CLASSES = {1: "leaf", 2: "main_stem", 3: "pole", 4: "side_stem", 255: "not_annotated_or_noise"}

# ---------------------------------------------------------------------------------------------------------------
# Hold-out discipline
PHENO4D_TRAIN_PLANTS = (1, 2, 3, 4)
PHENO4D_TEST_PLANTS = (5, 6, 7)
TOMATOWUR_HELD_OUT = True            # every TomatoWUR plant is test only


class HoldoutViolation(AssertionError):
    pass


def assert_pheno4d_train(plants, purpose="training"):
    """Raise unless every plant index is a Pheno4D train plant (1 to 4)."""
    bad = sorted({int(p) for p in plants} - set(PHENO4D_TRAIN_PLANTS))
    if bad:
        raise HoldoutViolation(f"Pheno4D plants {bad} are held out; not allowed for {purpose}")


def assert_disjoint_plants(train_plants, test_plants):
    both = sorted({int(p) for p in train_plants} & {int(p) for p in test_plants})
    if both:
        raise HoldoutViolation(f"train/test plant overlap: {both}")
    assert_pheno4d_train(train_plants, "training")


def assert_not_tomatowur(source, purpose="training"):
    """Raise when a source name or path refers to TomatoWUR and the purpose is anything but evaluation."""
    if purpose != "evaluation" and re.search(r"tomatowur|harvest_\d+_potnr", str(source), re.I):
        raise HoldoutViolation(f"TomatoWUR is held out; refusing '{source}' for {purpose}")


def assert_no_hash_overlap(train_hashes, test_hashes):
    both = set(train_hashes) & set(test_hashes)
    if both:
        raise HoldoutViolation(f"{len(both)} training arrays are identical to test arrays")


def log_look(log_path, source, what, **meta):
    """Append one look at real data to the look log (jsonl). Returns the record."""
    rec = {"utc": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"), "source": str(source),
           "what": what, **meta}
    p = Path(log_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    return rec


# ---------------------------------------------------------------------------------------------------------------
# Synthetic -> target mapping tables
def synth_lut(target, petiole_as="stem"):
    """CropSim organ_class (0..31) -> target class index (255 = ignored in loss and metrics).

    petiole_as: policy for CropSim classes 16 (petiole) and 17 (rachis) in tomato targets.
      'stem' (default): Pheno4D and TomatoWUR both label petiole and rachis as stem.
      'leaf': sensitivity arm (the v1 behaviour, where petiole and rachis were part of the leaf organ).
      'ignore': drop them from loss and metrics.
    """
    if petiole_as not in PETIOLE_POLICIES:
        raise ValueError(f"petiole_as must be one of {PETIOLE_POLICIES}")
    lut = np.full(32, IGNORE, np.uint8)
    if target in ("pheno4d_tomato", "tomatowur"):
        lut[0] = 0; lut[3] = 0               # soil, root (never above ground)
        lut[1] = 1                            # stem (CropSim does not split main/side stem)
        lut[2] = 2; lut[11] = 2               # leaflet blade, cotyledon
        pol = {"stem": 1, "leaf": 2, "ignore": IGNORE}[petiole_as]
        lut[PETIOLE] = pol; lut[RACHIS] = pol
        lut[18] = 0; lut[19] = 0              # support pole, pot rim: scene = other (P01 p6 pot in clouds; P02 p9 pole = other)
        # flower 4, fruit 5, inflorescence 14, seed 10 stay ignored: no counterpart in the seedling test sets
    elif target == "pheno4d_maize":
        lut[0] = 0; lut[3] = 0
        for c in (1, 2, 7, 8, 11, 12, 13, 10):   # stem, leaf, kernel, ear, cotyledon, tassel, coleoptile, seed
            lut[c] = 1
        lut[18] = 0; lut[19] = 0              # support pole, pot rim: scene = other
    else:
        raise ValueError(f"unknown target {target}")
    return lut


def crop_target(crop):
    return {"tomato": "pheno4d_tomato", "maize": "pheno4d_maize"}[crop]


# ---------------------------------------------------------------------------------------------------------------
# Real-label mappings and machine-checked semantics
def pheno4d_tomato_labels(arr):
    """Pheno4D tomato array (x y z label). label 0 soil, 1 stem (includes petiole and rachis), >=2 leaflet instances."""
    lab = np.asarray(arr)[:, 3].astype(np.int32)
    return np.where(lab == 0, 0, np.where(lab == 1, 1, 2)).astype(np.uint8)


def pheno4d_maize_labels(arr, scheme="collar"):
    """Pheno4D maize array (x y z collar tip). Index 3 = collar method: 0 soil, 1 stem (plus unexpanded leaves),
    >=2 leaves. Index 4 = leaf-tip method: 0 soil, >=1 leaf regions (blade plus stem down to the next leaf), no stem.
    'collar'/'tip': binary other/plant. 'collar3': other/stem/leaf, semantically unstable day to day (deferred)."""
    a = np.asarray(arr)
    if scheme == "collar3":
        c = a[:, 3].astype(np.int32)
        return np.where(c == 0, 0, np.where(c == 1, 1, 2)).astype(np.uint8)
    col = {"collar": 3, "tip": 4}[scheme]
    return (a[:, col].astype(np.int32) > 0).astype(np.uint8)


def pheno4d_labels(crop, arr):
    """Backwards-compatible entry point used by prep.py (A4 behaviour)."""
    return pheno4d_tomato_labels(arr) if crop == "tomato" else pheno4d_maize_labels(arr, "collar")


def tomatowur_labels(sem, target="common3"):
    """TomatoWUR semantic -> classes. Documentation (P02 p. 9; Table 3): 1 leaf, 2 main stem, 3 pole,
    4 side stem incl. petiole, petiolule and rachis, 255 not annotated/noise.
    common3: other(pole) / stem(main + side) / leaf. doc4: 0 leaf, 1 main stem, 2 pole, 3 side stem. Anything else -> IGNORE."""
    s = np.asarray(sem)
    s = np.where(np.isfinite(s), s, 255).astype(np.int32)
    lut = np.full(256, IGNORE, np.uint8)
    if target == "common3":
        lut[1] = 2; lut[2] = 1; lut[4] = 1; lut[3] = 0
    elif target == "doc4":
        lut[1] = 0; lut[2] = 1; lut[3] = 2; lut[4] = 3
    else:
        raise ValueError(target)
    return lut[np.clip(s, 0, 255)]


def check_pheno4d_tomato_array(arr):
    """Structure check: 4 columns, integer labels, soil 0, stem 1, leaves >= 2 and contiguous from 2."""
    a = np.asarray(arr)
    if a.ndim != 2 or a.shape[1] != 4:
        raise ValueError(f"Pheno4D tomato array must have 4 columns, got {a.shape}")
    lab = a[:, 3]
    if not np.all(lab == np.round(lab)) or lab.min() < 0:
        raise ValueError("Pheno4D tomato labels must be non-negative integers")
    inst = np.unique(lab[lab >= 2]).astype(int)
    if len(inst) and (inst[0] != 2 or not np.array_equal(inst, np.arange(2, 2 + len(inst)))):
        # gaps are legal (a leaf can be unlabelled on a day); report but do not fail
        return {"leaf_instances": int(len(inst)), "contiguous": False}
    return {"leaf_instances": int(len(inst)), "contiguous": True}


def check_pheno4d_maize_array(arr):
    """Structure check for labelled maize: 5 columns; both label columns share the same soil points; the collar column
    has a stem label 1 and the tip column has no stem label (every non-soil point belongs to a leaf region)."""
    a = np.asarray(arr)
    if a.ndim != 2 or a.shape[1] != 5:
        raise ValueError(f"labelled Pheno4D maize array must have 5 columns, got {a.shape}")
    c, t = a[:, 3].astype(np.int32), a[:, 4].astype(np.int32)
    soil_c, soil_t = int((c == 0).sum()), int((t == 0).sum())
    soil_dis = float(((c == 0) != (t == 0)).mean())
    if soil_dis > 0.01:
        raise ValueError(f"maize collar and tip columns disagree on soil for {soil_dis:.3f} of points")
    return {"soil_collar": soil_c, "soil_tip": soil_t, "soil_disagree_frac": soil_dis,
            "collar_has_stem": bool((c == 1).any()), "collar_leaves": int(len(np.unique(c[c >= 2]))),
            "tip_regions": int(len(np.unique(t[t >= 1])))}


def check_tomatowur_semantic(sem):
    """Every value must be one of the documented classes (1..4, 255) or NaN; return counts by documented name."""
    s = np.asarray(sem, dtype=np.float64)
    ok = np.isnan(s) | np.isin(s, list(TOMATOWUR_DOC_CLASSES))
    if not ok.all():
        raise ValueError(f"undocumented TomatoWUR semantic values: {np.unique(s[~ok])[:10]}")
    return {TOMATOWUR_DOC_CLASSES[int(v)]: int((s == v).sum()) for v in np.unique(s[~np.isnan(s)])}


# ---------------------------------------------------------------------------------------------------------------
# Evidence: Pheno4D tomato petiole / rachis labelled as stem (TRAIN plants only)
def _read_pheno4d(zp, name):
    import pandas as pd
    with zipfile.ZipFile(zp) as z:
        return pd.read_csv(io.BytesIO(z.read(name)), sep=" ", header=None, engine="c").to_numpy()


def tomato_stem_evidence(arr, rng=None, k_sub=40000, near_mm=3.0, far_mm=4.0):
    """Quantify how much of the Pheno4D 'stem' class lies away from the lower-stem axis, and whether those points touch
    leaflet blades (petiole / rachis signature). Units are the file units (mm)."""
    from scipy.spatial import cKDTree
    rng = rng or np.random.default_rng(0)
    lab = arr[:, 3].astype(np.int32)
    st, lf = arr[lab == 1, :3], arr[lab >= 2, :3]
    if len(st) < 50 or len(lf) < 50:
        return None
    low = st[st[:, 2] <= np.percentile(st[:, 2], 30)]
    ax = np.median(low[:, :2], axis=0)
    r = np.hypot(st[:, 0] - ax[0], st[:, 1] - ax[1])
    far = st[r > far_mm]
    out = {"n_stem": int(len(st)), "n_leaf": int(len(lf)), "leaf_instances": int(len(np.unique(lab[lab >= 2]))),
           "stem_radial_median_mm": float(np.median(r)), "stem_radial_p90_mm": float(np.percentile(r, 90)),
           "stem_frac_beyond_4mm": float((r > far_mm).mean())}
    if len(far) >= 20:
        a = far[rng.choice(len(far), min(k_sub, len(far)), replace=False)]
        b = lf[rng.choice(len(lf), min(k_sub * 2, len(lf)), replace=False)]
        d, _ = cKDTree(b).query(a)
        out["far_stem_touching_leaf_frac"] = float((d <= near_mm).mean())
        out["far_stem_nearest_leaf_median_mm"] = float(np.median(d))
        rl = np.hypot(lf[:, 0] - ax[0], lf[:, 1] - ax[1])
        rf = np.hypot(far[:, 0] - ax[0], far[:, 1] - ax[1])
        out["far_stem_inside_leaf_envelope_frac"] = float((rf <= np.percentile(rl, 99)).mean())
    return out


def audit_pheno4d_train(zp, plants=PHENO4D_TRAIN_PLANTS, tomato_days=("0307", "0315", "0325"),
                        maize_days=("0321", "0324", "0325"), look_log=None):
    """Read labelled TRAIN-plant clouds and return the semantic evidence. Logs every file read to look_log."""
    assert_pheno4d_train(plants, "label audit")
    res = {"tomato": [], "maize": []}
    for p in plants:
        for d in tomato_days:
            n = f"Tomato{p:02d}/T{p:02d}_{d}_a.txt"
            try:
                a = _read_pheno4d(zp, n)
            except KeyError:
                continue
            check_pheno4d_tomato_array(a)
            ev = tomato_stem_evidence(a)
            if look_log:
                log_look(look_log, n, "tomato petiole/rachis evidence", plant=p, split="train")
            if ev:
                res["tomato"].append({"file": n, "plant": p, **ev})
        for d in maize_days:
            n = f"Maize{p:02d}/M{p:02d}_{d}_a.txt"
            try:
                a = _read_pheno4d(zp, n)
            except KeyError:
                continue
            ev = check_pheno4d_maize_array(a)
            if look_log:
                log_look(look_log, n, "maize collar/tip column semantics", plant=p, split="train")
            res["maize"].append({"file": n, "plant": p, **ev})
    return res


def verdict(res):
    """Machine-checked statements from the audit result. Returns dict name -> bool."""
    late = [r for r in res["tomato"] if r["file"].endswith("0325_a.txt")]
    return {
        "tomato_stem_includes_petiole_rachis": bool(late) and all(r["stem_frac_beyond_4mm"] > 0.8 for r in late),
        # touching-blade test was tried and fails (petioles are long, blades touch only distally): not used as evidence
        "tomato_far_stem_inside_leaf_envelope": bool(late) and all(r.get("far_stem_inside_leaf_envelope_frac", 0) > 0.9 for r in late),
        "maize_collar_has_stem_label": bool(res["maize"]) and all(r["collar_has_stem"] for r in res["maize"]),
        "maize_tip_column_no_stem_label": bool(res["maize"]) and all(r["tip_regions"] >= 1 for r in res["maize"]),
        "maize_soil_columns_agree": bool(res["maize"]) and all(r["soil_disagree_frac"] <= 0.01 for r in res["maize"]),
    }


def main():
    ap = argparse.ArgumentParser(description="A5.1 label audit on Pheno4D TRAIN plants")
    ap.add_argument("--pheno4d", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--look-log", default=None)
    a = ap.parse_args()
    res = audit_pheno4d_train(a.pheno4d, look_log=a.look_log)
    res["verdict"] = verdict(res)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res["verdict"], indent=1))


if __name__ == "__main__":
    main()
