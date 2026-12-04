"""Regression guards for two version 2 lifecycle defects found in the track E review (ctest label ``plausibility``)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plausibility_lib as lib  # noqa: E402

pytestmark = pytest.mark.plausibility

if not os.environ.get("CROPSIM_NATIVE_EXE"):
    pytest.skip("set CROPSIM_NATIVE_EXE to run the plausibility guards", allow_module_level=True)
if lib.model_version() < 2:
    pytest.skip("guards apply to model version 2", allow_module_level=True)


@pytest.mark.parametrize("paramset", ["bintje", "tps_reference"])
def test_mother_tuber_supply_stop_is_latched(paramset):
    """potato-031 p2: the propagule supply stops once at LAI 0.75 and never resumes when the canopy later senesces."""
    s = lib.run("potato", paramset, "S")
    ended = s.m["seed_supply_ended"]
    pool = s.m["seed_pool_dry_g"]
    first = next((d for d, v in zip(s.days, ended) if v > 0), None)
    if first is None:
        pytest.skip("canopy never reached the supply-stop LAI")
    assert all(v > 0 for v in ended[first:]), "supply stop must stay latched"
    assert max(pool[first:]) - min(pool[first:]) < 1e-9, "no further release after the stop"


@pytest.mark.parametrize("crop,paramset", [("potato", "bintje"), ("potato", "tps_reference"), ("maize", "modern_hybrid")])
def test_no_growth_after_single_harvest(crop, paramset):
    """CLAUDE.md rule 9: a managed season end terminates growth (no leaf regrowth after the harvest)."""
    s = lib.run(crop, paramset, "S")
    day = s.first_event_day("harvest")
    assert day is not None
    leaf = s.agg["leaf_dry"]
    assert all(leaf[d] <= leaf[d - 1] + 1e-12 for d in range(day + 2, len(leaf))), "leaf dry mass must not grow after harvest"
    assimilated = s.m["assimilated_dry_g"]
    assert abs(assimilated[-1] - assimilated[day + 1]) < 1e-9, "no assimilation after harvest"
