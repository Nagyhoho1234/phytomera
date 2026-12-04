"""Dataset-fix harness changes (DATASET_V2_GAP_DIAGNOSIS F4): dse window, matched-scanner-only masks, scene classes -> other."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402
import preflight as pf  # noqa: E402


def _syn():
    n = 8
    return {"split": np.array(["train"] * 6 + ["val", "test"]),
            "scanner": np.array(["tls", "tri_matched"] * 3 + ["tri_matched"] * 2),
            "day": np.array([5, 5, 30, 30, 22, 22, 5, 5]),
            "dse": np.array([4, 4, 21, 20, 21, 20, 20, 21])[:n]}


def test_masks_use_dse_and_matched_scanner_only():
    cfg = {"synthetic_early_max_dse": {"tomato": 20}, "synthetic_scanners": ["tri_matched"], "synthetic_early_max_day": {"tomato": 22}}
    tr_all, tr_early, val_early, te_early = pf.synthetic_masks(cfg, "tomato", _syn())
    assert tr_all.tolist() == [False, True, False, True, False, True, False, False]
    assert tr_early.tolist() == [False, True, False, True, False, True, False, False]  # dse 21 row 4 is scanner tls anyway; row 2 tls
    assert val_early.tolist() == [False] * 6 + [True, False]
    assert te_early.tolist() == [False] * 7 + [False]  # test row has dse 21 > 20


def test_dse_window_includes_days_beyond_legacy_day_mask():
    syn = _syn()
    syn["day"] = np.array([5, 5, 30, 30, 22, 22, 5, 5])
    cfg = {"synthetic_early_max_dse": {"tomato": 20}, "synthetic_early_max_day": {"tomato": 22}}
    _, tr_early, _, _ = pf.synthetic_masks(cfg, "tomato", syn)
    assert bool(tr_early[3])  # sim day 30 but dse 20: inside the Pheno4D window
    legacy = {"synthetic_early_max_day": {"tomato": 22}}
    _, tr_leg, _, _ = pf.synthetic_masks(legacy, "tomato", syn)
    assert not bool(tr_leg[3])


def test_scene_classes_map_to_other():
    for crop in ("tomato", "maize"):
        lut = common.synth_map(crop)
        assert int(lut[18]) == 0 and int(lut[19]) == 0
