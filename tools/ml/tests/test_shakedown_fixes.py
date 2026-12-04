"""Fixes found in the A5 engineering shakedown: log prefix, synthetic-test cap, determinism switch."""
import os

import numpy as np
import torch

import sim2real as S
import trainer as T
from conftest import tiny_cfg


def test_log_prefix_default_and_override():
    assert S.log_prefix({}) == "a50"
    assert S.log_prefix({"log_prefix": "a5shake"}) == "a5shake"


def test_synthetic_test_cap_is_deterministic_subset(tiny_data):
    cfg = tiny_cfg(tiny_data)
    full = S.Data(cfg, "tomato")
    cfg2 = dict(cfg, synthetic_test_max_clouds=3)
    a, b = S.Data(cfg2, "tomato"), S.Data(cfg2, "tomato")
    assert len(full.Xs_te) > 3 and len(a.Xs_te) == 3
    assert np.array_equal(a.Xs_te, b.Xs_te)
    assert S.Data(dict(cfg, synthetic_test_max_clouds=None), "tomato").Xs_te.shape == full.Xs_te.shape


def test_set_determinism_flags():
    prev = (torch.are_deterministic_algorithms_enabled(), torch.backends.cudnn.deterministic)
    try:
        T.set_determinism(False)
        assert torch.are_deterministic_algorithms_enabled() == prev[0]
        T.set_determinism(True)
        assert torch.are_deterministic_algorithms_enabled() and torch.backends.cudnn.deterministic
        assert "CUBLAS_WORKSPACE_CONFIG" in os.environ
    finally:
        torch.use_deterministic_algorithms(prev[0])
        torch.backends.cudnn.deterministic = prev[1]


def test_weighted_loss_flat_matches_reference():
    import torch.nn.functional as F
    from common import IGNORE
    g = torch.Generator().manual_seed(0)
    out = torch.randn(3, 4, 20, generator=g)
    y = torch.randint(0, 4, (3, 20), generator=g)
    y[0, :5] = IGNORE
    w = torch.tensor([0.5, 1.0, 2.0, 1.5])
    ref = F.cross_entropy(out, y, weight=w, ignore_index=IGNORE)
    assert torch.allclose(T.weighted_loss(out, y, w), ref, atol=1e-6)
    sw = torch.ones(3)
    assert torch.allclose(T.weighted_loss(out, y, w, sw), ref, atol=1e-6)
