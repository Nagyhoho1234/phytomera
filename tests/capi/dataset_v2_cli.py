"""CTest: `cropsim dataset` smoke_v2 (A5.2/A5.3): deterministic across worker counts, validator-clean, v2 features present.

usage: dataset_v2_cli.py CROPSIM SMOKE_V2_CONFIG VALIDATOR
Runs the smoke_v2 dataset with 1 and 3 workers, requires byte-identical trees, runs the validator with --full-clouds on
the result and checks: part classes 16/17 occur in tomato clouds, scene classes 18/19 occur, every tri_matched sample
records its randomisation draws and spacing rule, scenario `lowlight` exists only for variant S, content duplicates
were dropped, and the TLS and triangulation profiles stay separate in the manifest.
"""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


def run(exe, config, out, workers):
    r = subprocess.run([exe, "dataset", config, "--out", str(out), "--workers", str(workers), "--quiet"],
                       capture_output=True, text=True, timeout=1500)
    if r.returncode != 0:
        raise SystemExit(f"dataset exit {r.returncode}\nstdout: {r.stdout}\nstderr: {r.stderr}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def tree(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def main():
    exe, config, validator = sys.argv[1], sys.argv[2], sys.argv[3]
    base = Path(tempfile.mkdtemp(prefix="cropsim_dataset_v2_"))
    try:
        a, b = base / "w1", base / "w3"
        sa = run(exe, config, a, 1)
        run(exe, config, b, 3)
        if sa["failed_series"] != 0 or sa["samples"] < 40:
            raise SystemExit(f"unexpected summary {sa}")
        ta, tb = tree(a), tree(b)
        if ta != tb:
            raise SystemExit(f"outputs differ between worker counts: {(sorted(set(ta) ^ set(tb)) or [k for k in ta if ta[k] != tb[k]])[:5]}")
        v = subprocess.run([sys.executable, "-I", "-X", "utf8", validator, str(a), "--full-clouds"],
                           capture_output=True, text=True, timeout=1500)
        if v.returncode != 0:
            raise SystemExit(f"validator exit {v.returncode}\n{v.stderr}")
        summary = json.loads(v.stdout.strip().splitlines()[-1])
        classes = {int(k) for k in summary.get("points_by_class", {})}
        for need in (16, 17, 18, 19):
            if need not in classes:
                raise SystemExit(f"class {need} never occurs: {sorted(classes)}")
        manifest = json.loads((a / "manifest.json").read_text(encoding="utf-8"))
        if manifest["deduplicated_count"] < 1 or summary["duplicate_rate"] > 0.01:
            raise SystemExit(f"de-duplication not effective: {manifest['deduplicated_count']}, {summary['duplicate_rate']}")
        profiles = Counter()
        for s in manifest["samples"]:
            truth = json.loads((a / s["json"]).read_text(encoding="utf-8"))
            profiles[truth["scanner"]["profile"]] += 1
            if s["scenario"] == "lowlight" and s["variant"] != "S":
                raise SystemExit("lowlight scenario leaked into a non-S variant")
            report = truth["scan_report"]
            if s["scanner"] == "tri_matched":
                rec = report["randomisation"]
                if not rec["enabled"] or len(rec["draws"]) < 7 or "pole" not in rec["scene"] or "pot_rim" not in rec["scene"]:
                    raise SystemExit(f"{s['id']}: incomplete randomisation record")
                if report["spacing"]["rule"] != "voxel_fraction":
                    raise SystemExit(f"{s['id']}: spacing rule not applied")
            if s["scanner"] == "tls" and rec_enabled(report):
                raise SystemExit(f"{s['id']}: the TLS profile must not be randomised in the smoke config")
        if set(profiles) != {"tls_field_registered", "triangulation_pheno4d"}:
            raise SystemExit(f"profiles {dict(profiles)}")
        print(f"dataset_v2_cli ok: {sa['samples']} samples, {len(ta)} files identical for 1 and 3 workers, "
              f"{manifest['deduplicated_count']} duplicates dropped, profiles {dict(profiles)}")
    finally:
        shutil.rmtree(base, ignore_errors=True)


def rec_enabled(report):
    return bool(report.get("randomisation", {}).get("enabled"))


if __name__ == "__main__":
    main()
