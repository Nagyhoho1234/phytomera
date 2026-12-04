"""Shared definitions for the A4 sim-to-real baseline: label harmonisation and cloud normalisation.

All real data (Pheno4D, TomatoWUR) are untrusted, held out from any simulator tuning, and are only read here.
Run every script with `python -I -X utf8` from outside the data directories.
"""
import numpy as np

N_POINTS = 4096          # [D] fixed point count per sample, both domains
RADIUS_H = 1.2           # [D] crop radius around the plant axis, in plant heights; also the unit length
VOXEL = 0.012            # [D] voxel edge in normalised units (1 unit = 1.2 plant heights), common to all domains
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import labels as _labels  # noqa: E402  (A5.1: label semantics and mapping tables live in labels.py)
from labels import CLASSES, IGNORE  # noqa: E402,F401  (re-exported: A5.0 and prep.py import them from here)


def synth_map(crop, petiole_as="stem"):
    """CropSim organ_class -> common class (255 = ignored). Shim over labels.synth_lut; v1 data never contain
    classes 16/17, so the default behaves exactly as in A4. petiole_as selects the sensitivity arm ('leaf')."""
    return _labels.synth_lut(_labels.crop_target(crop), petiole_as)


def pheno4d_labels(crop, arr):
    """Pheno4D labelled array -> common classes (see labels.pheno4d_labels)."""
    return _labels.pheno4d_labels(crop, arr)


def tomatowur_labels(sem):
    """TomatoWUR semantic -> common 3 classes (see labels.tomatowur_labels for the documented 4-class table)."""
    return _labels.tomatowur_labels(sem, "common3")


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
