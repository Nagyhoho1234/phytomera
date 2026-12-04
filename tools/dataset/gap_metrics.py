"""A3 domain-gap metrics v2: pure numpy functions (no file or dataset I/O), unit-tested on tiny arrays.

Used by domain_gap.py. Spec: docs/TRACK_A_IMPROVEMENT_PLAN.md section 2 (D1-D9) and A5.4.
Real data (Pheno4D, TomatoWUR) is evaluation-only: nothing here may feed real statistics back into generation.

Point groups used everywhere: 0 soil/other-scene, 1 stem (stem, petiole, rachis), 2 leaf (leaf blade, cotyledon),
3 other plant organs (fruit, flower, ...). The mapping from CropSim organ classes to groups is `group_from_synthetic`.
"""

import hashlib

import numpy as np

RADIUS_H = 1.2      # same normalisation as tools/ml/common.py: 1 unit = RADIUS_H plant heights
VOXEL = 0.012       # normalised voxel edge used at the network input
N_POINTS = 4096     # network input size; clouds with fewer occupied voxels are padded with duplicates
MIN_LEAF_PTS = 30
STEM_CLASSES = (1, 16, 17)   # stem, petiole, rachis (16/17 appear from dataset v2 on)
LEAF_CLASSES = (2, 11)       # leaf blade, cotyledon
GROUPS = ("soil", "stem", "leaf", "other")

# [D] acceptance thresholds, fixed 2026-12-04 in docs/TRACK_A_IMPROVEMENT_PLAN.md section 2 (before any new measurement)
THRESHOLDS = {
    "D1_stem_radial_ratio": [0.5, 2.0],
    "D1_stem_share_ratio": [0.67, 1.5],
    "D2_height_ratio": [0.67, 1.5],
    "D2_leaf_share_min": 0.10,
    "D3_sparse_cloud_share_max": 0.05,
    "D3_voxel_occupancy_ratio": [0.5, 2.0],
    "D3_nn_spacing_ratio": [0.5, 2.0],
    "D4_duplicate_rate_max": 0.01,
    "D4_train_seeds_min": 40,
    "D5_soil_radial_ratio": [0.67, 1.5],
}


SCENE_CLASSES = (18, 19)


def group_from_synthetic(organ_class, organ_id):
    """CropSim organ class / id arrays -> point group array (uint8)."""
    g = np.full(len(organ_class), 3, np.uint8)
    g[np.isin(organ_class, STEM_CLASSES)] = 1
    g[np.isin(organ_class, LEAF_CLASSES)] = 2
    # Scene classes 18 (support pole) and 19 (pot rim) are scene, not plant: group 0 (diagnosis F4c; P01 p6, P02 p9)
    g[(organ_id == 0) | (organ_class == 0) | np.isin(organ_class, SCENE_CLASSES)] = 0
    return g


def normalise(xyz, has_soil=True, radius_h=RADIUS_H):
    """Label-free normalisation identical to tools/ml/common.normalise.
    Returns (p float32 normalised, keep bool mask over input, H in input units, unit in input units)."""
    xyz = np.asarray(xyz, np.float64)
    z = xyz[:, 2]
    z0 = np.median(z[z <= np.percentile(z, 10)]) if has_soil else z.min()
    H = max(float(np.percentile(z, 99.9) - z0), 1e-9)
    up = z > z0 + 0.15 * H
    axis = np.median(xyz[up, :2], axis=0) if up.sum() > 20 else np.median(xyz[:, :2], axis=0)
    p = xyz.copy()
    p[:, :2] -= axis
    p[:, 2] -= z0
    unit = radius_h * H
    p /= unit
    keep = (p[:, 0] ** 2 + p[:, 1] ** 2 <= 1.0) & (p[:, 2] >= -0.25) & (p[:, 2] <= 1.0 / radius_h + 0.05)
    return p[keep].astype(np.float32), keep, H, unit


