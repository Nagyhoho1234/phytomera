"""Reproduce the local HTML evidence report from the repository root."""

import argparse
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .evidence import REPORT, inspect_path, load_reference, local_name
from .render import render


def publish(destination, payload):
    """Stage complete bytes on the destination volume and publish without clobbering."""
    destination = destination.absolute()
    if ".." in destination.parts:
        raise ValueError(f"Destination must have no parent traversal: {destination}")
    inspect_path(destination, file_required=False)
    staged = None
    try:
        with NamedTemporaryFile(mode="wb", prefix=".derived-fruit-report-", dir=destination.parent,
                                delete=False) as stream:
            staged = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        inspect_path(destination, file_required=False)
        os.link(staged, destination)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def compare(destination, payload):
    observed = inspect_path(destination.absolute()).read_bytes()
    if observed != payload:
        raise ValueError(f"Report differs from reproducible bytes: {destination}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    preview = parser.add_mutually_exclusive_group(required=True)
    preview.add_argument("--reference-preview", metavar="NEW_HTML", type=Path,
                         help="render the verified W4-82 evidence to a new HTML file")
    preview.add_argument("--check-reference-preview", metavar="HTML", type=Path,
                         help="verify an existing preview byte for byte without writing")
    args = parser.parse_args(argv)
    try:
        manifest, trajectories, verification = load_reference()
        payload = render(
            "Derived fruit · reference evidence preview",
            "W4-82 reference evidence. Native parity and W4-84 acceptance are pending.",
            manifest, trajectories, verification,
        )
        if args.check_reference_preview is not None:
            compare(args.check_reference_preview, payload)
            print(f"Verified {args.check_reference_preview}")
        else:
            destination = args.reference_preview
            if destination.absolute() == local_name(f"{REPORT}/report.html"):
                raise ValueError("The accepted W4-84 report path is reserved for native parity")
            publish(destination, payload)
            print(f"Published {destination}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Derived fruit report: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
