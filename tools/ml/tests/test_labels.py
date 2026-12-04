"""A5.1 label semantics, mapping tables and hold-out helpers. Run: python -I -X utf8 -m pytest tools/ml/tests -q"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common  # noqa: E402
import labels as L  # noqa: E402

ZIP = Path("E:/Paradicsom_fejlődés/data_external/Pheno4D/Pheno4D.zip")


def test_v1_shims_unchanged():
    # A4 behaviour for the public common.py functions
    lut = common.synth_map("tomato")
    assert [int(lut[c]) for c in (0, 3, 1, 2, 11, 4, 5, 14, 10)] == [0, 0, 1, 2, 2, 255, 255, 255, 255]
    m = common.synth_map("maize")
    assert [int(m[c]) for c in (0, 3, 1, 2, 7, 8, 11, 12, 13, 10, 4)] == [0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 255]
    arr = np.array([[0, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 2], [0, 0, 0, 9]], float)
    assert common.pheno4d_labels("tomato", arr).tolist() == [0, 1, 2, 2]
    arr5 = np.array([[0, 0, 0, 0, 0], [0, 0, 0, 1, 1], [0, 0, 0, 2, 3]], float)
    assert common.pheno4d_labels("maize", arr5).tolist() == [0, 1, 1]
    assert common.tomatowur_labels(np.array([1., 2., 3., 4., 255., np.nan])).tolist() == [2, 1, 0, 1, 255, 255]
    assert common.CLASSES["tomato"] == ["other", "stem", "leaf"] and common.IGNORE == 255


@pytest.mark.parametrize("target", ["pheno4d_tomato", "tomatowur"])
def test_petiole_rachis_policies(target):
    for pol, expect in (("stem", 1), ("leaf", 2), ("ignore", 255)):
        lut = L.synth_lut(target, pol)
        assert int(lut[L.PETIOLE]) == expect and int(lut[L.RACHIS]) == expect
        assert int(lut[2]) == 2 and int(lut[1]) == 1       # blades stay leaf, stem stays stem
    assert int(common.synth_map("tomato", "leaf")[16]) == 2
    with pytest.raises(ValueError):
        L.synth_lut(target, "bogus")


def test_maize_ignores_petiole_classes_and_tables_are_complete():
    lut = L.synth_lut("pheno4d_maize")
    assert int(lut[L.PETIOLE]) == 255 and int(lut[L.RACHIS]) == 255
    for t in L.TARGETS:
        lut = L.synth_lut(t)
        assert lut.shape == (32,) and set(np.unique(lut)) <= set(range(len(L.TARGETS[t]))) | {255}
    assert set(L.CROPSIM_CLASSES) == set(range(18))
    assert L.CROPSIM_CLASSES[16] == "petiole" and L.CROPSIM_CLASSES[17] == "rachis"


def test_pheno4d_maize_schemes():
    a = np.array([[0, 0, 0, 0, 0], [0, 0, 0, 1, 2], [0, 0, 0, 3, 1]], float)
    assert L.pheno4d_maize_labels(a, "collar").tolist() == [0, 1, 1]
    assert L.pheno4d_maize_labels(a, "tip").tolist() == [0, 1, 1]
    assert L.pheno4d_maize_labels(a, "collar3").tolist() == [0, 1, 2]
    info = L.check_pheno4d_maize_array(np.array([[0, 0, 0, 0, 0], [0, 0, 0, 1, 1], [0, 0, 0, 2, 2]], float))
    assert info["collar_has_stem"] and info["tip_regions"] == 2
    bad = np.array([[0, 0, 0, 0, 1]] * 10 + [[0, 0, 0, 1, 0]] * 10, float)
    with pytest.raises(ValueError):
        L.check_pheno4d_maize_array(bad)
    with pytest.raises(ValueError):
        L.check_pheno4d_maize_array(np.zeros((3, 4)))


def test_tomatowur_documented_classes():
    sem = np.array([1., 2., 3., 4., 255., np.nan, 1.])
    assert L.tomatowur_labels(sem, "common3").tolist() == [2, 1, 0, 1, 255, 255, 2]
    assert L.tomatowur_labels(sem, "doc4").tolist() == [0, 1, 2, 3, 255, 255, 0]
    counts = L.check_tomatowur_semantic(sem)
    assert counts["leaf"] == 2 and counts["side_stem"] == 1 and counts["pole"] == 1
    with pytest.raises(ValueError):
        L.check_tomatowur_semantic(np.array([1., 7.]))
    # petiole/rachis (side stem in TomatoWUR) and Pheno4D stem agree on the common target
    assert int(L.synth_lut("tomatowur")[L.PETIOLE]) == int(L.tomatowur_labels(np.array([4.]))[0]) == 1


def test_pheno4d_tomato_structure_check():
    a = np.array([[0, 0, 0, 0], [0, 0, 1, 1], [0, 0, 2, 2], [0, 0, 3, 3]], float)
    assert L.check_pheno4d_tomato_array(a) == {"leaf_instances": 2, "contiguous": True}
    with pytest.raises(ValueError):
        L.check_pheno4d_tomato_array(a[:, :3])
    a[1, 3] = 1.5
    with pytest.raises(ValueError):
        L.check_pheno4d_tomato_array(a)


def test_stem_evidence_on_synthetic_petiole_cloud():
    rng = np.random.default_rng(0)
    z = np.linspace(0, 100, 2000)
    stem = np.c_[rng.normal(0, .5, 2000), rng.normal(0, .5, 2000), z, np.ones(2000)]
    petiole = np.c_[np.linspace(5, 60, 2000), rng.normal(0, .5, 2000), np.full(2000, 90.) + rng.normal(0, .5, 2000), np.ones(2000)]
    leaf = np.c_[rng.uniform(55, 80, 3000), rng.normal(0, 8, 3000), np.full(3000, 90.), np.full(3000, 2)]
    ev = L.tomato_stem_evidence(np.vstack([stem, petiole, leaf]))
    assert ev["stem_frac_beyond_4mm"] > 0.4 and ev["far_stem_inside_leaf_envelope_frac"] > 0.9


def test_holdout_helpers(tmp_path):
    L.assert_pheno4d_train([1, 2, 3, 4])
    with pytest.raises(L.HoldoutViolation):
        L.assert_pheno4d_train([1, 5], "tuning")
    L.assert_disjoint_plants([1, 2, 3], [5, 6, 7])
    with pytest.raises(L.HoldoutViolation):
        L.assert_disjoint_plants([1, 2], [2, 5])
    with pytest.raises(L.HoldoutViolation):
        L.assert_disjoint_plants([5], [6])           # a held-out plant can never be a training plant
    with pytest.raises(L.HoldoutViolation):
        L.assert_not_tomatowur("data_ml/sim2real/tomatowur_tomato.npz", "training")
    L.assert_not_tomatowur("data_ml/sim2real/tomatowur_tomato.npz", "evaluation")
    L.assert_not_tomatowur("data_ml/sim2real/synthetic_tomato.npz", "training")
    L.assert_no_hash_overlap({"a"}, {"b"})
    with pytest.raises(L.HoldoutViolation):
        L.assert_no_hash_overlap({"a", "c"}, {"c"})
    log = tmp_path / "looks.jsonl"
    L.log_look(log, "Tomato01/x.txt", "test", plant=1)
    L.log_look(log, "Tomato02/x.txt", "test", plant=2)
    assert len(log.read_text().splitlines()) == 2


def test_audit_refuses_heldout_plants():
    with pytest.raises(L.HoldoutViolation):
        L.audit_pheno4d_train("unused.zip", plants=(1, 5))


@pytest.mark.skipif(not ZIP.exists(), reason="Pheno4D archive not available")
def test_real_train_plant_semantics(tmp_path):
    """One train plant, last labelled day: stem class reaches far from the axis (petiole/rachis labelled as stem)."""
    res = L.audit_pheno4d_train(ZIP, plants=(2,), tomato_days=("0325",), maize_days=("0325",), look_log=tmp_path / "l.jsonl")
    v = L.verdict(res)
    assert all(v.values()), v