def occupied_voxels(p, voxel=VOXEL):
    """Number of occupied voxels of edge `voxel` (normalised units). The network sees at most this many distinct points."""
    if len(p) == 0:
        return 0
    k = np.floor(np.asarray(p, np.float64) / voxel).astype(np.int64)
    k = (k[:, 0] + 4096) * 16777216 + (k[:, 1] + 4096) * 4096 + (k[:, 2] + 4096)
    return int(len(np.unique(k)))


def class_shares(group):
    """Point shares per group over all points, plus stem/leaf shares over plant points (stem+leaf+other)."""
    n = max(len(group), 1)
    c = np.bincount(group, minlength=4).astype(float)
    plant = max(c[1:].sum(), 1.0)
    out = {f"share_{name}": float(c[i] / n) for i, name in enumerate(GROUPS)}
    out["plant_stem_share"] = float(c[1] / plant)
    out["plant_leaf_share"] = float(c[2] / plant)
    out["stem_of_stemleaf"] = float(c[1] / max(c[1] + c[2], 1.0))   # D1 definition: stem / (stem + leaf)
    out["counts"] = [int(v) for v in c]
    return out


def class_signature(p, group):
    """Per-class geometric signature in normalised coordinates: z and radial distance p10/p50/p90 per group."""
    out = {}
    r = np.hypot(p[:, 0], p[:, 1])
    for i, name in enumerate(GROUPS):
        m = group == i
        if m.sum() < 5:
            continue
        for key, v in (("z", p[m, 2]), ("r", r[m])):
            q = np.percentile(v, [10, 50, 90])
            out[f"{name}_{key}10"], out[f"{name}_{key}50"], out[f"{name}_{key}90"] = (float(x) for x in q)
    return out


def leaf_lengths(xyz, leaf_ids):
    """First-principal-axis extent (p1-p99) of each leaf instance with at least MIN_LEAF_PTS points, in input units."""
    lens = []
    if not (leaf_ids > 0).any():
        return lens
    order = np.argsort(leaf_ids, kind="stable")
    s = leaf_ids[order]
    starts = np.flatnonzero(np.r_[True, s[1:] != s[:-1]])
    ends = np.r_[starts[1:], len(s)]
    for a, b in zip(starts, ends):
        if s[a] == 0 or b - a < MIN_LEAF_PTS:
            continue
        q = xyz[order[a:b]].astype(np.float64)
        q -= q.mean(0)
        _, vec = np.linalg.eigh(np.cov(q.T))
        t = q @ vec[:, -1]
        lens.append(float(np.percentile(t, 99) - np.percentile(t, 1)))
    return lens


def nn_spacing(p_plant, n_query=20000, seed=0):
    """Median nearest-neighbour distance of plant points (input units of p_plant)."""
    from scipy.spatial import cKDTree
    if len(p_plant) < 50:
        return float("nan")
    rng = np.random.default_rng(seed)
    tree = cKDTree(p_plant)
    q = p_plant[rng.choice(len(p_plant), min(n_query, len(p_plant)), replace=False)]
    d, _ = tree.query(q, k=2)
    return float(np.median(d[:, 1]))


def content_hash(*arrays):
    h = hashlib.sha256()
    for a in arrays:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def duplicate_rate(hashes):
    """Share of clouds that are byte-identical copies of an earlier cloud: 1 - unique/total."""
    hashes = list(hashes)
    return 0.0 if not hashes else 1.0 - len(set(hashes)) / len(hashes)


def cloud_record(xyz, group, leaf_ids, has_soil=True):
    """All per-cloud v2 metrics for one cloud (xyz in metres, or any unit: lengths come back in the input unit via unit_in)."""
    p, keep, H, unit = normalise(xyz, has_soil)
    g = group[keep]
    plant = g != 0
    rec = {"points": int(len(xyz)), "kept_points": int(keep.sum()), "H_in": H, "unit_in": unit,
           "nvox": occupied_voxels(p)}
    rec.update(class_shares(g))
    rec.update(class_signature(p, g))
    nn = nn_spacing(p[plant])
    rec["nn_norm"] = nn
    ll = leaf_lengths(np.asarray(xyz)[keep], np.where(g == 2, leaf_ids[keep], 0))
    rec["leaf_count"] = len(ll)
    rec["leaf_lengths_in"] = ll
    return rec


