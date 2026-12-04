"""Validator rules for part classes 16/17, scene classes 18/19, class histograms and content duplicates (A5.2/A5.3)."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

VALIDATOR = Path(__file__).resolve().parents[2] / "dataset" / "validate_dataset.py"
DTYPE = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("i", "<f4"), ("id", "<u4"), ("c", "<u2"), ("d", "<u2")])
SALT = "t"


def write_ply(path, rows):
    cloud = np.zeros(len(rows), dtype=DTYPE)
    for k, (organ_id, cls) in enumerate(rows):
        cloud[k] = (k * 0.01, 0.0, 0.1, 0.5, organ_id, cls, 7)
    header = (f"ply\nformat binary_little_endian 1.0\nelement vertex {len(rows)}\nproperty float x\nproperty float y\n"
              "property float z\nproperty float intensity\nproperty uint organ_id\nproperty ushort organ_class\n"
              "property ushort day\nend_header\n")
    path.write_bytes(header.encode("ascii") + cloud.tobytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_dataset(root, samples):
    """samples: list of dicts(id, crop, rows, part_labels, seed)."""
    entries = []
    for s in samples:
        u = int.from_bytes(hashlib.sha256(f"{SALT}:{s['seed']}".encode()).digest()[:4], "big") / 2**32
        split = "train" if u < 0.7 else "val" if u < 0.85 else "test"
        d = root / split / s["crop"]
        d.mkdir(parents=True, exist_ok=True)
        ply = d / f"{s['id']}.ply"
        write_ply(ply, s["rows"])
        hist = {}
        for _, c in s["rows"]:
            hist[str(c)] = hist.get(str(c), 0) + 1
        provenance = {"part_labels": "[D]"}
        doc = {"id": s["id"], "scanner": {"id": "x", "profile": "triangulation_pheno4d"},
               "scan_report": {"params": {"part_labels": s["part_labels"]}, "provenance": provenance,
                               "points_by_class": hist,
                               "randomisation": {"enabled": False, "draws": {}, "scene": {}}},
               "ground_truth": {}, "state_hash_128": "0", "biological_seed": s["seed"], "observation_seed": 1,
               "label_classes": {str(k): "c" for k in range(20)}}
        jpath = d / f"{s['id']}.json"
        jpath.write_text(json.dumps(doc), encoding="utf-8")
        entries.append({"id": s["id"], "split": split, "crop": s["crop"], "seed": s["seed"], "day": 7, "points": len(s["rows"]),
                        "scanner": "x", "json": jpath.relative_to(root).as_posix(), "json_sha256": sha(jpath),
                        "files": [{"path": ply.relative_to(root).as_posix(), "sha256": sha(ply), "bytes": ply.stat().st_size}]})
    by_crop, by_split = {}, {}
    for e in entries:
        by_crop[e["crop"]] = by_crop.get(e["crop"], 0) + 1
        by_split[e["split"]] = by_split.get(e["split"], 0) + 1
    manifest = {"format": "cropsim-dataset-manifest-1", "sample_count": len(entries), "failed_series": [],
                "split_rule": {"salt": SALT, "train": 0.7, "val": 0.15, "test": 0.15}, "samples": entries,
                "samples_by_crop": by_crop, "samples_by_split": by_split, "total_points": sum(e["points"] for e in entries),
                "skipped": []}
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def validate(root, *extra):
    return subprocess.run([sys.executable, "-I", "-X", "utf8", str(VALIDATOR), str(root), "--full-clouds", *extra],
                          capture_output=True, text=True)


LEAF_ID, STEM_ID = 5, 2


def good_rows():
    return [(0, 0), (STEM_ID, 1), (LEAF_ID, 2), (LEAF_ID, 16), (LEAF_ID, 17), (4000000001, 19), (4000000002, 18)]


def test_part_and_scene_classes_pass(tmp_path):
    make_dataset(tmp_path, [{"id": "a", "crop": "tomato", "rows": good_rows(), "part_labels": True, "seed": 1}])
    r = validate(tmp_path)
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout.strip().splitlines()[-1])
    assert summary["points_by_class"]["16"] == 1 and summary["points_by_class"]["17"] == 1
    assert summary["by_profile"] == {"triangulation_pheno4d": 1}


def test_part_classes_require_the_flag_and_tomato(tmp_path):
    make_dataset(tmp_path, [{"id": "a", "crop": "tomato", "rows": good_rows(), "part_labels": False, "seed": 1}])
    assert "part_labels is off" in validate(tmp_path).stderr
    make_dataset(tmp_path / "m", [{"id": "b", "crop": "maize", "rows": good_rows(), "part_labels": True, "seed": 1}])
    assert "non-tomato" in validate(tmp_path / "m").stderr


def test_part_class_must_stay_on_one_instance(tmp_path):
    rows = good_rows() + [(STEM_ID, 16)]  # a stem id carrying a part class: two classes after folding
    make_dataset(tmp_path, [{"id": "a", "crop": "tomato", "rows": rows, "part_labels": True, "seed": 1}])
    assert "carries two classes" in validate(tmp_path).stderr


def test_scene_classes_need_their_reserved_ids(tmp_path):
    rows = good_rows() + [(77, 19)]
    make_dataset(tmp_path, [{"id": "a", "crop": "tomato", "rows": rows, "part_labels": True, "seed": 1}])
    assert "scene class 19" in validate(tmp_path).stderr


def test_unknown_class_and_histogram_mismatch(tmp_path):
    make_dataset(tmp_path, [{"id": "a", "crop": "tomato", "rows": good_rows() + [(9, 40)], "part_labels": True, "seed": 1}])
    assert "unknown classes" in validate(tmp_path).stderr
    make_dataset(tmp_path / "h", [{"id": "b", "crop": "tomato", "rows": good_rows(), "part_labels": True, "seed": 1}])
    j = next((tmp_path / "h").rglob("b.json"))
    doc = json.loads(j.read_text(encoding="utf-8"))
    doc["scan_report"]["points_by_class"]["16"] = 99
    j.write_text(json.dumps(doc), encoding="utf-8")
    manifest = json.loads((tmp_path / "h" / "manifest.json").read_text(encoding="utf-8"))
    manifest["samples"][0]["json_sha256"] = sha(j)
    (tmp_path / "h" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert "differs from the PLY histogram" in validate(tmp_path / "h").stderr


def test_content_duplicate_rate_limit(tmp_path):
    rows = good_rows()
    make_dataset(tmp_path, [{"id": f"s{k}", "crop": "tomato", "rows": rows, "part_labels": True, "seed": k} for k in range(1, 4)])
    r = validate(tmp_path)  # identical clouds: 2 of 3 are duplicates
    assert r.returncode == 1 and "duplicate rate" in r.stderr
    assert validate(tmp_path, "--max-duplicate-rate", "0.9").returncode == 0


def test_gap_metrics_scene_classes_are_group_zero():
    sys.path.insert(0, str(VALIDATOR.parent))
    import gap_metrics as gm

    cls = np.array([1, 2, 16, 17, 11, 18, 19, 0, 5])
    ids = np.array([1, 2, 2, 2, 3, 4000000002, 4000000001, 0, 7])
    assert gm.group_from_synthetic(cls, ids).tolist() == [1, 2, 1, 1, 2, 0, 0, 0, 3]
