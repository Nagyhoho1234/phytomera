"""Shared definitions for the A4 sim-to-real baseline: label harmonisation and cloud normalisation.

All real data (Pheno4D, TomatoWUR) are untrusted, held out from any simulator tuning, and are only read here.
Run every script with `python -I -X utf8` from outside the data directories.
"""
import numpy as np

N_POINTS = 4096          # [D] fixed point count per sample, both domains
RADIUS_H = 1.2           # [D] crop radius around the plant axis, in plant heights; also the unit length
VOXEL = 0.012            # [D] voxel edge in normalised units (1 unit = 1.2 plant heights), common to all domains
IGNORE = 255

# Common class sets [D]
CLASSES = {
    "tomato": ["other", "stem", "leaf"],   # other = soil, pot, support pole
    "maize": ["other", "plant"],           # Pheno4D maize labels do not give a clean stem/leaf split (see report)
}


def synth_map(crop):
    """CropSim organ_class -> common class (255 = ignored in loss and metrics)."""
    lut = np.full(32, IGNORE, np.uint8)
    if crop == "tomato":
        lut[0] = 0; lut[3] = 0            # soil, root (never above ground)
        lut[1] = 1                         # stem
        lut[2] = 2; lut[11] = 2            # leaf, cotyledon
        # flower 4, fruit 5, inflorescence 14, seed 10 etc. stay ignored: no real counterpart in the seedling test set
    elif crop == "maize":
        lut[0] = 0; lut[3] = 0
        for c in (1, 2, 7, 8, 11, 12, 13, 10):  # stem, leaf, kernel, ear, cotyledon, tassel, coleoptile, seed
            lut[c] = 1
    return lut


def pheno4d_labels(crop, arr):
    """arr: Pheno4D labelled array. Tomato: col3 0 soil, 1 stem, >=2 leaf instances. Maize: col3 0 soil, else plant."""
    lab = arr[:, 3].astype(np.int32)
    if crop == "tomato":
        return np.where(lab == 0, 0, np.where(lab == 1, 1, 2)).astype(np.uint8)
    return (lab > 0).astype(np.uint8)


def tomatowur_labels(sem):
    """TomatoWUR semantic: 1 leaf, 2 main stem, 3 pole, 4 side stem (inferred from counts/geometry, see report)."""
    lut = np.full(256, IGNORE, np.uint8)
    lut[1] = 2; lut[2] = 1; lut[4] = 1; lut[3] = 0
    return lut[sem.astype(np.int32)]


def normalise(xyz, lab, has_soil=True):
    """Label-free normalisation. Returns (xyz_norm float32, lab, H) cropped to radius RADIUS_H*H around the plant axis.
    z0 = median z of the lowest 10 % of points (soil plane; plain minimum when the cloud has no soil), H = p99.9 z - z0,
    axis = median xy of points higher than z0 + 0.15 H. Unit length = RADIUS_H * H."""
    xyz = xyz.astype(np.float64)
    z = xyz[:, 2]
    if has_soil:
        lo = z <= np.percentile(z, 10)
        z0 = np.median(z[lo])
    else:
        z0 = z.min()
    H = max(np.percentile(z, 99.9) - z0, 1e-6)
    up = z > z0 + 0.15 * H
    axis = np.median(xyz[up, :2], axis=0) if up.sum() > 20 else np.median(xyz[:, :2], axis=0)
    p = xyz.copy()
    p[:, :2] -= axis
    p[:, 2] -= z0
    unit = RADIUS_H * H
    p /= unit
    keep = (p[:, 0] ** 2 + p[:, 1] ** 2 <= 1.0) & (p[:, 2] >= -0.25) & (p[:, 2] <= 1.0 / RADIUS_H + 0.05)
    return p[keep].astype(np.float32), lab[keep], float(H)


def voxel_sample(p, lab, rng, k=1, n=N_POINTS, voxel=VOXEL):
    """Voxel-downsample (one random point per voxel) then draw k independent fixed-size subsets."""
    if len(p) == 0:
        return None
    order = rng.permutation(len(p))
    p, lab = p[order], lab[order]
    key = np.floor(p / voxel).astype(np.int64)
    key = (key[:, 0] + 4096) * 16777216 + (key[:, 1] + 4096) * 4096 + (key[:, 2] + 4096)
    _, idx = np.unique(key, return_index=True)
    p, lab = p[idx], lab[idx]
    nv = len(p)
    xs, ys = [], []
    for _ in range(k):
        sel = rng.choice(nv, n, replace=nv < n)
        xs.append(p[sel]); ys.append(lab[sel])
    return np.stack(xs), np.stack(ys), nv
