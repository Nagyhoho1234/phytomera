"""Old-versus-new report for the C6 site-soil input change (post-review soil input change, rule fixed before the look).

Reads the stored old report.json, the train/held-out outputs of score_sites.py and the Hungarian scenario results (old class-soil v1
and new site soils); writes examples/yield/wofost/calibration/report_sitesoils.json and an HTML section that is inserted in index.html.
Arithmetic only: no simulation and no held-out access here.
Run: python -I -X utf8 report_sitesoils.py --train <json> --heldout <json>
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heldout_overlap as ho  # noqa: E402
import field_runner as fr  # noqa: E402

ROOT = fr.ROOT
CAL = ROOT / "examples/yield/wofost/calibration"
HUN = ROOT / "examples/yield/wofost/hungary"
VARS = (("default", "Default [M-sw]"), ("pheno_only", "Phenology [C]"), ("calibrated", "Phenology + growth [C]"))
LABEL = {("maize", "heldout_hu"): "Maize Hungarian DROPS", ("maize", "heldout_rainfed"): "Maize non-HU rainfed DROPS",
         ("maize", "heldout_welcker"): "Maize Welcker 2022", ("potato", "heldout_central_eu"): "Potato central-EU Bintje",
         ("potato", "heldout_cultivar"): "Potato other cultivars"}
MARKER = "<!--SITESOILS-->"


def cell(m):
    return "n/a" if not m.get("n") else f"{m['bias_pct']:+.1f} / {m['rrmse_pct']:.1f}"


def hungary_table():
    def load(p):
        out = {}
        for r in csv.DictReader(open(p, encoding="utf-8")):
            out.setdefault((r["site"], r["crop"], r["mode"], r["paramset"]), []).append(float(r["twso_kg_ha"]))
        return {k: st.mean(v) for k, v in out.items()}
    old, new = load(HUN / "results_v1_class_soils.csv"), load(HUN / "results.csv")
    rows = []
    for k in sorted(new):
        rows.append({"site": k[0], "crop": k[1], "mode": k[2], "paramset": k[3], "old_mean_kg_ha": old[k], "new_mean_kg_ha": new[k],
                     "change_pct": 100 * (new[k] - old[k]) / old[k]})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", required=True)
    ap.add_argument("--heldout", required=True)
    a = ap.parse_args()
    old = json.loads((CAL / "report.json").read_text(encoding="utf-8"))
    tr = json.loads(pathlib.Path(a.train).read_text(encoding="utf-8"))
    hd = json.loads(pathlib.Path(a.heldout).read_text(encoding="utf-8"))
    out = {"title": "C6 post-review soil input change, rule fixed before the look", "rule": "data/params/yield/wofost/soils/SITE_SOIL_RULE_v1.json",
           "train_check": {c: {k: v for k, v in tr["crops"][c].items() if k != "rows"} for c in tr["crops"]}, "heldout": {}, "hungary": hungary_table()}
    rows_html = []
    for crop in ("maize", "potato"):
        old_groups = {g: v for g, v in old["crops"][crop]["groups"].items()}
        new_groups = dict(old_groups)
        new_groups.update(hd["crops"][crop]["groups"])
        # same train group (unchanged) so the overlap check is identical
        so, sn = ho.stratified(crop, {g: old_groups[g] for g in old_groups if g == "train" or g in hd["crops"][crop]["groups"]}), \
            ho.stratified(crop, {g: new_groups[g] for g in old_groups if g == "train" or g in hd["crops"][crop]["groups"]})
        out["heldout"][crop] = {"old": so, "new": sn, "soil_label": hd["crops"][crop]["soil_label"]}
        for g in hd["crops"][crop]["groups"]:
            for reg, rl in (("pp", "Watered (PP)"), ("wlp_fd", "Rainfed (WLP-FD)")):
                n_all = so[g][reg]["default"]["all"].get("n", 0)
                if not n_all:
                    continue
                n_no = so[g][reg]["default"]["no_overlap"].get("n", 0)
                cells = ""
                for v, _ in VARS:
                    for sel in ("all", "no_overlap"):
                        o, n = so[g][reg][v][sel], sn[g][reg][v][sel]
                        same = abs(o.get("bias_pct", 0) - n.get("bias_pct", 0)) < 1e-9 and abs(o.get("rrmse_pct", 0) - n.get("rrmse_pct", 0)) < 1e-9
                        cells += f"<td>{cell(o)}" + ("" if same else f" &rarr; <b>{cell(n)}</b>") + "</td>" if not (sel == "no_overlap" and n_no == n_all) \
                            else "<td>same</td>"
                rows_html.append(f"<tr><th>{rl}: {html.escape(LABEL[(crop, g)])}</th><td>{n_all}" + ("" if n_no == n_all else f" / {n_no}") + f"</td>{cells}</tr>")
    head = "".join(f"<th colspan='2'>{html.escape(l)}</th>" for _, l in VARS)
    sub = "<th>all cases</th><th>without overlap</th>" * 3
    table = (f"<table><tr><th rowspan='2'>Held-out group</th><th rowspan='2'>n (all / without overlap)</th>{head}</tr><tr>{sub}</tr>"
             + "".join(rows_html) + "</table>")
    hrows = "".join(f"<tr><td>{r['site']}</td><td>{r['crop']}</td><td>{r['mode']}</td><td>{r['paramset']}</td><td>{r['old_mean_kg_ha']:.0f}</td>"
                    f"<td>{r['new_mean_kg_ha']:.0f}</td><td>{r['change_pct']:+.1f}</td></tr>" for r in out["hungary"])
    htable = ("<table><tr><th>Site</th><th>Crop</th><th>Mode</th><th>Parameter set</th><th>Mean 1986-2025, class soil v1 (kg/ha)</th>"
              f"<th>Site soil (kg/ha)</th><th>Change %</th></tr>{hrows}</table>")
    (CAL / "report_sitesoils.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    (CAL / "sitesoils_tables.html").write_text(MARKER + table + "\n" + htable, encoding="utf-8")
    print("tables written", len(rows_html), "rows;", len(out["hungary"]), "Hungary cells")


if __name__ == "__main__":
    main()
