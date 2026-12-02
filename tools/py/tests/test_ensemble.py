import math

import pytest

from cropsim_tools.ensemble import aggregate, run_ensemble


def test_align_different_crop_endpoints_and_sample_sd():
    result = aggregate([[{"day": 0, "height": 2}, {"day": 1, "height": 5}], [{"day": 0, "height": 4}]])
    assert result[0] == {"day": 0, "metric": "height", "n": 2, "mean": 3, "sd": math.sqrt(2), "min": 2, "max": 4}
    assert result[1]["n"] == 1 and result[1]["mean"] == 5


@pytest.mark.parametrize("rows", [[{"day": 0, "x": float("nan")}], [{"day": -1}], [{"day": 0}, {"day": 0}]])
def test_reject_invalid_ensemble_data(rows):
    with pytest.raises(ValueError):
        aggregate([rows])


@pytest.mark.parametrize("seeds", [[], [1, 1], [-1], [2**64], [True]])
def test_reject_invalid_seeds_before_native_launch(tmp_path, seeds):
    with pytest.raises(ValueError):
        run_ensemble(tmp_path / "absent.yaml", tmp_path, seeds)
