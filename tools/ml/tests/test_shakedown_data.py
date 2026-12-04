"""Shakedown stand-in builder: synthetic-val only, never opens held-out real caches, carries the shakedown label."""
import numpy as np
import pytest

import shakedown_data as SD


def _syn(n_seeds=6, variants="FBS", days=(10, 11), per=5, npts=16):
    rng = np.random.default_rng(0)
    rows = [(s, v, d) for s in range(n_seeds) for v in variants for d in days for _ in range(per)]
    n = len(rows)
    seed = np.array([r[0] for r in rows]); var = np.array([r[1] for r in rows]); day = np.array([r[2] for r in rows])
    split = np.where(seed < 3, "train", "val")  # seeds 3..5 -> val (9 groups); make 6 more below
    return {"X": rng.normal(size=(n, npts, 3)).astype(np.float32), "Y": rng.integers(0, 3, (n, npts)).astype(np.uint8),
            "seed": seed, "variant": var, "day": day, "split": split, "H": np.ones(n), "nvox": np.full(n, 99)}


def test_standin_uses_val_only_and_groups():
    syn = _syn()
    out = SD.make_standin(syn, [(3, "F"), (4, "B")], k=4, max_days=5)
    assert out["X"].shape[1] == 4 and set(out["plant"]) == {1, 2}
    assert str(out["standin_note"]) == SD.NOTE
    # every stand-in cloud must exist in the val split
    val_hashes = {c.tobytes() for c in syn["X"][syn["split"] == "val"]}
    assert all(c.tobytes() in val_hashes for c in out["X"].reshape(-1, *out["X"].shape[-2:]))


def test_standin_rejects_train_only_groups():
    with pytest.raises(ValueError):
        SD.make_standin(_syn(), [(0, "F")], k=4, max_days=5)


def test_build_never_reads_real_names(tmp_path):
    src = tmp_path / "src"; src.mkdir()
    syn = _syn(n_seeds=8)
    syn["split"] = np.where(syn["seed"] < 1, "train", "val")  # 7 val seeds x 3 variants = 21 groups
    np.savez(src / "synthetic_tomato.npz", **syn)
    (src / "pheno4d_tomato.npz").write_bytes(b"not an npz")  # would crash if opened
    made = SD.build(src, tmp_path / "out", crops=("tomato",), k=4, max_days=2)
    assert "pheno4d_tomato.npz" in made and "tomatowur_tomato.npz" in made and "synthetic_tomato_v1LD.npz" in made
    d = np.load(tmp_path / "out" / "pheno4d_tomato.npz")
    assert str(d["standin_note"]) == SD.NOTE
    assert (tmp_path / "out" / "ENGINEERING_SHAKEDOWN.json").exists()
