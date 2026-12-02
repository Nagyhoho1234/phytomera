"""Parser for position rules (RESEARCH_PLAN 2.1, ``data/schema/vocabulary.yaml``)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from ..common import data_dir, load_yaml

_ID = r"[a-z][a-z0-9_]*"
_RULE_RE = re.compile(r"^(?P<kind>[a-z_]+)(?:\((?P<args>[^()]*)\))?$")
ONE_ARG = {"terminal", "subapical_swelling"}
TWO_ARG = {"axillary", "extra_axillary", "node_whorl", "adventitious"}
NO_ARG = {"embryonic"}


class PositionError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PositionRule:
    kind: str
    axis: str | None = None
    node_range: tuple[int, int] | None = None
    zone: str | None = None

    def referenced_ids(self) -> list[str]:
        return [self.axis] if self.axis and self.axis != "propagule" else []


@lru_cache(maxsize=1)
def zones() -> frozenset[str]:
    return frozenset(load_yaml(data_dir() / "schema" / "vocabulary.yaml")["position_rule"]["zones"].keys())


def parse_rule(text: str) -> PositionRule:
    m = _RULE_RE.match(text.strip())
    if not m:
        raise PositionError("POSITION_SYNTAX", f"not a position rule: {text!r}")
    kind, args = m.group("kind"), m.group("args")
    if kind in NO_ARG:
        if args is not None:
            raise PositionError("POSITION_SYNTAX", f"{kind} takes no arguments: {text!r}")
        return PositionRule(kind)
    if kind not in ONE_ARG | TWO_ARG:
        raise PositionError("POSITION_KIND", f"unknown position rule {kind!r} in {text!r}")
    if args is None:
        raise PositionError("POSITION_SYNTAX", f"{kind} needs arguments: {text!r}")
    parts = [p.strip() for p in args.split(",")]
    if kind in ONE_ARG:
        if len(parts) != 1 or not re.fullmatch(_ID, parts[0]):
            raise PositionError("POSITION_SYNTAX", f"{kind}(axis) expects one id: {text!r}")
        return PositionRule(kind, axis=parts[0])
    if len(parts) != 2 or not re.fullmatch(_ID, parts[0]):
        raise PositionError("POSITION_SYNTAX", f"{kind}(axis, range) expects two arguments: {text!r}")
    axis, rng = parts
    if kind == "adventitious":
        if not re.fullmatch(_ID, rng) or rng not in zones():
            raise PositionError("POSITION_ZONE", f"unknown zone {rng!r} in {text!r}")
        return PositionRule(kind, axis=axis, zone=rng)
    mm = re.fullmatch(r"(\d+)(?:\.\.(\d+))?", rng)
    if mm:
        lo = int(mm.group(1))
        hi = int(mm.group(2)) if mm.group(2) is not None else lo
        if lo > hi:
            raise PositionError("POSITION_RANGE", f"empty node range {rng!r} in {text!r}")
        return PositionRule(kind, axis=axis, node_range=(lo, hi))
    if rng in zones():
        return PositionRule(kind, axis=axis, zone=rng)
    raise PositionError("POSITION_ZONE", f"unknown zone or bad node range {rng!r} in {text!r}")


def parse_position(value: str | list[str]) -> list[PositionRule]:
    """Parse a position field: one rule, ``rule and rule`` or a list of rules."""
    items = [value] if isinstance(value, str) else list(value)
    out: list[PositionRule] = []
    for item in items:
        for piece in item.split(" and "):
            out.append(parse_rule(piece))
    return out
