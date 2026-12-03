"""Check public validation inputs, native evidence and endpoint results."""

import argparse
import subprocess
from pathlib import Path
from zipfile import BadZipFile

from .manifests import verify_build, verify_inputs
from .native_witness import REPO, VARIANTS, verify_witness
from .results import ENDPOINTS, build_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inputs = commands.add_parser("verify-inputs", help="verify retained public bytes")
    inputs.add_argument("--literature-work", type=Path, required=True)
    runtime = commands.add_parser("verify-build", help="verify the accepted native EXE and DLL without running")
    runtime.add_argument("--build-root", type=Path, required=True)
    runtime.add_argument("--build-id", choices=("msvc", "clang"), default="msvc")
    witness = commands.add_parser("verify-witness", help="check saved native witness bundles and recompute parity")
    witness.add_argument("--witness-root", type=Path, required=True)
    report = commands.add_parser("report", help="check results and generate local HTML and JSON")
    report.add_argument("result_files", type=Path, nargs="*")
    report.add_argument("--repo", type=Path, default=REPO)
    report.add_argument("--evidence-root", type=Path)
    report.add_argument("--output", type=Path, required=True)
    report.add_argument("--checked-revision", help="require result and evidence bytes to match this Git commit")
    report.add_argument("--tool-revision", help="require tool and manifest bytes to match this Git commit")
    report.add_argument("--link-dir", type=Path, help="directory where the generated report will be placed")
    args = parser.parse_args()
    try:
        if args.command == "verify-inputs":
            manifest = verify_inputs(args.literature_work)
            members = sum(len(row.get("members", [])) for row in manifest["files"])
            print(f'Checked {len(manifest["files"])} retained files and {members} ZIP member identities.')
        elif args.command == "verify-build":
            build = verify_build(args.build_root, args.build_id)
            print(f'Checked {args.build_id} {build["configuration"]} executable and DLL identities.')
        elif args.command == "verify-witness":
            for variant in VARIANTS:
                summary = verify_witness(args.witness_root, variant)
                print(f'{variant} parity checked over {summary["positive_fruit_frame_rows"]} positive fruit rows.')
        else:
            examples = args.repo / "examples/research/public_validation"
            discovered = [examples / endpoint / relative for endpoint in ENDPOINTS
                          for relative in ("result.json", "results/result.json")]
            paths = args.result_files or [path for path in discovered if path.is_file()]
            payload = build_report(paths, args.output, repo=args.repo, evidence_root=args.evidence_root,
                                   checked_revision=args.checked_revision, tool_revision=args.tool_revision,
                                   link_dir=args.link_dir)
            print(f'Reported {len(payload["endpoints"])} endpoints in {args.output}.')
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, BadZipFile) as error:
        parser.exit(1, f"Public validation error: {error}\n")


if __name__ == "__main__":
    main()
