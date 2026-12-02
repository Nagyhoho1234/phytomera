"""Capture pre-contract native fixtures with the selected Release CLI."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CASES = {
    "tomato": "rx958_managed_reference",
    "potato": "bintje",
    "maize": "modern_hybrid",
}
SEED = 2**64 - 1


def capture(executable, work, spec, day=None):
    source = work / "spec.json"
    output = work / "run.json"
    source.write_text(json.dumps(spec), encoding="utf-8")
    command = ["run", str(source), "--out", str(output), "--hash-every-day"]
    if day is not None:
        command.extend(("--days", str(day)))
    invoke(executable, *command)
    return json.loads(output.read_text(encoding="utf-8"))


def invoke(executable, *args):
    result = subprocess.run(
        [str(executable), *args], capture_output=True, encoding="utf-8", timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise RuntimeError(f"{args} failed ({result.returncode}): {result.stderr}")
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    executable = args.native.resolve(strict=True)
    version = json.loads(invoke(executable, "version", "--json"))
    toolchain = version["toolchain"]
    commit = {"msvc": "487d65e14680", "clang": "99b12337ec57"}.get(toolchain)
    if version["git_hash"] != commit or version["git_dirty"] or version["build_type"] != "Release":
        raise ValueError(f"expected the documented untouched Release executable, got {version}")
    args.output.mkdir(parents=True, exist_ok=True)
    references = []
    with TemporaryDirectory() as temp_dir:
        work = Path(temp_dir)
        for crop, named_set in CASES.items():
            template = ROOT / "data" / "crops" / crop / f"{crop}.yaml"
            for variant in ("F", "B", "S"):
                result = capture(executable, work, {
                    "template": str(template), "paramset": named_set, "variant": variant, "seed": SEED,
                })
                references.append({
                    "crop": crop, "paramset": named_set, "variant": variant, "seed": SEED,
                    "days": [bytes(value).hex() for value in result["daily_hashes"]],
                })
                print(f"{toolchain} {crop}/{named_set}/{variant}: {result['last_day']} days")
        if toolchain == "msvc":
            template = ROOT / "data" / "crops" / "tomato" / "tomato.yaml"
            result = capture(executable, work, {
                "template_path": str(template),
                "paramset": str(template.parent / "paramsets" / "rx958_managed_reference.yaml"),
                "variant": "B", "variants": {"leaves": "F", "fruit": "S"}, "seed": SEED,
                "environment": {"mode": "weather_file", "path": str(HERE / "weather.csv")},
                "management": {"termination_day": 18},
            }, day=10)
            # Keep genuine serialized frames and remove the creator's machine paths.
            result["run_spec"]["template_path"] = "missing-inputs/tomato.yaml"
            result["run_spec"]["paramset"] = "missing-inputs/rx958_managed_reference.yaml"
            result["run_spec"]["environment"]["path"] = "missing-inputs/weather.csv"
            (args.output / "weather-checkpoint-v2.json").write_text(
                json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n",
                encoding="utf-8", newline="\n",
            )
    (args.output / f"daily-hashes-{toolchain}.json").write_text(
        json.dumps({"software": version, "cases": references}, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )


if __name__ == "__main__":
    main()
