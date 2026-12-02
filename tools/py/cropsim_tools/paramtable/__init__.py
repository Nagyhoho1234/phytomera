"""Loader and evidence lookup for ``literature/PARAMETER_TABLE.csv`` (design section 8, ``paramtable``)."""

from .table import ParamRow, evidence_rows, load, lookup, write_evidence

__all__ = ["ParamRow", "evidence_rows", "load", "lookup", "write_evidence"]
