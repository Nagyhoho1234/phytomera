"""Capture the approved model-version-2 daily-hash golden file (track E4 re-baseline, 2026-12-04).

Writes ``daily-hashes-msvc-v2.json`` beside the approved version-1 file, which it never touches. Version 2 was approved in E4; rerunning this script is a deliberate re-baseline (log it in
docs/REBASELINE_2026-12.md). Usage: python -I capture_baseline_v2.py <cropsim.exe>
"""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CASES = {"tomato": "rx958_managed_reference", "potato": "bintje", "maize": "modern_hybrid"}
PROFILES = {"F": "fractal-anchored", "B": "botanical", "S": "reduced-dm"}
SEED = 2**64 - 1


def invoke(executable, *args):
    result = subprocess.run(
        [str(executable), *args], capture_output=True, encoding="utf-8", timeout=300,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError(f"{args} failed ({result.returncode}): {result.stderr}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "daily-hashes-msvc-v2.json")
    parser.add_argument("--status", default=None,
                        help="status text; default: approved text for the promoted file, 'candidate, not adopted' for any other --output")
    args = parser.parse_args()
    default_output = HERE / "daily-hashes-msvc-v2.json"
    status = args.status or ("approved 2026-12-04 (track E4 re-baseline, model version 2)"
                             if args.output.resolve() == default_output.resolve()
                             else "candidate, not adopted (written by capture_baseline_v2.py; promotion needs an independent review)")
    executable = args.native.resolve(strict=True)
    version = json.loads(invoke(executable, "version", "--json"))
    cases = []
    with TemporaryDirectory() as temp_dir:
        work = Path(temp_dir)
        for crop, named_set in CASES.items():
            template = ROOT / "data" / "crops" / crop / f"{crop}.yaml"
            for variant, profile in PROFILES.items():
                spec = {
                    "run_spec_version": 2, "template": str(template), "paramset": named_set, "variant": variant,
                    "seed": SEED, "model_profile": {"id": profile, "version": 2},
                }
                (work / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
                invoke(executable, "run", str(work / "spec.json"), "--out", str(work / "run.json"), "--hash-every-day")
                result = json.loads((work / "run.json").read_text(encoding="utf-8"))
                cases.append({
                    "crop": crop, "paramset": named_set, "variant": variant, "seed": SEED, "model_version": 2,
                    "days": [bytes(value).hex() for value in result["daily_hashes"]],
                })
                print(f"{crop}/{named_set}/{variant}: {result['last_day']} days")
    software = {key: version.get(key) for key in ("abi", "build_type", "compiler", "core_version", "git_hash", "git_dirty", "toolchain")}
    args.output.write_text(json.dumps({"software": software, "status": status, "cases": cases}, indent=2) + "\n",
                           encoding="utf-8")


if __name__ == "__main__":
    main()
