"""Fetch PCSE WOFOST 7.2 reference-case YAMLs and the WOFOST crop parameter files (data only) at pinned commits.

Writes into --out and a MANIFEST.json with SHA-256 per file, source URL and licence.  Licence of the fetched data:
EUPL 1.1 (PCSE and WOFOST_crop_parameters, Alterra/WUR, A. de Wit).  Used as verification data only; the C++
engine is written fresh from the algorithm and does not contain PCSE code.
Run: python -I -X utf8 fetch_pcse_cases.py --out <dir>
"""
import argparse
import concurrent.futures
import hashlib
import json
import pathlib
import sys
import urllib.request

PCSE_REPO = "ajwdewit/pcse"
PCSE_COMMIT = "cb2286e63cc1c62a652baad10b61f555a4a579a4"
CROP_REPO = "ajwdewit/WOFOST_crop_parameters"
CROP_COMMIT_PREFIX = "fc6eda46"   # branch wofost72; full hash resolved through the API
INDICES = list(range(10, 17)) + list(range(40, 45))
COMPONENTS = ["phenology", "assimilation", "partitioning", "leafdynamics", "respiration", "rootdynamics",
              "transpiration", "astro", "potentialproduction", "waterlimitedproduction"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cropsim-data-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    (out / "wofost72").mkdir(parents=True, exist_ok=True)
    (out / "crop_parameters").mkdir(parents=True, exist_ok=True)
    jobs = []
    for c in COMPONENTS:
        for i in INDICES:
            n = f"test_{c}_wofost72_{i:02d}.yaml"
            jobs.append((f"https://raw.githubusercontent.com/{PCSE_REPO}/{PCSE_COMMIT}/tests/test_data/wofost72/{n}",
                         out / "wofost72" / n, PCSE_REPO, PCSE_COMMIT))
    info = json.loads(get(f"https://api.github.com/repos/{CROP_REPO}/commits/{CROP_COMMIT_PREFIX}"))
    crop_full = info["sha"]
    for n in ["potato.yaml", "maize.yaml", "sunflower.yaml"]:
        jobs.append((f"https://raw.githubusercontent.com/{CROP_REPO}/{crop_full}/{n}",
                     out / "crop_parameters" / n, CROP_REPO, crop_full))
    manifest = {"licence": "EUPL 1.1 (PCSE and WOFOST_crop_parameters, Alterra/WUR, A. de Wit)",
                "purpose": "verification data only; not vendored into C++", "files": []}

    def one(j):
        url, path, repo, commit = j
        b = get(url)
        path.write_bytes(b)
        return {"path": str(path.relative_to(out)).replace("\\", "/"), "url": url, "repo": repo, "commit": commit,
                "sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        manifest["files"] = sorted(ex.map(one, jobs), key=lambda f: f["path"])
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8", newline="\n")
    print(len(manifest["files"]), "files; crop params commit", crop_full)


if __name__ == "__main__":
    sys.exit(main())
