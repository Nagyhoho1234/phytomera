"""Aggregate sim2real results_<crop>.json into results.json, a bar plot and the report page.

usage: python -I -X utf8 make_report.py --dir examples/dataset/sim2real
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # python -I does not add the script dir

ORDER = ["real_only_n1", "real_only_n3", "real_only_n4", "synth_only", "synth_all_days", "synth_ft_n1", "synth_ft_n3", "synth_ft_n4", "synth_fteq_n1", "synth_fteq_n3"]
LABEL = {"real_only_n1": "real only, 1 plant", "real_only_n3": "real only, 3 plants", "real_only_n4": "real only, 4 plants",
         "synth_only": "synthetic only (seedling-stage days)", "synth_all_days": "synthetic only (all days, ablation)",
         "synth_ft_n1": "synthetic + fine-tune 1 plant", "synth_ft_n3": "synthetic + fine-tune 3 plants",
         "synth_ft_n4": "synthetic + fine-tune 4 plants",
         "synth_fteq_n1": "synthetic + fine-tune 1 plant, equal budget to real-only (ablation)",
         "synth_fteq_n3": "synthetic + fine-tune 3 plants, equal budget to real-only (ablation)"}
CLASSES = {"tomato": ["other", "stem", "leaf"], "maize": ["other", "plant"]}


def agg(runs, exp, target, key):
    v = [r[target][key] for r in runs if r["experiment"] == exp and target in r]
    return (float(np.mean(v)), float(np.std(v)), len(v)) if v else None


def iou_agg(runs, exp, target, ci):
    v = [r[target]["iou"][ci] for r in runs if r["experiment"] == exp and target in r]
    return (float(np.mean(v)), float(np.std(v))) if v else None


def fmt(a):
    return "-" if a is None else f"{a[0]:.3f} &plusmn; {a[1]:.3f}"


PAIRS = [("S0", "R_p4"), ("S0", "R_p1"), ("M_p1", "R_p1"), ("M_p4", "R_p4"), ("M_c1", "R_c1"), ("F_p1", "R_p1"), ("F_p1", "S0")]


def is_a5_runs(runs):
    return any(r["experiment"] not in ORDER for r in runs)


def a5_summary(runs, crop, banner=""):
    """A5 results (arms T0/S0/R_*/M_*/F_*/A-*): per-experiment mean/sd over seeds plus cluster-bootstrap paired differences
    over the test clouds (needs `store_cloud_cm`). Returns (summary dict, html fragment)."""
    exps = list(dict.fromkeys(r["experiment"] for r in runs))
    targets = ["pheno4d_test"] + (["tomatowur_all"] if crop == "tomato" else [])
    summ, rows = {}, []
    for exp in exps:
        e = {"seeds": sorted({r["seed"] for r in runs if r["experiment"] == exp})}
        for t in targets:
            e[t] = {k: agg(runs, exp, t, k) for k in ("miou", "plant_miou", "oa")}
        e["synthetic_test_miou"] = agg(runs, exp, "synthetic_test", "miou")
        summ[exp] = e
        cells = "".join(f"<td>{fmt(e[t]['miou'])}</td><td>{fmt(e[t]['plant_miou'])}</td>" for t in targets)
        rows.append(f"<tr><td>{exp}</td><td>{len(e['seeds'])}</td>{cells}<td>{fmt(e['synthetic_test_miou'])}</td></tr>")
    paired = {}
    if True:
        import trainer as T
        by = {}
        for r in runs:
            by.setdefault(r["experiment"], {})[r["seed"]] = r
        for a, b in PAIRS:
            seeds = sorted(set(by.get(a, {})) & set(by.get(b, {})))
            pa = [np.asarray(by[a][s]["pheno4d_test_cloud_cm"]) for s in seeds if "pheno4d_test_cloud_cm" in by[a][s] and "pheno4d_test_cloud_cm" in by[b][s]]
            pb = [np.asarray(by[b][s]["pheno4d_test_cloud_cm"]) for s in seeds if "pheno4d_test_cloud_cm" in by[a][s] and "pheno4d_test_cloud_cm" in by[b][s]]
            if pa:  # seed-averaged per-cloud confusion keeps the clouds as the resampling unit
                paired[f"{a}-{b}"] = T.paired_bootstrap(np.sum(pa, 0), np.sum(pb, 0), n_boot=1000)
    prow = "".join(f"<tr><td>{k}</td><td>{v['diff']:+.3f}</td><td>[{v['lo']:+.3f}, {v['hi']:+.3f}]</td></tr>" for k, v in paired.items())
    head = "".join(f"<th colspan=2>{t}</th>" for t in targets)
    html = (f"<h3>{crop.capitalize()}</h3><table><tr><th rowspan=2>Experiment</th><th rowspan=2>Seeds</th>{head}<th>Synthetic test</th></tr>"
            f"<tr>{'<th>mIoU</th><th>plant mIoU</th>' * len(targets)}<th>mIoU</th></tr>{''.join(rows)}</table>"
            f"<h4>Paired plant-mIoU differences (cluster bootstrap over test clouds)</h4><table><tr><th>A-B</th><th>diff</th><th>95% CI</th></tr>{prow}</table>")
    return {"experiments": summ, "paired": paired}, html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--banner", default="", help="text shown at the top of the report (e.g. the engineering-shakedown label)")
    args = ap.parse_args()
    d = Path(args.dir)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = {}
    html_tables = []
    for crop in ("tomato", "maize"):
        f = d / f"results_{crop}.json"
        if not f.exists():
            continue
        runs = json.loads(f.read_text(encoding="utf-8"))["runs"]
        if is_a5_runs(runs):
            summary[crop], frag = a5_summary(runs, crop)
            html_tables.append(frag)
            continue
        targets = ["pheno4d_test"] + (["tomatowur_all"] if crop == "tomato" else [])
        summary[crop] = {}
        rows = []
        for exp in ORDER:
            if not any(r["experiment"] == exp for r in runs):
                continue
            e = {"seeds": sorted({r["seed"] for r in runs if r["experiment"] == exp})}
            for t in targets:
                e[t] = {"miou": agg(runs, exp, t, "miou"), "plant_miou": agg(runs, exp, t, "plant_miou"), "oa": agg(runs, exp, t, "oa"),
                        "iou": {c: iou_agg(runs, exp, t, i) for i, c in enumerate(CLASSES[crop])}}
            e["synthetic_test_miou"] = agg(runs, exp, "synthetic_test", "miou")
            summary[crop][exp] = e
            cells = "".join(f"<td>{fmt(e[t]['miou'])}</td><td>{fmt(e[t]['plant_miou'])}</td><td>{fmt(e[t]['oa'])}</td>"
                            + "".join(f"<td>{fmt(e[t]['iou'][c])}</td>" for c in CLASSES[crop]) for t in targets)
            rows.append(f"<tr><td>{LABEL[exp]}</td><td>{len(e['seeds'])}</td>{cells}<td>{fmt(e['synthetic_test_miou'])}</td></tr>")
        head = "".join(f"<th colspan='{3 + len(CLASSES[crop])}'>{'Pheno4D test plants 5-7' if t == 'pheno4d_test' else 'TomatoWUR (44 plants, no fine-tuning on it)'}</th>" for t in targets)
        sub = "".join("<th>mIoU</th><th>plant mIoU</th><th>OA</th>" + "".join(f"<th>IoU {c}</th>" for c in CLASSES[crop]) for _ in targets)
        html_tables.append(f"<h3>{crop.capitalize()}</h3><table><tr><th rowspan=2>Experiment</th><th rowspan=2>Seeds</th>{head}<th>Synthetic test<br>mIoU</th></tr>"
                           f"<tr>{sub}<th></th></tr>{''.join(rows)}</table>")
        # plot
        fig, ax = plt.subplots(figsize=(8, 4))
        exps = [x for x in ORDER if x in summary[crop]]
        for k, t in enumerate(targets):
            m = [summary[crop][x][t]["plant_miou"][0] for x in exps]
            s = [summary[crop][x][t]["plant_miou"][1] for x in exps]
            ax.barh(np.arange(len(exps)) + k * 0.38, m, 0.38, xerr=s, label="Pheno4D test" if t == "pheno4d_test" else "TomatoWUR")
        ax.set_yticks(np.arange(len(exps)) + 0.19 * (len(targets) - 1))
        ax.set_yticklabels([LABEL[x] for x in exps], fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel("plant mIoU (classes other than 'other'), mean over seeds, bar = s.d.")
        ax.set_title(f"{crop}: sim-to-real segmentation")
        ax.legend()
        fig.tight_layout()
        fig.savefig(d / f"plot_{crop}.png", dpi=110)
        plt.close(fig)
    if not summary:
        raise SystemExit(f"no results_<crop>.json found in {d}")
    for crop_, sm in summary.items():
        if not sm or (isinstance(sm, dict) and not (sm.get("experiments") or any(k in sm for k in ORDER))):
            raise SystemExit(f"{crop_}: results contain no known experiment")
    (d / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    plots = "".join(f"<img src='plot_{c}.png' style='max-width:48%'>" for c in summary if (d / f"plot_{c}.png").exists())
    banner = f"<p class='warn'><b>{args.banner}</b></p>" if args.banner else ""
    notes = (d / "notes.html").read_text(encoding="utf-8") if (d / "notes.html").exists() else ""
    page = f"""<!doctype html><html><head><meta charset='utf-8'><title>CropSim sim-to-real baseline (A4)</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:1250px;margin:2em auto;padding:0 1em;line-height:1.45}}
table{{border-collapse:collapse;font-size:12px;margin:1em 0}}td,th{{border:1px solid #bbb;padding:3px 7px;text-align:right}}td:first-child,th:first-child{{text-align:left}}
th{{background:#eee}}.warn{{background:#fff4d6;border-left:4px solid #d9a400;padding:.5em 1em}}</style></head><body>
<h1>Sim-to-real segmentation baseline (Track A4)</h1>
<p class='warn'>Synthetic data are simulated; the plants are literature-driven virtual plants and the scanners are models. Pheno4D and TomatoWUR are
held out: they were never used to set a simulator or scanner parameter. Numbers are reported as measured.</p>
{banner}{notes}
<h2>Results</h2>
<p>Pooled over all test points, mean &plusmn; s.d. over seeds. &quot;plant mIoU&quot; averages the stem and leaf classes (tomato) or the plant class (maize) and excludes the easy
&quot;other&quot; (soil/pot) class.</p>
{''.join(html_tables)}
{plots}
</body></html>"""
    (d / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
