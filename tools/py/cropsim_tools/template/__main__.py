"""CLI: ``python -m cropsim_tools.template check [--json] [--paramset] FILE...``."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from ..common import ensure_utf8_stdio
from .check import check_file, load_registry


def _cmd_check(args: argparse.Namespace) -> int:
    registry = load_registry(args.sources)
    reports = [check_file(f, paramset=args.paramset, registry=registry, template_path=args.template) for f in args.files]
    failed = any(not r.ok for r in reports)
    if args.json:
        print(json.dumps({"ok": not failed, "files": [r.to_dict() for r in reports]}, indent=2, ensure_ascii=False))
    else:
        for r in reports:
            status = "ok" if r.ok else "FAILED"
            conf = r.stats.get("conf", {})
            print(f"{r.file}: {status} ({len(r.errors)} errors, {len(r.warnings)} warnings; {r.stats.get('records', 0)} records {conf})")
            for d in r.diagnostics:
                if d.severity == "error" or args.verbose:
                    print(f"  {d.severity.upper()} {d.code} {d.path or '/'}: {d.message}")
    return 2 if failed else 0


def _cmd_sources(args: argparse.Namespace) -> int:
    """List the source ids a template uses; ``--write`` rewrites its ``sources:`` list."""
    for f in args.files:
        r = check_file(f, registry=load_registry(args.sources))
        used = r.stats.get("sources_used", [])
        if args.write:
            p = Path(f)
            text = p.read_text(encoding="utf-8")
            block = "sources:\n" + "".join(f"  - {s}\n" for s in used)
            new, n = re.subn(r"(?ms)^sources:.*\Z", block, text)
            if n != 1:
                print(f"{f}: no trailing 'sources:' block found", file=sys.stderr)
                return 2
            p.write_text(new, encoding="utf-8", newline="\n")
        print(f"{f}: {len(used)} sources: {' '.join(used)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    ap = argparse.ArgumentParser(prog="python -m cropsim_tools.template")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check crop templates or paramsets (exit 0 ok, 2 errors)")
    c.add_argument("files", nargs="+")
    c.add_argument("--paramset", action="store_true", help="the files are paramsets")
    c.add_argument("--template", help="crop template a paramset is checked against (default: data/crops/<crop>/<crop>.yaml)")
    c.add_argument("--sources", help="source registry (default: data/sources/sources.yaml)")
    c.add_argument("--json", action="store_true", help="JSON report on stdout")
    c.add_argument("-v", "--verbose", action="store_true", help="also print warnings")
    c.set_defaults(func=_cmd_check)
    s = sub.add_parser("sources", help="list (and with --write store) the source ids a template uses")
    s.add_argument("files", nargs="+")
    s.add_argument("--sources")
    s.add_argument("--write", action="store_true")
    s.set_defaults(func=_cmd_sources)
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
