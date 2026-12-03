"""CTest: `cropsim dataset` smoke config is deterministic across worker counts and the manifest is consistent.

usage: dataset_cli.py CROPSIM SMOKE_CONFIG
Runs the smoke dataset twice (1 and 3 workers), requires byte-identical outputs, then validates every manifest
hash, the PLY headers and the seed-based split rule. Exits nonzero with a diagnostic on any failure.
"""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(exe, config, out, workers):
    r = subprocess.run([exe, "dataset", config, "--out", str(out), "--workers", str(workers), "--quiet"],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise SystemExit(f"dataset exit {r.returncode}\nstdout: {r.stdout}\nstderr: {r.stderr}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}


def main():
    exe, config = sys.argv[1], sys.argv[2]
    base = Path(tempfile.mkdtemp(prefix="cropsim_dataset_"))
    try:
        a, b = base / "w1", base / "w3"
        sa = run(exe, config, a, 1)
        sb = run(exe, config, b, 3)
        if sa["samples"] < 20 or sa["failed_series"] != 0:
            raise SystemExit(f"unexpected summary {sa}")
        ta, tb = tree(a), tree(b)
        if ta != tb:
            diff = sorted(set(ta) ^ set(tb)) or [k for k in ta if ta[k] != tb[k]]
            raise SystemExit(f"outputs differ between worker counts: {diff[:5]}")
        manifest = json.loads((a / "manifest.json").read_text(encoding="utf-8"))
        if manifest["sample_count"] != sa["samples"] or len(manifest["samples"]) != sa["samples"]:
            raise SystemExit("manifest sample count mismatch")
        rule = manifest["split_rule"]
        seed_split = {}
        for s in manifest["samples"]:
            for f in s["files"]:
                p = a / f["path"]
                if digest(p) != f["sha256"] or p.stat().st_size != f["bytes"]:
                    raise SystemExit(f"hash mismatch {f['path']}")
                if p.suffix == ".ply":
                    head = p.read_bytes()[:400]
                    if not head.startswith(b"ply\nformat binary_little_endian 1.0") or b"organ_id" not in head:
                        raise SystemExit(f"bad PLY header {f['path']}")
            if digest(a / s["json"]) != s["json_sha256"]:
                raise SystemExit(f"json hash mismatch {s['json']}")
            if s["points"] <= 0:
                raise SystemExit(f"empty cloud {s['id']}")
            if seed_split.setdefault(s["seed"], s["split"]) != s["split"]:
                raise SystemExit("one seed appears in two splits")
            truth = json.loads((a / s["json"]).read_text(encoding="utf-8"))
            for key in ("ground_truth", "scan_report", "state_hash_128", "biological_seed", "observation_seed"):
                if key not in truth:
                    raise SystemExit(f"sample JSON lacks {key}")
            if not truth["scan_report"]["provenance"]:
                raise SystemExit("scanner provenance missing")
        h = hashlib.sha256(f"{rule['salt']}:1".encode()).digest()
        u = int.from_bytes(h[:4], "big") / 2**32
        expected = "train" if u < rule["train"] else "val" if u < rule["train"] + rule["val"] else "test"
        if seed_split.get(1) != expected:
            raise SystemExit(f"split rule mismatch for seed 1: {seed_split.get(1)} != {expected}")
        print(f"dataset_cli ok: {sa['samples']} samples, {len(ta)} files identical for 1 and 3 workers")
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
