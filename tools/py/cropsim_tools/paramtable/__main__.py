"""CLI: ``python -m cropsim_tools.paramtable evidence|lookup|stats``."""

from __future__ import annotations

import argparse
import json
import sys

from ..common import ensure_utf8_stdio
from .table import default_table_paths, evidence_rows, load, load_template, lookup, write_evidence


def _evidence(a: argparse.Namespace) -> int:
    template = load_template(a.template)
    rows = evidence_rows(a.crop, template, path=a.table, include_ancestors=not a.no_ancestors, max_per_record=a.max_per_record)
    n = write_evidence(rows, a.out)
    print(f"wrote {n} evidence rows to {a.out}")
    return 0 if n > 0 else 1


def _lookup(a: argparse.Namespace) -> int:
    rows = lookup(a.crop, a.field, path=a.table)
    for r in rows[: a.limit]:
        d = r.data
        print(f"{r.source_id}\t{r.source_class}\t{r.confidence}\tp{r.page}\t{d['parameter']}\t{d['value']}\t{d['units']}\t{r.template_field}")
    print(f"{len(rows)} rows", file=sys.stderr)
    return 0


def _stats(a: argparse.Namespace) -> int:
    rows = load(a.table)
    by: dict[str, int] = {}
    for r in rows:
        by[r.crop] = by.get(r.crop, 0) + 1
    paths = [str(a.table)] if a.table else [str(path) for path in default_table_paths()]
    print(json.dumps({"rows": len(rows), "by_crop": by, "tables": paths}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(prog="python -m cropsim_tools.paramtable")
    ap.add_argument("--table", help="Single parameter table (default: combine core and addendum masters)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evidence", help="evidence candidates for every record of a template")
    e.add_argument("--crop", required=True)
    e.add_argument("--template", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--max-per-record", type=int, default=25)
    e.add_argument("--no-ancestors", action="store_true", help="only rows equal to or more specific than the record path")
    e.set_defaults(func=_evidence)
    lk = sub.add_parser("lookup", help="rows whose template_field equals or extends a path")
    lk.add_argument("--crop", required=True)
    lk.add_argument("--field", required=True)
    lk.add_argument("--limit", type=int, default=50)
    lk.set_defaults(func=_lookup)
    st = sub.add_parser("stats")
    st.set_defaults(func=_stats)
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
