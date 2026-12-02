"""Unit table (``data/schema/units.yaml``): dimensions and conversions."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from .common import data_dir, load_yaml


@dataclass(frozen=True)
class Unit:
    symbol: str
    dimension: str
    si_unit: str
    factor: float
    offset: float


@lru_cache(maxsize=1)
def _raw() -> dict[str, Any]:
    return load_yaml(data_dir() / "schema" / "units.yaml")


def table() -> dict[str, Unit]:
    raw = _raw()
    return {
        sym: Unit(sym, u["dimension"], u["si_unit"], float(u["factor"]), float(u.get("offset", 0.0)))
        for sym, u in raw["units"].items()
    }


def aliases() -> dict[str, str]:
    return dict(_raw().get("aliases", {}))


def canonical_symbol(symbol: str) -> str | None:
    """Return the unit symbol for ``symbol`` or an alias; None if unknown."""
    t = table()
    if symbol in t:
        return symbol
    return aliases().get(symbol)


def dimension_of(symbol: str) -> str | None:
    sym = canonical_symbol(symbol)
    return table()[sym].dimension if sym else None


def convert(value: float, src: str, dst: str) -> float:
    """Convert ``value`` between two units of the same dimension (``degF_day`` -> ``degC_day`` is /1.8)."""
    t = table()
    a, b = t[canonical_symbol(src) or src], t[canonical_symbol(dst) or dst]
    if a.dimension != b.dimension:
        raise ValueError(f"cannot convert {src} ({a.dimension}) to {dst} ({b.dimension})")
    si = value * a.factor + a.offset
    return (si - b.offset) / b.factor


def canonical_unit(dimension: str) -> str:
    return _raw()["dimensions"][dimension]["canonical"]
