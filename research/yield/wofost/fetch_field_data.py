"""Fetch the public field datasets used by C6 calibration (data only) and write a manifest.

Datasets (licence in the manifest):
  Raymundo et al. 2018 global potato set  Harvard Dataverse doi:10.7910/DVN/4KJ5ME   CC0 1.0
  DROPS maize network                      Recherche Data Gouv doi:10.15454/IASSTN    CC BY-SA 4.0
  Welcker et al. 2022 genetic-progress     Recherche Data Gouv doi:10.15454/KLD0GH    CC BY 4.0
Large raw data lives in the data_external directory (outside the repo); the repo keeps the manifest
(URL, retrieval date, SHA-256, licence).
Run: python -I -X utf8 fetch_field_data.py --out <data_external> --manifest <json>
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import urllib.request

DVN = "https://dataverse.harvard.edu"
RDG = "https://entrepot.recherche.data.gouv.fr"
DROPS_PREFIXES = ("0_Data_outline", "10-", "11-", "12a-", "12b-", "1-Env", "2a-", "2b-", "3b-", "5-Leaf")
SETS = {
    "Raymundo2018_potato": dict(base=DVN, doi="10.7910/DVN/4KJ5ME", licence="CC0 1.0",
                                want=lambda n: n.endswith(".7z") or n.endswith(".rar")),
    "DROPS_maize": dict(base=RDG, doi="10.15454/IASSTN",
                        licence="CC BY-SA 4.0 (share-alike: derived files inherit BY-SA)",
                        want=lambda n: n.startswith(DROPS_PREFIXES)),
    "Welcker2022_maize": dict(base=RDG, doi="10.15454/KLD0GH", licence="CC BY 4.0",
                              want=lambda n: "ijlm" in n.lower()),
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cropsim-data-fetch"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    man = {"retrieved_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "datasets": {}}
    for name, s in SETS.items():
        meta = json.loads(get(f"{s['base']}/api/datasets/:persistentId/?persistentId=doi:{s['doi']}"))
        ver = meta["data"]["latestVersion"]
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        files = []
        for f in ver["files"]:
            label = f["label"]
            if not s["want"](label):
                continue
            url = f"{s['base']}/api/access/datafile/{f['dataFile']['id']}"
            blob = get(url)
            (d / label).write_bytes(blob)
            files.append({"file": label, "url": url, "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                          "md5_published": f["dataFile"].get("md5")})
            print(name, label, len(blob))
        man["datasets"][name] = {"doi": f"https://doi.org/{s['doi']}", "licence": s["licence"],
                                 "version": ver.get("versionNumber"), "release_time": ver.get("releaseTime"),
                                 "files": files}
    pathlib.Path(a.manifest).write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
