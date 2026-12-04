import numpy as np
import pytest

import preflight as pf
from conftest import N, make_set
from trainer import metrics


def test_class_histogram_flags_collapsed_class():
    rng = np.random.default_rng(0)
    Y = rng.integers(0, 3, (6, 100)).astype(np.uint8)
    Y[3:][Y[3:] == 2] = 0  # leaf missing in the second group
    r = pf.class_histograms(Y, {"ok": np.arange(3), "collapsed": np.arange(3, 6)}, 3)
    assert r["status"] == "fail" and any("collapsed" in v for v in r["violations"])
    assert pf.class_histograms(Y[:3], {"ok": np.arange(3)}, 3)["status"] == "pass"


def test_class_histogram_ignore_share_reported():
    Y = np.full((2, 10), 255, np.uint8)
    Y[:, :5] = np.array([0, 1, 2, 0, 1])
    r = pf.class_histograms(Y, {"g": np.arange(2)}, 3)
    assert r["groups"]["g"]["ignore_share"] == pytest.approx(0.5)


def test_signature_ratio_warns_on_petiole_like_mismatch():
    rng = np.random.default_rng(1)
    Xa, Ya = make_set(rng, 8)
    sig = pf.class_signature(Xa, Ya, 3)
    assert pf.compare_signatures(sig, sig)["status"] == "pass"
    Xb = Xa.copy()
    Xb[Ya == 1, :2] *= 10  # real stem much wider than synthetic
    r = pf.compare_signatures(sig, pf.class_signature(Xb, Ya, 3))
    assert r["status"] == "warn" and "class 1 r" in r["warnings"][0]


def test_select_real_train_budgets_and_holdout():
    plant = np.repeat(np.arange(1, 8), 3)
    day = np.tile([1, 5, 9], 7)
    pool = [1, 2, 3, 4]
    m, pl = pf.select_real_train(plant, day, pool, "p1", 2)
    assert pl == [3] and set(plant[m]) == {3} and m.sum() == 3
    m, pl = pf.select_real_train(plant, day, pool, 4, 0)
    assert sorted(pl) == pool
    m, pl = pf.select_real_train(plant, day, pool, "c1", 1)
    assert m.sum() == 1 and plant[m][0] == pool[1]
    for s in range(6):
        for b in ("c1", "p1", "p4", 3):
            assert not set(pf.select_real_train(plant, day, pool, b, s)[1]) & {5, 6, 7}


def _leak(**over):
    a = dict(syn_seed=np.array([1, 2, 10]), syn_split=np.array(["train", "train", "test"]), p4_plant=np.repeat(np.arange(1, 8), 2),
             test_plants=[5, 6, 7], pool=[1, 2, 3, 4], budgets=["p1", "c1"], seeds=[0, 1], p4_day=np.tile([1, 2], 7),
             train_hash_sets={"t": ["a", "b"]}, test_hash_sets={"e": ["c"]})
    a.update(over)
    return pf.leakage_checks(**a)


def test_leakage_clean_and_each_violation():
    assert _leak()["status"] == "pass"
    assert _leak(syn_seed=np.array([1, 2, 2]))["status"] == "fail"             # seed shared across splits
    assert _leak(test_plants=[4, 5, 6])["status"] == "fail"                      # train pool overlaps test
    assert _leak(test_hash_sets={"e": ["b"]})["status"] == "fail"                # content hash overlap
    assert _leak(pool=[1, 2, 3, 5], test_plants=[5, 6, 7])["status"] == "fail"


def test_array_hashes_detect_duplicates():
    rng = np.random.default_rng(2)
    X, _ = make_set(rng, 5)
    assert pf.duplicate_rate(X) == 0
    X[3] = X[0]
    assert pf.duplicate_rate(X) == pytest.approx(0.2)
    assert pf.duplicates_check({"d": X}, dedup=False)["status"] == "fail"
    assert pf.duplicates_check({"d": X}, dedup=True)["status"] == "warn"
    assert len(pf.array_hashes(np.zeros((2, 3, N, 3), np.float32))) == 6


def test_density_thresholds():
    assert pf.density_check({"a": np.full(10, 9000)}, n_points=4096)["status"] == "pass"
    assert pf.density_check({"a": np.r_[np.full(7, 100), np.full(3, 9000)]}, n_points=4096)["status"] == "fail"
    assert pf.density_check({"a": np.r_[np.full(3, 100), np.full(7, 9000)]}, n_points=4096)["status"] == "warn"
    assert pf.density_check({"a": np.full(10, 100)}, 4096, allow_sparse=("a",))["status"] == "warn"  # waived: reported, not fatal


def test_trivial_baseline_floor_is_above_chance_on_separable_data():
    rng = np.random.default_rng(3)
    Xa, Ya = make_set(rng, 20)
    Xb, Yb = make_set(rng, 8)
    r = pf.trivial_baselines(Xa, Ya, Xb, Yb, 3, metrics)["baselines"]
    assert r["height_radius"]["oa"] > 0.7 and r["height"]["oa"] > 0.5
    tree = pf.fit_rule(pf._features(Xa, "height"), Ya.reshape(-1), 3, 2)
    assert set(np.unique(pf.apply_rule(tree, pf._features(Xb, "height")))) <= {0, 1, 2}


def test_run_cpu_checks_on_tiny_caches(tiny_data):
    from conftest import tiny_cfg
    cfg = tiny_cfg(tiny_data)
    syn, p4, wur = pf.load_arrays(cfg, "tomato")
    rep, code = pf.run_cpu_checks(cfg, "tomato", syn, p4, wur, log=lambda m: None)
    assert code == 0, rep["checks"]
    assert set(rep["checks"]) >= {"class_histograms", "signature", "leakage", "duplicates", "density", "normalisation",
                                  "trivial_baselines", "ignore_share"}
    # leak a test cloud into training -> hold-out violation exit 14
    syn["X"][0] = p4["X"][np.isin(p4["plant"], [5])][0, 0]
    rep, code = pf.run_cpu_checks(cfg, "tomato", syn, p4, wur, log=lambda m: None)
    assert code == 14
    # waivers never apply to leakage
    cfg["waive"] = ["leakage"]
    assert pf.run_cpu_checks(cfg, "tomato", syn, p4, wur, log=lambda m: None)[1] == 14
