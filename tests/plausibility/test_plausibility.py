"""Baseline F/B/S plausibility suite (ctest label ``plausibility``).

Run: CROPSIM_NATIVE_EXE=<cropsim.exe> python -I -m pytest tests/plausibility
Set CROPSIM_PLAUSIBILITY_MODEL_VERSION=1 to evaluate the frozen legacy models (expected to fail many checks).
Known, written-up exceptions live in KNOWN_FAILURES (check key -> justification with source).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plausibility_lib as lib  # noqa: E402

pytestmark = pytest.mark.plausibility

try:
    from known_failures import KNOWN_FAILURES
except ImportError:  # pragma: no cover
    KNOWN_FAILURES = {}

if not os.environ.get("CROPSIM_NATIVE_EXE"):
    pytest.skip("set CROPSIM_NATIVE_EXE to run the plausibility suite", allow_module_level=True)

CHECKS = lib.all_checks() + lib.conservation_checks()


@pytest.fixture(scope="session", autouse=True)
def _prefetch():
    lib.prefetch_all()


@pytest.mark.parametrize("check", CHECKS, ids=[c.key for c in CHECKS])
def test_benchmark(check, request):
    if check.key in KNOWN_FAILURES and lib.model_version() >= 2:
        # strict: a documented failure that starts passing must be removed from KNOWN_FAILURES
        request.applymarker(pytest.mark.xfail(reason=KNOWN_FAILURES[check.key], strict=True, raises=pytest.fail.Exception))
    result = check.evaluate()
    if result["error"]:
        pytest.fail(f"{check.key}: run error {result['error']}")
    message = (f"{check.id} {check.quantity} [{check.paramset}/{check.variant}] = {result['value']:.5g} {check.unit}; "
               f"window {check.window}; source {check.source}")
    if not result["pass"]:
        pytest.fail(message)
