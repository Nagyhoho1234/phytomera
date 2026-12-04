"""Mesh hash-invariance proof (A5.2): export tomato meshes for several variants/days and print their SHA-256.

usage: python -I -X utf8 mesh_hash_proof.py CROPSIM_EXE OUT_DIR [HASH_JSON]

Writes OUT_DIR/hashes.json {name: sha256} of the OBJ meshes (vertices and indices at LOD 0). Run once with the
pre-change binary and once with the post-change binary; with a second argument the new hashes are compared with the
stored ones and the script exits 1 on any difference.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

CROPS = [
    ("tomato", "tomato/tomato.yaml", "rx958_managed_reference", (20, 45, 80)),
    ("maize", "maize/maize.yaml", "modern_hybrid", (20, 50)),
]


def main():
    exe, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[2]
    hashes = {}
    for crop, template, paramset, days in CROPS:
        for variant in ("F", "B", "S"):
            spec = {"template": str((root / "data/crops" / template).as_posix()), "variant": variant, "seed": 7,
                    "paramset": paramset,
                    "environment": {"mode": "chamber", "temperature": 22, "par_mj_m2_day": 6, "water_stress": 1,
                                    "nitrogen_stress": 1}}
            spec_path = out / f"spec_{crop}_{variant}.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            for day in days:
                obj = out / f"{crop}_{variant}_{day}.obj"
                r = subprocess.run([exe, "mesh", str(spec_path), "--day", str(day), "--lod", "0", "--out", str(obj)],
                                   capture_output=True, text=True, timeout=600)
                if r.returncode != 0:
                    print(f"mesh failed {crop} {variant} {day}: {r.stderr}", file=sys.stderr)
                    sys.exit(2)
                hashes[obj.name] = hashlib.sha256(obj.read_bytes()).hexdigest()
    (out / "hashes.json").write_text(json.dumps(hashes, indent=1), encoding="utf-8")
    print(f"{len(hashes)} meshes hashed")
    if len(sys.argv) > 3:
        ref = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        bad = [k for k in ref if ref[k] != hashes.get(k)]
        if bad or set(ref) != set(hashes):
            print("MESH HASH MISMATCH:", bad, file=sys.stderr)
            sys.exit(1)
        print(f"hash invariance OK: {len(ref)} of {len(ref)} meshes identical")


if __name__ == "__main__":
    main()
