"""Aggregate sim2real results_<crop>.json into results.json, a bar plot and the report page.

usage: python -I -X utf8 make_report.py --dir examples/dataset/sim2real
"""
import argparse
import json
from pathlib import Path

import numpy as np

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    d = Path(ap.parse_args().dir)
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
    (d / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    plots = "".join(f"<img src='plot_{c}.png' style='max-width:48%'>" for c in summary)
    notes = (d / "notes.html").read_text(encoding="utf-8") if (d / "notes.html").exists() else ""
    page = f"""<!doctype html><html><head><meta charset='utf-8'><title>CropSim sim-to-real baseline (A4)</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;max-width:1250px;margin:2em auto;padding:0 1em;line-height:1.45}}
table{{border-collapse:collapse;font-size:12px;margin:1em 0}}td,th{{border:1px solid #bbb;padding:3px 7px;text-align:right}}td:first-child,th:first-child{{text-align:left}}
th{{background:#eee}}.warn{{background:#fff4d6;border-left:4px solid #d9a400;padding:.5em 1em}}</style></head><body>
<h1>Sim-to-real segmentation baseline (Track A4)</h1>
<p class='warn'>Synthetic data are simulated; the plants are literature-driven virtual plants and the scanners are models. Pheno4D and TomatoWUR are
held out: they were never used to set a simulator or scanner parameter. Numbers are reported as measured.</p>
{notes}
<h2>Results</h2>
<p>Pooled over all test points, mean &plusmn; s.d. over seeds. &quot;plant mIoU&quot; averages the stem and leaf classes (tomato) or the plant class (maize) and excludes the easy
&quot;other&quot; (soil/pot) class.</p>
{''.join(html_tables)}
{plots}
</body></html>"""
    (d / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
