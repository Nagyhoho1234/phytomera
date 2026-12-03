"""Validate a `cropsim dataset` output directory.

usage: python -I -X utf8 validate_dataset.py DATASET_DIR [--min-samples N] [--full-clouds]

Checks (exit 1 with a list of failures otherwise):
  * manifest structure, sample count, per-split/per-crop totals
  * every file exists, size and SHA-256 match the manifest (also the sample JSON files)
  * seeds are disjoint across splits and match the documented split rule
  * PLY header/length consistency; with --full-clouds every cloud is read and checked for finite coordinates,
    day equal to the sample day, soil (organ id 0) <=> class 0, and a one-to-one organ id -> class mapping
  * sample JSON carries ground truth, scanner provenance with a flag for every parameter, and seeds
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

DTYPE = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("i", "<f4"), ("id", "<u4"), ("c", "<u2"), ("d", "<u2")])
HEADER_END = b"end_header\n"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_ply(path):
    data = Path(path).read_bytes()
    end = data.index(HEADER_END) + len(HEADER_END)
    header = data[:end].decode("ascii")
    count = int(next(l for l in header.splitlines() if l.startswith("element vertex")).split()[2])
    if (len(data) - end) != count * DTYPE.itemsize:
        raise ValueError(f"PLY body size {len(data) - end} != {count} x {DTYPE.itemsize}")
    return np.frombuffer(data, dtype=DTYPE, offset=end, count=count)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--min-samples", type=int, default=0)
    ap.add_argument("--full-clouds", action="store_true")
    args = ap.parse_args()
    root = Path(args.dataset)
    failures = []

    def fail(msg):
        if len(failures) < 50:
            failures.append(msg)

    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    samples = manifest["samples"]
    if manifest.get("format") != "cropsim-dataset-manifest-1":
        fail("unknown manifest format")
    if manifest["sample_count"] != len(samples):
        fail("sample_count does not match samples")
    if manifest.get("failed_series"):
        fail(f"{len(manifest['failed_series'])} failed series recorded")
    if len(samples) < args.min_samples:
        fail(f"only {len(samples)} samples, expected at least {args.min_samples}")
    ids = Counter(s["id"] for s in samples)
    for k, n in ids.items():
        if n > 1:
            fail(f"duplicate sample id {k}")
    rule = manifest["split_rule"]
    seed_split = {}
    by_crop, by_split, points = Counter(), Counter(), 0
    class_points = Counter()
    for k, s in enumerate(samples):
        by_crop[s["crop"]] += 1
        by_split[s["split"]] += 1
        points += s["points"]
        if seed_split.setdefault(s["seed"], s["split"]) != s["split"]:
            fail(f"seed {s['seed']} in two splits")
        h = hashlib.sha256(f"{rule['salt']}:{s['seed']}".encode()).digest()
        u = int.from_bytes(h[:4], "big") / 2**32
        want = "train" if u < rule["train"] else "val" if u < rule["train"] + rule["val"] else "test"
        if want != s["split"]:
            fail(f"{s['id']}: split {s['split']} violates the rule ({want})")
        jpath = root / s["json"]
        if not jpath.is_file() or sha(jpath) != s["json_sha256"]:
            fail(f"{s['id']}: sample JSON missing or hash mismatch")
            continue
        truth = json.loads(jpath.read_text(encoding="utf-8"))
        for key in ("ground_truth", "scan_report", "state_hash_128", "biological_seed", "observation_seed", "label_classes"):
            if key not in truth:
                fail(f"{s['id']}: JSON lacks {key}")
        report = truth.get("scan_report", {})
        missing = set(report.get("params", {})) - set(report.get("provenance", {}))
        if missing:
            fail(f"{s['id']}: parameters without provenance flag: {sorted(missing)[:3]}")
        for flag in report.get("provenance", {}).values():
            if flag[:3] not in ("[M]", "[E]", "[D]", "[?]"):
                fail(f"{s['id']}: bad provenance flag {flag[:12]}")
                break
        for f in s["files"]:
            p = root / f["path"]
            if not p.is_file():
                fail(f"{s['id']}: missing {f['path']}")
                continue
            if p.stat().st_size != f["bytes"] or sha(p) != f["sha256"]:
                fail(f"{s['id']}: hash/size mismatch {f['path']}")
                continue
            if p.suffix == ".ply":
                try:
                    cloud = read_ply(p)
                except Exception as e:  # noqa: BLE001
                    fail(f"{s['id']}: {e}")
                    continue
                if len(cloud) != s["points"]:
                    fail(f"{s['id']}: point count {len(cloud)} != manifest {s['points']}")
                if args.full_clouds:
                    if not np.isfinite(cloud["x"]).all() or not np.isfinite(cloud["y"]).all() or not np.isfinite(cloud["z"]).all():
                        fail(f"{s['id']}: non-finite coordinates")
                    if (cloud["d"] != s["day"]).any():
                        fail(f"{s['id']}: day attribute differs from sample day")
                    soil_ids = cloud["id"] == 0
                    if (cloud["c"][soil_ids] != 0).any() or (cloud["c"][~soil_ids] == 0).any():
                        fail(f"{s['id']}: soil label inconsistent between organ_id and organ_class")
                    pairs = np.unique(np.stack([cloud["id"], cloud["c"]]), axis=1)
                    if len(np.unique(pairs[0])) != pairs.shape[1]:
                        fail(f"{s['id']}: an organ id carries two classes")
                    for c, n in zip(*np.unique(cloud["c"], return_counts=True)):
                        class_points[int(c)] += int(n)
        if (k + 1) % 2000 == 0:
            print(f"validated {k + 1}/{len(samples)}", file=sys.stderr)
    for field, counter in (("samples_by_crop", by_crop), ("samples_by_split", by_split)):
        if dict(manifest[field]) != dict(counter):
            fail(f"{field} disagrees with samples")
    if manifest["total_points"] != points:
        fail("total_points disagrees with samples")
    summary = {"samples": len(samples), "by_crop": dict(by_crop), "by_split": dict(by_split), "total_points": points,
               "seeds": len(seed_split), "skipped_days": len(manifest.get("skipped", [])), "failures": len(failures)}
    if class_points:
        summary["points_by_class"] = dict(sorted(class_points.items()))
    print(json.dumps(summary))
    if failures:
        for f in failures:
            print("FAIL:", f, file=sys.stderr)
        sys.exit(1)
    print("dataset valid", file=sys.stderr)


if __name__ == "__main__":
    main()
