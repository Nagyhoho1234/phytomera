"""Reproduce the local HTML evidence report from the repository root."""

import argparse
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .evidence import REPORT, inspect_path, load_reference, local_name
from .release import load_release, check_frozen_output
from .render import native_report, release_custody, render


def publish(destination, payload):
    """Stage complete bytes on the destination volume and publish without clobbering."""
    destination = destination.absolute()
    if ".." in destination.parts:
        raise ValueError(f"Destination must have no parent traversal: {destination}")
    if os.name == "nt" and (
        destination.is_reserved()
        or destination.drive.startswith("\\\\?\\")
        or any(part.endswith((" ", ".")) or ":" in part for part in destination.parts[1:])
    ):
        raise ValueError(f"Destination uses a Windows path alias or reserved name: {destination}")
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


def write_line(stream, message):
    encoding = stream.encoding
    if encoding:
        message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(message, file=stream)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true", help="verify the frozen W4-84 report without writing")
    modes.add_argument("--output", metavar="NEW_HTML", type=Path, help="reproduce W4-84 HTML at a new path")
    modes.add_argument("--reference-preview", metavar="NEW_HTML", type=Path,
                       help="render the verified W4-82 evidence to a new HTML file")
    modes.add_argument("--check-reference-preview", metavar="HTML", type=Path,
                       help="verify an existing preview byte for byte without writing")
    args = parser.parse_args(argv)
    canonical = local_name(f"{REPORT}/index.html")
    try:
        if args.check or args.output is not None:
            manifest, reference, native = load_release()
            payload = render(
                "Derived fruit · numerical verification",
                "Bounded verification of derived-fruit/1 under prescribed exchange. "
                "The reference and native comparisons use authored synthetic fixtures.",
                *reference, native_sections=native_report(*native),
                custody=release_custody(manifest, reference[0], native[0]),
            )
            target = canonical if args.check else args.output
            if args.check:
                check_frozen_output(payload)
        else:
            payload = render(
                "Derived fruit · reference evidence preview",
                "W4-82 reference evidence. Native parity and W4-84 acceptance are pending.",
                *load_reference(),
            )
            target = args.check_reference_preview or args.reference_preview
            if target.absolute() == canonical:
                raise ValueError("The accepted W4-84 report path is reserved for native parity")
        if args.check or args.check_reference_preview is not None:
            compare(target, payload)
            write_line(sys.stdout, f"Verified {target}")
        else:
            publish(target, payload)
            write_line(sys.stdout, f"Published {target}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        write_line(sys.stderr, f"Derived fruit report: {error}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