# ---------------------------------------------------------------- aggregation and checks

def central80(values):
    v = np.asarray([x for x in values if np.isfinite(x)], float)
    if len(v) == 0:
        return None
    return [float(x) for x in np.percentile(v, [10, 50, 90])]


def coverage(real_band, syn_band):
    """Fraction of the real central-80 % interval [p10, p90] covered by the synthetic one (0 to 1)."""
    if real_band is None or syn_band is None:
        return None
    lo, hi = max(real_band[0], syn_band[0]), min(real_band[2], syn_band[2])
    width = real_band[2] - real_band[0]
    if width <= 0:
        return 1.0 if syn_band[0] <= real_band[1] <= syn_band[2] else 0.0
    return float(max(hi - lo, 0.0) / width)


def ratio(num, den):
    if num is None or den is None or not np.isfinite(num) or not np.isfinite(den) or den == 0:
        return None
    return float(num / den)


def _check(name, value, rule):
    """rule: ("range", lo, hi), ("<=", x), (">=", x) or (">", x). Status pass / fail / not_assessed."""
    rec = {"name": name, "value": value, "rule": list(rule)}
    if value is None:
        rec["status"] = "not_assessed"
        return rec
    k = rule[0]
    ok = (rule[1] <= value <= rule[2]) if k == "range" else value <= rule[1] if k == "<=" else value >= rule[1] if k == ">=" else value > rule[1]
    rec["status"] = "pass" if ok else "fail"
    return rec


def _col(df, name):
    import pandas as pd
    return df[name] if name in df else pd.Series(dtype=float)


def _med(series):
    s = series.dropna()
    return float(s.median()) if len(s) else None


