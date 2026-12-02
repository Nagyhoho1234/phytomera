"""Seeded native ensembles with auditable per-run outputs and aligned daily statistics."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
import subprocess
from pathlib import Path
from typing import Any

from .common import ensure_utf8_stdio, repo_root


def native_cli(path: str | Path | None = None) -> Path:
    candidate = Path(path or os.environ.get("CROPSIM_CLI", repo_root() / "out/install/msvc/Release/bin/cropsim.exe"))
    if not candidate.is_file():
        raise FileNotFoundError(f"Native CLI not found: {candidate}")
    return candidate.resolve()


def invoke(cli: Path, *args: str, timeout: float = 120) -> str:
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    result = subprocess.run([str(cli), *args], capture_output=True, text=True, encoding="utf-8", timeout=timeout, **kwargs)
    if result.returncode:
        raise RuntimeError(f"Native CLI exit {result.returncode}: {result.stderr.strip()} {result.stdout.strip()}")
    return result.stdout


def aggregate(runs: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Align by actual day, with explicit n when individual crop endpoints differ."""
    grouped: dict[tuple[int, str], list[float]] = {}
    for run in runs:
        seen: set[int] = set()
        for row in run:
            day = row["day"]
            if not isinstance(day, int) or day < 0 or day in seen:
                raise ValueError("Every run requires unique nonnegative integer days")
            seen.add(day)
            for key, value in row.items():
                if key == "day" or isinstance(value, bool) or not isinstance(value, (int, float)):
                    continue
                if not math.isfinite(value):
                    raise ValueError(f"Non-finite {key} at day {day}")
                grouped.setdefault((day, key), []).append(value)
    return [{"day": day, "metric": metric, "n": len(values), "mean": statistics.mean(values),
             "sd": statistics.stdev(values) if len(values) > 1 else 0.0,
             "min": min(values), "max": max(values)} for (day, metric), values in sorted(grouped.items())]


def run_ensemble(template: Path, output: Path, seeds: list[int], variant: str = "B",
                 paramset: Path | None = None, cli: Path | None = None) -> dict[str, Any]:
    if not seeds or len(set(seeds)) != len(seeds) or any(type(s) is not int or s < 0 or s >= 2**64 for s in seeds):
        raise ValueError("Provide distinct uint64 seeds")
    if variant not in {"B", "F", "S"}:
        raise ValueError("Variant must be B, F or S")
    executable = native_cli(cli)
    template = template.resolve(strict=True)
    if paramset is not None:
        paramset = paramset.resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    runs = []
    manifest = {"format": "cropsim-ensemble-1", "simulated_data": True, "variant": variant,
                "template": str(template), "paramset": str(paramset) if paramset else None, "seeds": seeds, "runs": []}
    for seed in seeds:
        folder = output / f"seed-{seed}"
        folder.mkdir(exist_ok=True)
        spec = {"template": str(template), "variant": variant, "seed": seed}
        if paramset:
            spec["paramset"] = str(paramset)
        path = folder / "spec.json"
        path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        result_path = folder / "run.json"
        invoke(executable, "run", str(path), "--out", str(result_path), "--hash-every-day")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        rows = json.loads(invoke(executable, "metrics", str(result_path)))
        (folder / "metrics.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        runs.append(rows)
        manifest["runs"].append({"seed": seed, "last_day": result["last_day"],
                                 "lifecycle": result["snapshot"]["lifecycle"],
                                 "final_hash": bytes(result["daily_hashes"][-1]).hex(), "manifest": result["manifest"]})
    summaries = aggregate(runs)
    with (output / "summary.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, ["day", "metric", "n", "mean", "sd", "min", "max"])
        writer.writeheader()
        writer.writerows(summaries)
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44])
    parser.add_argument("--variant", choices=["B", "F", "S"], default="B")
    parser.add_argument("--paramset", type=Path)
    parser.add_argument("--cli", type=Path)
    args = parser.parse_args()
    try:
        manifest = run_ensemble(args.template, args.out, args.seeds, args.variant, args.paramset, args.cli)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"ensemble: {error}\n")
    print(json.dumps({"ok": True, "runs": len(manifest["runs"]), "output": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
