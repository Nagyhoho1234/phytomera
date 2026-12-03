"""Assemble original parallel case receipts without copying native evidence."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import controlled_report as report  # noqa: E402


def campaign_relative(root, path):
    resolved = path.resolve(strict=True)
    report.need(path.absolute() == resolved and resolved.is_relative_to(root) and resolved != root,
                f"source escapes the campaign or uses an alias: {path}")
    return resolved.relative_to(root).as_posix()


def base_identity(manifest):
    return tuple(manifest[field] for field in ("schema_version", "synthetic", "base_revision", "base_file_sha256",
                                                "build", "cross_build"))


def register_cases(known, candidates):
    for case in candidates:
        key = case["case_id"], case["depth"]
        report.need(key in known and report.strict_equal(known[key], case), f"conflicting case descriptor {key}")


def verify_duplicate(primary, other):
    previous, current = primary["receipt"], other["receipt"]
    same_identity = ("run_id", "case_id", "depth", "mode", "target_day", "committed_day",
                     "input_raw_sha256", "case_sha256", "build")
    report.need(primary["status"] == other["status"] == "valid" and previous["mode"] == "preflight"
                and current["mode"] == "preflight"
                and all(report.strict_equal(previous[key], current[key]) for key in same_identity)
                and report.raw_bundle_identity(previous["artifacts"]["bundle"]) ==
                report.raw_bundle_identity(current["artifacts"]["bundle"]),
                f"duplicate receipt conflicts with original evidence: {primary['path']} and {other['path']}")


def aggregate_manifests(paths, destination, artifact_workers=1):
    report.need(type(artifact_workers) is int and 1 <= artifact_workers <= 61,
                "artifact worker count must be between 1 and 61")
    with ThreadPoolExecutor(max_workers=artifact_workers) if artifact_workers > 1 else nullcontext() as pool:
        return merge_sources(paths, destination, pool)


def merge_sources(paths, destination, pool):
    report.need(paths, "at least one source manifest is required")
    root = destination.parent.resolve(strict=True)
    report.need(destination.parent.absolute() == root and not destination.exists() and not destination.is_symlink(),
                "invalid or existing aggregate manifest destination")
    first = report.load_small(paths[0])
    report.need(first["schema_version"] == "controlled-experiment-1" and "aggregate" not in first
                and type(first["synthetic"]) is bool, "expected the original pilot campaign manifest first")
    identity = base_identity(first)
    plan = first["plan"]
    plan_index = {run["run_id"]: run for run in plan}
    report.need(len(plan_index) == len(plan) and plan, "duplicate or missing campaign plan run IDs")
    descriptors = {(case["case_id"], case["depth"]): case for case in first["cases"]}
    report.need(len(descriptors) == len(first["cases"]), "duplicate campaign case descriptors")
    primary = {}
    duplicates = []
    duplicate_candidates = []
    archive_checks = []
    provenance = []
    verified_archives = {}
    source_paths = set()
    for path in paths:
        relative = campaign_relative(root, path)
        report.need(relative not in source_paths, f"source manifest named twice: {relative}")
        source_paths.add(relative)
        source = path.resolve(strict=True).parent
        source_root = campaign_relative(root, source)
        raw_digest = report.digest_file(path)
        manifest = report.load_small(path)
        report.need("aggregate" not in manifest and report.strict_equal(base_identity(manifest), identity),
                    f"source manifest belongs to a different experiment: {relative}")
        register_cases(descriptors, manifest["cases"])
        local_plan_ids = set()
        counts = {"valid": 0, "invalid": 0, "inconclusive": 0, "planned": 0}
        for planned, entry in zip(manifest["plan"], manifest["runs"], strict=True):
            run_id = planned["run_id"]
            report.need(run_id in plan_index and run_id not in local_plan_ids,
                        f"source plan run is unknown or duplicated: {run_id} at {relative}")
            local_plan_ids.add(run_id)
            report.same_plan(planned, plan_index[run_id])
            if isinstance(entry, dict):
                report.need(report.strict_equal(entry, planned), f"planned entry differs from frozen plan at {relative}")
                counts["planned"] += 1
                continue
            receipt_path = report.receipt_path(source, entry)
            report.need(receipt_path.is_file() and receipt_path.stat().st_nlink == 1, f"receipt file missing: {entry}")
            receipt_hash = report.digest_file(receipt_path)
            report.need(manifest["receipt_sha256"][entry] == receipt_hash, f"receipt SHA-256 differs: {entry}")
            receipt = report.load_small(receipt_path)
            report.same_plan(receipt, planned)
            status, _ = report.validate_receipt(receipt, manifest, descriptors, source, verified_archives,
                                                pool, archive_checks)
            counts[status] += 1
            record = {"receipt": receipt, "path": campaign_relative(root, receipt_path),
                      "sha256": receipt_hash, "artifact_root": source_root, "source_manifest": relative,
                      "status": status}
            if run_id in primary:
                duplicate_candidates.append((run_id, record))
            else:
                primary[run_id] = record
        provenance.append({"path": relative, "sha256": raw_digest, "counts": counts})
    for future in set(archive_checks):
        future.result()
    for source in provenance:
        report.need(source["sha256"] == report.digest_file(root / source["path"]),
                    f"source manifest changed during verification: {source['path']}")
    for run_id, record in duplicate_candidates:
        preferred = primary[run_id]
        verify_duplicate(preferred, record)
        raw_sha, raw_size = report.raw_bundle_identity(record["receipt"]["artifacts"]["bundle"])
        duplicates.append({"run_id": run_id, "raw_sha256": raw_sha, "raw_size_bytes": raw_size,
                           "retained": {k: v for k, v in preferred.items() if k != "receipt"},
                           "duplicate": {k: v for k, v in record.items() if k != "receipt"}})
    active_count = sum(sum(source["counts"][state] for state in ("valid", "invalid", "inconclusive"))
                       for source in provenance)
    status = report.evidence_status([primary[key]["status"] if key in primary else "inconclusive"
                                    for key in plan_index])
    result = {key: first[key] for key in ("schema_version", "synthetic", "build", "cross_build", "cases",
                                          "plan", "base_revision", "base_file_sha256")}
    result.update(runs=[primary[run["run_id"]]["path"] if run["run_id"] in primary else run for run in plan],
                  receipt_sha256={record["path"]: record["sha256"] for record in primary.values()},
                  receipt_artifact_roots={record["path"]: record["artifact_root"] for record in primary.values()},
                  execution_status=status,
                  aggregate={"sources": provenance, "active_source_receipts": active_count,
                             "unique_active_receipts": len(primary), "extra_preflights": duplicates})
    with TemporaryDirectory(prefix=".aggregate-evidence-", dir=root) as temporary:
        staged = Path(temporary) / "manifest.json"
        staged.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        report.need(not destination.exists() and not destination.is_symlink(), "aggregate manifest destination exists")
        staged.rename(destination)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifests", type=Path, nargs="+", required=True,
                        help="original full-plan pilot manifest first, then per-case manifests")
    parser.add_argument("--out", type=Path, required=True, help="new manifest directly under the campaign directory")
    parser.add_argument("--artifact-workers", type=int, default=1, help="parallel immutable archive verification")
    args = parser.parse_args()
    try:
        combined = aggregate_manifests(args.manifests, args.out, args.artifact_workers)
    except (OSError, EOFError, KeyError, TypeError, ValueError, OverflowError) as error:
        parser.error(str(error))
    info = combined["aggregate"]
    print(f"Wrote {info['unique_active_receipts']} unique receipts from {info['active_source_receipts']} source receipts"
          f" to {args.out}")


if __name__ == "__main__":
    main()
