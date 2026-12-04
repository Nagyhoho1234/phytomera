"""Validate a `cropsim dataset` output directory.

usage: python -I -X utf8 validate_dataset.py DATASET_DIR [--min-samples N] [--full-clouds] [--max-duplicate-rate R]

Checks (exit 1 with a list of failures otherwise):
  * manifest structure, sample count, per-split/per-crop totals
  * every file exists, size and SHA-256 match the manifest (also the sample JSON files)
  * seeds are disjoint across splits and match the documented split rule
  * PLY header/length consistency; with --full-clouds every cloud is read and checked for finite coordinates,
    day equal to the sample day, soil (organ id 0) <=> class 0, and a one-to-one organ id -> class mapping
  * part classes 16 (petiole) / 17 (rachis) only on tomato clouds with part_labels on, never extra ids; scene
    classes 18 (support pole) / 19 (pot rim) only on their reserved organ ids; the JSON class histogram equals the PLY
  * randomisation and spacing records present where the scanner uses them; content-hash duplicate rate (D4)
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
# Part classes (A5.2, D1): petiole and rachis triangles of a tomato leaf organ keep the leaf organ id (instance)
# but carry their own semantic class. Scene classes (A5.3, D5): pot rim and support pole have reserved ids.
LEAF_CLASS = 2
PART_CLASSES = {16: "petiole", 17: "rachis"}
SCENE_CLASSES = {18: "support_pole", 19: "pot_rim"}
SCENE_IDS = {18: 4000000002, 19: 4000000001}
KNOWN_CLASSES = set(range(0, 16)) | set(PART_CLASSES) | set(SCENE_CLASSES)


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
    ap.add_argument("--max-duplicate-rate", type=float, default=0.01, help="D4: content-hash duplicate rate limit")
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
    # Fix F1 (DATASET_V2_GAP_DIAGNOSIS): dataset version >= 2 must come from model version >= 2 plant models.
    dataset_version = int(manifest.get("config", {}).get("dataset_version", 0))
    if dataset_version >= 2:
        mv = manifest.get("model_versions", {})
        if mv.get("dataset_requires_model_version_at_least", 0) < 2:
            fail("manifest.model_versions lacks the model version >= 2 requirement")
        if not mv.get("samples_by_model_version"):
            fail("manifest.model_versions.samples_by_model_version missing")
    ids = Counter(s["id"] for s in samples)
    for k, n in ids.items():
        if n > 1:
            fail(f"duplicate sample id {k}")
    rule = manifest["split_rule"]
    seed_split = {}
    by_crop, by_split, points = Counter(), Counter(), 0
    class_points = Counter()
    content_hashes = Counter()
    by_profile = Counter()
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
        if dataset_version >= 2:
            ver = truth.get("model", {}).get("version", 0)
            if ver < 2 or s.get("model_version", 0) < 2:
                fail(f"{s['id']}: dataset_version {dataset_version} sample built with plant model version {ver} (< 2)")
        for key in ("ground_truth", "scan_report", "state_hash_128", "biological_seed", "observation_seed", "label_classes"):
            if key not in truth:
                fail(f"{s['id']}: JSON lacks {key}")
        report = truth.get("scan_report", {})
        by_profile[truth.get("scanner", {}).get("profile")] += 1
        part_labels = bool(report.get("params", {}).get("part_labels", False))
        for key in ("16", "17", "18", "19"):
            if key not in truth.get("label_classes", {}):
                fail(f"{s['id']}: label_classes lacks class {key}")
        rand = report.get("randomisation")
        if rand is not None:
            for key in ("enabled", "draws", "scene"):
                if key not in rand:
                    fail(f"{s['id']}: randomisation record lacks {key}")
            if rand.get("enabled") and not rand.get("draws"):
                fail(f"{s['id']}: randomisation enabled but no draws recorded")
        if report.get("params", {}).get("spacing_rule", "fixed") != "fixed" and "spacing" not in report:
            fail(f"{s['id']}: scale-aware spacing rule without a spacing record")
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
            content_hashes[f["sha256"]] += 1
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
                    unknown = set(int(c) for c in np.unique(cloud["c"])) - KNOWN_CLASSES
                    if unknown:
                        fail(f"{s['id']}: unknown classes {sorted(unknown)}")
                    # Part classes fold back to leaf for the id -> class check; scene classes use reserved ids.
                    folded = np.where(np.isin(cloud["c"], list(PART_CLASSES)), LEAF_CLASS, cloud["c"])
                    pairs = np.unique(np.stack([cloud["id"], folded]), axis=1)
                    if len(np.unique(pairs[0])) != pairs.shape[1]:
                        fail(f"{s['id']}: an organ id carries two classes")
                    part_mask = np.isin(cloud["c"], list(PART_CLASSES))
                    if part_mask.any():
                        if not part_labels:
                            fail(f"{s['id']}: part classes present although part_labels is off")
                        if s["crop"] != "tomato":
                            fail(f"{s['id']}: part classes on a non-tomato crop")
                    for cls, rid in SCENE_IDS.items():
                        sel = cloud["c"] == cls
                        if sel.any() and (cloud["id"][sel] != rid).any():
                            fail(f"{s['id']}: scene class {cls} with an id other than {rid}")
                    hist = {str(int(c)): int(n) for c, n in zip(*np.unique(cloud["c"], return_counts=True))}
                    reported = report.get("points_by_class")
                    if reported is not None and reported != hist:
                        fail(f"{s['id']}: points_by_class in the JSON differs from the PLY histogram")
                    for c, n in zip(*np.unique(cloud["c"], return_counts=True)):
                        class_points[int(c)] += int(n)
        if (k + 1) % 2000 == 0:
            print(f"validated {k + 1}/{len(samples)}", file=sys.stderr)
    for field, counter in (("samples_by_crop", by_crop), ("samples_by_split", by_split)):
        if dict(manifest[field]) != dict(counter):
            fail(f"{field} disagrees with samples")
    if manifest["total_points"] != points:
        fail("total_points disagrees with samples")
    duplicates = sum(n - 1 for n in content_hashes.values() if n > 1)
    dup_rate = duplicates / max(1, sum(content_hashes.values()))
    if dup_rate > args.max_duplicate_rate:
        fail(f"content-hash duplicate rate {dup_rate:.4f} exceeds {args.max_duplicate_rate}")
    summary = {"samples": len(samples), "by_crop": dict(by_crop), "by_split": dict(by_split), "total_points": points,
               "seeds": len(seed_split), "by_profile": dict(by_profile), "duplicate_rate": dup_rate, "skipped_days": len(manifest.get("skipped", [])), "failures": len(failures)}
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
