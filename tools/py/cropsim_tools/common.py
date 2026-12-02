"""Shared helpers: repository paths and a YAML 1.2-flavoured loader."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml


def repo_root() -> Path:
    """Root of the software repository (the directory that holds ``data`` and ``tools``)."""
    env = os.environ.get("CROPSIM_ROOT")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[3]


def data_dir() -> Path:
    return repo_root() / "data"


def literature_dir() -> Path:
    """``literature`` directory next to the repository (a sibling of the software directory)."""
    env = os.environ.get("CROPSIM_LITERATURE")
    if env:
        return Path(env)
    return repo_root().parent / "literature"


class _Loader(yaml.SafeLoader):
    """SafeLoader with YAML 1.2 booleans (only true/false), no timestamps, no sexagesimal."""


_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag not in ("tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp")]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))
# YAML 1.2 floats: allow exponent without sign and without dot (1e3).
_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(r"^(?:[-+]?(?:[0-9][0-9_]*)\.[0-9_]*(?:[eE][-+]?[0-9]+)?|[-+]?[0-9][0-9_]*[eE][-+]?[0-9]+|[-+]?\.[0-9_]+(?:[eE][-+]?[0-9]+)?)$"),
    list("-+0123456789."),
)


def load_yaml_text(text: str) -> Any:
    return yaml.load(text, Loader=_Loader)  # noqa: S506 - SafeLoader subclass


def load_yaml(path: str | Path) -> Any:
    return load_yaml_text(Path(path).read_text(encoding="utf-8"))


def ensure_utf8_stdio() -> None:
    """Console encodings on Windows are often cp1252; paths and labels contain Hungarian letters."""
    import sys

    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
