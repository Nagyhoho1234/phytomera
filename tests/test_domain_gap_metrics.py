"""A5.4: unit tests of tools/dataset/gap_metrics.py on tiny synthetic arrays."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "dataset"))
import gap_metrics as gm  # noqa: E402


def test_group_mapping():
    c = np.array([0, 1, 16, 17, 2, 11, 14, 2], np.uint16)
    i = np.array([0, 5, 6, 7, 8, 9, 10, 0], np.uint32)
    assert gm.group_from_synthetic(c, i).tolist() == [0, 1, 1, 1, 2, 2, 3, 0]


def test_occupied_voxels_and_duplicates():
    p = np.array([[0, 0, 0], [0.001, 0.001, 0.001], [0.5, 0, 0], [0.5, 0.001, 0]], np.float32)
    assert gm.occupied_voxels(p) == 2
    assert gm.occupied_voxels(np.zeros((0, 3), np.float32)) == 0
    assert gm.duplicate_rate(["a", "a", "b", "c"]) == 0.25
    assert gm.duplicate_rate([]) == 0.0
    a = np.arange(6, dtype=np.float32)
    assert gm.content_hash(a) == gm.content_hash(a.copy()) != gm.content_hash(a + 1)


def test_class_shares_expose_leafless_variant():
    g = np.array([0] * 8 + [1] * 99 + [2] * 1, np.uint8)
    s = gm.class_shares(g)
    assert abs(s["plant_leaf_share"] - 0.01) < 1e-9 and abs(s["stem_of_stemleaf"] - 0.99) < 1e-9
    assert s["counts"] == [8, 99, 1, 0]


def _plant(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    soil = np.c_[rng.uniform(-.5, .5, (n, 2)), rng.normal(0, 1e-3, n)]
    zs = rng.uniform(0, 1, n)
    stem = np.c_[rng.normal(0, .005, (n, 2)), zs]
    ang = rng.uniform(0, 2 * np.pi, n)
    r = rng.uniform(.05, .3, n)
    leaf = np.c_[r * np.cos(ang), r * np.sin(ang), rng.uniform(.5, .95, n)]
    xyz = np.vstack([soil, stem, leaf]).astype(np.float32)
    g = np.r_[np.zeros(n), np.ones(n), np.full(n, 2)].astype(np.uint8)
    return xyz, g


def test_normalise_and_signature():
    xyz, g = _plant()
    p, keep, H, unit = gm.normalise(xyz)
    assert abs(H - 1.0) < 0.05 and abs(unit - 1.2 * H) < 1e-9
    assert np.hypot(p[:, 0], p[:, 1]).max() <= 1.0 + 1e-6
    sig = gm.class_signature(p, g[keep])
    assert sig["stem_r50"] < sig["leaf_r50"] and sig["soil_z50"] < 0.01 and 0.3 < sig["stem_z50"] < 0.6


def test_cloud_record_and_leaf_lengths():
    xyz, g = _plant()
    ids = np.where(g == 2, 7, 0)
    rec = gm.cloud_record(xyz, g, ids)
    assert rec["leaf_count"] == 1 and rec["nvox"] > 100 and 0.45 < rec["stem_of_stemleaf"] < 0.55
    assert np.isfinite(rec["nn_norm"]) and rec["nn_norm"] > 0
    line = np.c_[np.linspace(0, 10, 100), np.zeros(100), np.zeros(100)]
    assert abs(gm.leaf_lengths(line, np.ones(100, int))[0] - 9.8) < 0.1


def test_coverage_and_ratio():
    assert gm.coverage([0, 5, 10], [0, 5, 10]) == 1.0
    assert gm.coverage([0, 5, 10], [5, 6, 15]) == 0.5
    assert gm.coverage([0, 5, 10], [20, 21, 30]) == 0.0
    assert gm.coverage(None, [0, 1, 2]) is None
    assert gm.ratio(2.0, 4.0) == 0.5 and gm.ratio(1.0, 0.0) is None and gm.ratio(None, 1.0) is None


def _real(n=12):
    return pd.DataFrame([{"day": 1 + i % 3, "stem_r50": 0.2, "stem_of_stemleaf": 0.2, "height_mm": 100.0, "nvox": 20000,
                          "nn_norm": 0.002, "soil_r50": 0.5, "leaf_lengths_mm": [30.0], "leaf_count": 1,
                          "plant_leaf_share": 0.8} for i in range(n)])


def _syn(leaf_share=0.5, nvox=20000, stem_r=0.2, dup=False, seeds=50):
    rows = []
    for k in range(seeds):
        for v in "FBS":
            rows.append({"day": 1 + k % 3, "variant": v, "split": "train", "seed": k, "stem_r50": stem_r,
                         "stem_of_stemleaf": 0.2, "height_mm": 110.0, "nvox": nvox, "nn_norm": 0.002, "soil_r50": 0.5,
                         "leaf_lengths_mm": [33.0], "leaf_count": 1, "plant_leaf_share": leaf_share,
                         "hash": "same" if dup else f"{k}{v}"})
    return pd.DataFrame(rows)


def test_checks_all_pass_on_matched_data():
    c = gm.evaluate_checks(_real(), _syn(), "tomato", "triangulation_pheno4d")["checks"]
    assert [c[k + "_status"] for k in ("D1", "D2", "D3", "D4", "D5")] == ["pass"] * 5
    assert c["D5"][1]["status"] == "not_assessed"


def test_checks_fail_on_known_defects():
    s = _syn(nvox=2000, stem_r=0.02, dup=True, seeds=12)
    s.loc[s.variant == "S", "plant_leaf_share"] = 0.002
    c = gm.evaluate_checks(_real(), s, "tomato", "tls_field_registered")["checks"]
    assert c["D1_status"] == "fail" and c["D3_status"] == "fail" and c["D4_status"] == "fail" and c["D2_status"] == "fail"
    assert {b["variant"] for b in c["D2"][1]["offending_variant_days"]} == {"S"}
    assert c["D3"][0]["value"] == 1.0


def test_stage_window_table_and_coverage():
    rows = gm.stage_window_table(_real(), _syn(), "tomato", "p", 3)
    h = [r for r in rows if r["variant"] == "all" and r["trait"] == "height_mm"]
    assert h and all(r["synthetic_p10_p50_p90"] == [110.0] * 3 for r in h)
    assert any(r["real_p10_p50_p90"] == [100.0] * 3 for r in h)
