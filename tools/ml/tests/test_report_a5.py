"""make_report on A5 result schema: must not silently emit an empty report."""
import json

import numpy as np
import pytest

import make_report as MR


def _run(exp, seed, rng):
    pc = rng.integers(1, 50, (6, 3, 3))
    m = {"miou": 0.5, "plant_miou": 0.4, "oa": 0.9, "iou": [0.9, 0.4, 0.4], "support": [1, 1, 1]}
    return {"experiment": exp, "seed": seed, "pheno4d_test": m, "pheno4d_test_cloud_cm": pc.tolist(), "tomatowur_all": m,
            "synthetic_test": m}


def test_a5_report_has_rows_and_pairs(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)
    runs = [_run(e, s, rng) for e in ("S0", "R_p4", "M_p1", "R_p1") for s in (0, 1)]
    (tmp_path / "results_tomato.json").write_text(json.dumps({"runs": runs}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["make_report", "--dir", str(tmp_path), "--banner", "engineering shakedown, v1-model data, not a result"])
    MR.main()
    res = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert set(res["tomato"]["experiments"]) == {"S0", "R_p4", "M_p1", "R_p1"}
    assert "S0-R_p4" in res["tomato"]["paired"] and "M_p1-R_p1" in res["tomato"]["paired"]
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "not a result" in page and "R_p4" in page


def test_report_fails_loudly_without_results(tmp_path, monkeypatch):
    monkeypatch.setattr("sys.argv", ["make_report", "--dir", str(tmp_path)])
    with pytest.raises(SystemExit):
        MR.main()
