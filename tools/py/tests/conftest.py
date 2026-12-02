"""Shared fixtures for the cropsim_tools tests."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from cropsim_tools.common import data_dir, load_yaml

FIXTURES = Path(__file__).parent / "fixtures"

MINI_REGISTRY: dict[str, dict[str, Any]] = {
    "map-001": {"citation": "Toy mapped paper (2000)", "class": "A", "status": "mapped", "map": ["map-001"]},
    "srcL": {"citation": "Toy located source", "class": "extension", "status": "located"},
}


@pytest.fixture(scope="session")
def crops_dir() -> Path:
    return data_dir() / "crops"


@pytest.fixture(scope="session")
def crop_files(crops_dir: Path) -> list[Path]:
    return sorted(crops_dir.glob("*/*.yaml"))


@pytest.fixture(scope="session")
def paramset_files(crops_dir: Path) -> list[Path]:
    return sorted(crops_dir.glob("*/paramsets/*.yaml"))


@pytest.fixture(scope="session")
def registry() -> dict[str, dict[str, Any]]:
    from cropsim_tools.template import load_registry

    return load_registry()


@pytest.fixture()
def minimal() -> dict[str, Any]:
    """A fresh deep copy of the minimal valid template."""
    return copy.deepcopy(load_yaml(FIXTURES / "minimal_ok.yaml"))