def evaluate_checks(real, syn, crop, profile, n_points=N_POINTS, thr=THRESHOLDS, real_max_day=None):
    """D1-D5 checks for one (crop, scanner profile). `real` and `syn` are DataFrames of per-cloud records
    (real: Pheno4D of this crop; syn: synthetic of this crop and this profile, all variants, all days).
    The matched window is days 1..real_max_day since emergence (day = days_since_emergence + 1)."""
    rmax = real_max_day or int(real.day.max())
    rw = real[real.day.between(1, rmax)]
    sw = syn[syn.day.between(1, rmax)]
    out = {"crop": crop, "profile": profile, "window_days": [1, rmax], "real_clouds": int(len(rw)), "synthetic_clouds": int(len(sw))}
    if len(sw) == 0:
        out["note"] = "no synthetic clouds in the matched window"
    d = {}
    # D1: label parity (stem radial median and stem share vs real)
    d["D1"] = [
        _check("stem radial median ratio (synthetic/real)", ratio(_med(_col(sw, "stem_r50")),
                                                                  _med(_col(rw, "stem_r50"))), ("range", *thr["D1_stem_radial_ratio"])),
        _check("stem share of stem+leaf points ratio", ratio(_med(sw.stem_of_stemleaf), _med(rw.stem_of_stemleaf)), ("range", *thr["D1_stem_share_ratio"])),
    ]
    # D2: stage match (height ratio, per-variant leaf share at every matched day)
    leaf_bad = []
    if len(sw):
        g = sw.groupby(["variant", "day"]).plant_leaf_share.median()
        leaf_bad = [{"variant": v, "day": int(dd), "leaf_share": float(x)} for (v, dd), x in g.items() if x <= thr["D2_leaf_share_min"]]
        min_share = float(g.min())
    else:
        min_share = None
    d["D2"] = [
        _check("height ratio (synthetic/real, matched window)", ratio(_med(sw.height_mm), _med(rw.height_mm)), ("range", *thr["D2_height_ratio"])),
        _check("min per-variant per-day median leaf share of plant points", min_share, (">", thr["D2_leaf_share_min"])),
    ]
    d["D2"][1]["offending_variant_days"] = leaf_bad
    sl, rl = [v for L in sw.leaf_lengths_mm for v in L] if len(sw) else [], [v for L in rw.leaf_lengths_mm for v in L]
    d["D2_info"] = {"leaf_length_ratio_median": ratio(float(np.median(sl)) if sl else None, float(np.median(rl)) if rl else None),
                    "note": "reported only; leaf instance granularity differs (tomato leaflets vs whole leaves)"}
    # D3: density at the network input
    sparse = float((sw.nvox < n_points).mean()) if len(sw) else None
    d["D3"] = [
        _check("share of clouds with occupied voxels < 4096", sparse, ("<=", thr["D3_sparse_cloud_share_max"])),
        _check("median occupied voxels ratio (synthetic/real)", ratio(_med(sw.nvox), _med(rw.nvox)), ("range", *thr["D3_voxel_occupancy_ratio"])),
        _check("normalised NN spacing ratio (synthetic/real)", ratio(_med(sw.nn_norm), _med(rw.nn_norm)), ("range", *thr["D3_nn_spacing_ratio"])),
    ]
    # D4: diversity (duplicates over ALL clouds of this crop and profile, not only the window)
    dup = duplicate_rate(syn.hash) if len(syn) else None
    seeds = int(syn[syn.split == "train"].seed.nunique()) if len(syn) else None
    d["D4"] = [
        _check("content-hash duplicate rate", dup, ("<=", thr["D4_duplicate_rate_max"])),
        _check("train seeds", seeds, (">=", thr["D4_train_seeds_min"])),
    ]
    # D5: soil extent (the support-pole check needs scene metadata and is not assessed here)
    d["D5"] = [
        _check("soil radial median ratio (synthetic/real)", ratio(_med(_col(sw, "soil_r50")),
                                                                  _med(_col(rw, "soil_r50"))), ("range", *thr["D5_soil_radial_ratio"])),
        {"name": "support pole labelled other", "value": None, "rule": "scene metadata", "status": "not_assessed"},
    ]
    for k in ("D1", "D2", "D3", "D4", "D5"):
        st = [c["status"] for c in d[k]]
        d[k + "_status"] = "fail" if "fail" in st else ("pass" if "pass" in st else "not_assessed")
    out["checks"] = d
    return out


TRAITS = (("height_mm", "height (mm)"), ("leaf_count", "leaf instances"), ("leaf_length_mm", "leaf length (mm)"), ("stem_of_stemleaf", "stem share of stem+leaf"))


def stage_windows(crop, real_max_day):
    """Three equal stage windows over the real day range plus an open 'later' window (synthetic only)."""
    a = max(real_max_day // 3, 1)
    b = max(2 * real_max_day // 3, a + 1)
    return [(1, a), (a + 1, b), (b + 1, real_max_day), (real_max_day + 1, 10 ** 6)]


def trait_values(df, trait):
    if trait == "leaf_length_mm":
        return [v for L in df.leaf_lengths_mm for v in L]
    return df[trait].dropna().tolist()


def stage_window_table(real, syn, crop, profile, real_max_day):
    """D8: per window and variant, p10/p50/p90 of each trait for synthetic, real band, and central-80 % coverage of the real band."""
    rows = []
    for lo, hi in stage_windows(crop, real_max_day):
        rw = real[real.day.between(lo, hi)]
        for variant, sv in list(syn.groupby("variant")) + [("all", syn)]:
            sw = sv[sv.day.between(lo, hi)]
            if len(sw) == 0:
                continue
            for trait, label in TRAITS:
                sb, rb = central80(trait_values(sw, trait)), central80(trait_values(rw, trait)) if len(rw) else None
                rows.append({"crop": crop, "profile": profile, "window": [lo, min(hi, 999)], "variant": variant, "trait": trait,
                             "synthetic_clouds": int(len(sw)), "real_clouds": int(len(rw)), "synthetic_p10_p50_p90": sb,
                             "real_p10_p50_p90": rb, "coverage_of_real_central80": coverage(rb, sb)})
    return rows
