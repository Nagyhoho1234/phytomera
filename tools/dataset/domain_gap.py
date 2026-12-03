"""Domain-gap report: synthetic CropSim clouds vs Pheno4D (tomato, maize) and TomatoWUR (tomato).

usage: python -I -X utf8 domain_gap.py --synthetic DIR --pheno4d Pheno4D.zip --tomatowur TomatoWUR.zip --out report_dir

The real datasets are untrusted data used read-only to MEASURE the gap; no CropSim parameter is tuned on them
(PRODUCT_PLAN decision 5). Pheno4D is read straight from the zip; TomatoWUR members are read from the zip as well.
Units: Pheno4D is in millimetres, TomatoWUR and CropSim in metres; the report is in millimetres.
Pheno4D day index: file date 0305 -> day 1 (tomato) and 0313 -> day 1 (maize); the synthetic day axis is
days since emergence + 1 (an alignment assumption stated in the report, not a fit).
"""

import argparse
import io
import json
import re
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

MIN_LEAF_PTS = 30
DT = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("i", "<f4"), ("id", "<u4"), ("c", "<u2"), ("d", "<u2")])


def cloud_stats(xyz_mm, soil, stem, leaf_ids, rng_seed=0):
    """xyz in mm. soil/stem boolean masks, leaf_ids int array (0 = not a leaf instance)."""
    n = len(xyz_mm)
    out = {"points": int(n), "soil_points": int(soil.sum()), "stem_points": int(stem.sum())}
    nonsoil = ~soil
    out["nonsoil_points"] = int(nonsoil.sum())
    ground = float(np.median(xyz_mm[soil, 2])) if soil.sum() > 100 else 0.0
    zs = xyz_mm[nonsoil, 2]
    out["height_mm"] = float(np.percentile(zs, 99.9) - ground) if len(zs) else 0.0
    lens, pts = [], []
    if (leaf_ids > 0).any():
        order = np.argsort(leaf_ids, kind="stable")
        ids_sorted = leaf_ids[order]
        starts = np.flatnonzero(np.r_[True, ids_sorted[1:] != ids_sorted[:-1]])
        ends = np.r_[starts[1:], len(ids_sorted)]
        for a, b in zip(starts, ends):
            if ids_sorted[a] == 0 or b - a < MIN_LEAF_PTS:
                continue
            p = xyz_mm[order[a:b]].astype(np.float64)
            p -= p.mean(0)
            _, vec = np.linalg.eigh(np.cov(p.T))
            t = p @ vec[:, -1]
            lens.append(float(np.percentile(t, 99) - np.percentile(t, 1)))
            pts.append(int(b - a))
    out["leaf_count"] = len(lens)
    out["leaf_lengths_mm"] = lens
    out["leaf_points"] = pts
    if len(zs) > 1000:
        rng = np.random.default_rng(rng_seed)
        pts_ns = xyz_mm[nonsoil]
        tree = cKDTree(pts_ns)
        q = pts_ns[rng.choice(len(pts_ns), min(20000, len(pts_ns)), replace=False)]
        d, _ = tree.query(q, k=2)
        out["nn_spacing_median_mm"] = float(np.median(d[:, 1]))
    return out


def real_task(task):
    zip_path, member, kind, plant, day = task
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        d = pd.read_csv(f, sep=" ", header=None, engine="c")
    xyz = d.iloc[:, :3].to_numpy(np.float32)
    lab = d.iloc[:, 3].to_numpy(np.int32)  # tomato: label; maize: leaf-collar label
    s = cloud_stats(xyz, lab == 0, lab == 1, np.where(lab >= 2, lab, 0))
    s.update({"dataset": "pheno4d", "crop": kind, "plant": plant, "day": day})
    return s


def pheno4d_tasks(zip_path):
    tasks = []
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            m = re.match(r"(Tomato|Maize)(\d+)/[TM]\d+_(\d{4})_a\.txt$", name)
            if not m:
                continue
            kind = m.group(1).lower()
            first = 305 if kind == "tomato" else 313
            date = int(m.group(3))
            day = (date - first + 1) - (7 if date >= 400 else 0)  # March dates only; guards odd names
            tasks.append((str(zip_path), name, kind, int(m.group(2)), day))
    return tasks


def synth_task(args):
    root, sample = args
    cloud_file = next(f["path"] for f in sample["files"] if f["path"].endswith(".ply"))
    data = Path(root, cloud_file).read_bytes()
    end = data.index(b"end_header\n") + len(b"end_header\n")
    a = np.frombuffer(data, dtype=DT, offset=end)
    xyz = np.stack([a["x"], a["y"], a["z"]], 1) * 1000.0
    cls, ids = a["c"], a["id"]
    soil = ids == 0
    stem = cls == 1
    leaf = np.where((cls == 2) | (cls == 11), ids, 0).astype(np.int64)
    s = cloud_stats(xyz.astype(np.float32), soil, stem, leaf)
    truth = json.loads(Path(root, sample["json"]).read_text(encoding="utf-8"))["ground_truth"]
    s.update({"dataset": "synthetic", "crop": sample["crop"], "variant": sample["variant"], "scenario": sample["scenario"],
              "scanner": sample["scanner"], "seed": sample["seed"], "split": sample["split"],
              "sim_day": sample["day"], "day": truth["days_since_emergence"] + 1,
              "truth_height_mm": truth["plant_height_m"] * 1000, "truth_leaf_count": truth["organ_counts"].get("leaf", 0),
              "truth_leaf_area_m2": truth["leaf_area_m2"]})
    return s


def tomatowur_stats(zip_path):
    """Whole-plant clouds (metres): x y z b g r nx ny nz. Annotated labels are in the 0-paper-2Dto3D CSVs."""
    out = []
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        clouds = [n for n in names if re.search(r"point_clouds/.*\.(csv|txt|ply)$", n)]
        ann = {re.search(r"annotations/([^/]+)/", n).group(1): n for n in names
               if re.search(r"0-paper-2Dto3D/annotations/[^/]+/[^/]+\.csv$", n)
               and not n.endswith("_labels.csv") and not n.endswith("_skeleton.csv")}
        for n in sorted(clouds):
            plant = Path(n).stem
            with z.open(n) as f:
                d = pd.read_csv(f, engine="c")
            cols = {c.lower(): c for c in d.columns}
            xyz = d[[cols[k] for k in ("x", "y", "z")]].to_numpy(np.float32) * 1000.0
            s = cloud_stats(xyz, np.zeros(len(xyz), bool), np.zeros(len(xyz), bool), np.zeros(len(xyz), np.int32))
            s.update({"dataset": "tomatowur", "crop": "tomato", "plant": plant, "annotated": plant in ann})
            out.append(s)
    return out


def figures(stats, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = pd.DataFrame(stats)
    figs = {}

    def save(name):
        plt.tight_layout()
        plt.savefig(out / name, dpi=110)
        plt.close()
        figs[name] = name

    groups = [("Pheno4D tomato", (df.dataset == "pheno4d") & (df.crop == "tomato")),
              ("Pheno4D maize", (df.dataset == "pheno4d") & (df.crop == "maize")),
              ("TomatoWUR", df.dataset == "tomatowur"),
              ("synthetic tomato TLS", (df.dataset == "synthetic") & (df.crop == "tomato") & (df.scanner == "tls")),
              ("synthetic tomato triangulation", (df.dataset == "synthetic") & (df.crop == "tomato") & (df.scanner == "tri")),
              ("synthetic maize TLS", (df.dataset == "synthetic") & (df.crop == "maize") & (df.scanner == "tls")),
              ("synthetic maize triangulation", (df.dataset == "synthetic") & (df.crop == "maize") & (df.scanner == "tri"))]
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    for k, key, title in ((0, "points", "points per cloud"), (1, "nn_spacing_median_mm", "median nearest-neighbour spacing (mm, plant points)")):
        data = [df.loc[m, key].dropna().to_numpy() for _, m in groups]
        ax[k].boxplot(data, orientation="horizontal", tick_labels=[g for g, _ in groups], showfliers=False)
        ax[k].set_xscale("log")
        ax[k].set_title(title)
    save("density.png")
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
    for k, (crop, key, title) in enumerate((("tomato", "height_mm", "tomato plant height (mm)"),
                                            ("maize", "height_mm", "maize plant height (mm)"),
                                            ("tomato", "leaf_count", "tomato leaf instances per cloud"))):
        r = df[(df.dataset == "pheno4d") & (df.crop == crop)]
        g = r.groupby("day")[key].agg(["mean", "std"]).reset_index()
        ax[k].errorbar(g["day"], g["mean"], g["std"], color="k", marker="o", label="Pheno4D (mean, sd)")
        s = df[(df.dataset == "synthetic") & (df.crop == crop) & (df.scanner == "tls") & (df.day <= 30)]
        if len(s):
            q = s.groupby("day")[key].quantile([.1, .5, .9]).unstack().reset_index()
            ax[k].plot(q["day"], q[.5], color="tab:green", marker="s", label="synthetic median")
            ax[k].fill_between(q["day"], q[.1], q[.9], color="tab:green", alpha=.25, label="synthetic 10-90%")
        ax[k].set_xlabel("day since emergence (alignment assumption)")
        ax[k].set_title(title)
        ax[k].legend()
    save("traits_per_day.png")
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    for k, crop in enumerate(("tomato", "maize")):
        lo, hi = 12, 21
        real = [v for L in df[(df.dataset == "pheno4d") & (df.crop == crop) & (df.day.between(lo, hi))].leaf_lengths_mm for v in L]
        syn = [v for L in df[(df.dataset == "synthetic") & (df.crop == crop) & (df.scanner == "tls") & (df.day.between(lo, hi))].leaf_lengths_mm for v in L]
        bins = np.linspace(0, 450, 46)
        ax[k].hist(real, bins=bins, density=True, alpha=.5, color="k", label=f"Pheno4D (n={len(real)})")
        ax[k].hist(syn, bins=bins, density=True, alpha=.5, color="tab:green", label=f"synthetic (n={len(syn)})")
        ax[k].set_title(f"{crop}: leaf-instance length, days {lo}-{hi} since emergence")
        ax[k].set_xlabel("PCA extent (mm)")
        ax[k].legend()
    save("leaf_size.png")
    return figs


def summary_tables(stats):
    df = pd.DataFrame(stats)
    rows = []
    for (ds, crop, scanner), g in df.assign(scanner=df.get("scanner", pd.Series(dtype=object)).fillna("-")).groupby(["dataset", "crop", "scanner"]):
        rows.append({"dataset": ds, "crop": crop, "scanner": scanner, "clouds": len(g),
                     "points_median": float(g.points.median()), "points_p10": float(g.points.quantile(.1)),
                     "points_p90": float(g.points.quantile(.9)),
                     "nn_spacing_median_mm": float(g.nn_spacing_median_mm.median()),
                     "height_median_mm": float(g.height_mm.median()), "leaf_instances_median": float(g.leaf_count.median()),
                     "leaf_length_median_mm": float(np.median([v for L in g.leaf_lengths_mm for v in L]) if sum(len(L) for L in g.leaf_lengths_mm) else float("nan")),
                     "soil_fraction": float((g.soil_points / g.points).median())})
    return rows


def matched(stats, crop):
    """Day 12-21 since emergence: real vs synthetic (tls) numbers quoted in the findings."""
    df = pd.DataFrame(stats)
    sel = lambda m: df[m & df.day.between(12, 21)]
    real = sel((df.dataset == "pheno4d") & (df.crop == crop))
    syn = sel((df.dataset == "synthetic") & (df.crop == crop) & (df.scanner == "tls"))
    flat = lambda r: [v for L in r.leaf_lengths_mm for v in L]
    return {"crop": crop, "real_clouds": len(real), "synthetic_clouds": len(syn),
            "height_mm": [float(real.height_mm.median()), float(syn.height_mm.median())] if len(real) and len(syn) else None,
            "leaf_instances": [float(real.leaf_count.median()), float(syn.leaf_count.median())] if len(real) and len(syn) else None,
            "leaf_length_mm": [float(np.median(flat(real))), float(np.median(flat(syn)))] if flat(real) and flat(syn) else None,
            "points": [float(real.points.median()), float(syn.points.median())] if len(real) and len(syn) else None}


HTML = """<!doctype html><html lang="en"><meta charset="utf-8"><title>CropSim domain-gap report: synthetic vs Pheno4D / TomatoWUR</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#222}}table{{border-collapse:collapse;font-size:13px}}td,th{{border:1px solid #bbb;padding:3px 8px;text-align:right}}th{{background:#eee}}td:first-child,td:nth-child(2),td:nth-child(3){{text-align:left}}img{{max-width:100%}}.note{{background:#fff7e0;border-left:4px solid #e0a800;padding:.5em 1em}}code{{background:#f2f2f2;padding:0 3px}}</style>
<h1>Domain gap: synthetic CropSim clouds vs real point clouds</h1>
<p class="note"><b>Held-out comparison.</b> Pheno4D and TomatoWUR were used only to measure this gap. No CropSim or scanner parameter was tuned on them. All synthetic data are simulated; the plants are literature-driven virtual plants, not observations.</p>
<h2>Data</h2>
{data_table}
<h2>Summary statistics</h2>
<p>Median over clouds. Soil fraction is of all points. Leaf instance = a labelled leaf (Pheno4D: leaf/leaflet instance; CropSim: one organ id of class leaf or cotyledon). Leaf length = 1st-99th percentile extent along the instance's first principal axis.</p>
{summary_table}
<h2>1. Point density</h2><img src="density.png">
<p>{density_text}</p>
<h2>2. Per-day traits</h2><img src="traits_per_day.png">
<p>{traits_text}</p>
<h2>3. Organ size</h2><img src="leaf_size.png">
<p>{leaf_text}</p>
<h2>Caveats</h2>
<ul><li>Day alignment: Pheno4D day 1 is shortly after first sprouts (P01 p5, p9); the synthetic axis is model days since emergence + 1. This is an assumption, not a fit.</li>
<li>Leaf instance granularity differs: Pheno4D tomato instances are leaflet-scale (up to {max_real_leaf} per cloud), CropSim tomato leaves are whole compound leaves.</li>
<li>Pheno4D covers only seedlings (21 d tomato, 13 d maize); TomatoWUR plants are medium-sized (<80 cm) and come from shape-from-silhouette (15 cameras), so their density is not a laser sensor's.</li>
<li>CropSim triangulation spacing is a deliberate design choice about 300x coarser than the real sensor (see <code>docs/DATASET.md</code>); the gap in density is therefore expected and is reported, not corrected.</li>
<li>CropSim geometry has no leaf curvature, wilting or occluding clutter such as pot rims and supports.</li></ul>
<p>Generated by <code>tools/dataset/domain_gap.py</code>. Machine-readable numbers: <a href="gap_summary.json">gap_summary.json</a>.</p></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", required=True)
    ap.add_argument("--pheno4d", required=True)
    ap.add_argument("--tomatowur", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--data-info", help="JSON with url/hash/size entries for the real datasets")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "cache_stats.json"
    if cache.exists():
        stats = json.loads(cache.read_text(encoding="utf-8"))
    else:
        manifest = json.loads((Path(args.synthetic) / "manifest.json").read_text(encoding="utf-8"))
        with Pool(args.workers) as pool:
            print("Pheno4D...", file=sys.stderr)
            stats = pool.map(real_task, pheno4d_tasks(args.pheno4d), chunksize=1)
            print("synthetic...", file=sys.stderr)
            samples = [(args.synthetic, s) for s in manifest["samples"] if s["crop"] in ("tomato", "maize")]
            stats += pool.map(synth_task, samples, chunksize=16)
        print("TomatoWUR...", file=sys.stderr)
        stats += tomatowur_stats(args.tomatowur)
        cache.write_text(json.dumps(stats), encoding="utf-8")
    figures(stats, out)
    table = summary_tables(stats)
    m_t, m_m = matched(stats, "tomato"), matched(stats, "maize")
    df = pd.DataFrame(stats)
    fmt = lambda v: "n/a" if v is None else f"{v:.0f}" if abs(v) >= 100 else f"{v:.1f}"
    pair = lambda p: "n/a" if p is None else f"real {fmt(p[0])} vs synthetic {fmt(p[1])}"
    tw = df[df.dataset == "tomatowur"]
    syn_t = df[(df.dataset == "synthetic") & (df.crop == "tomato") & (df.scanner == "tls")]
    syn_tri = df[(df.dataset == "synthetic") & (df.crop == "tomato") & (df.scanner == "tri")]
    p4 = df[(df.dataset == "pheno4d") & (df.crop == "tomato")]
    dens = (f"Pheno4D tomato clouds hold a median {p4.points.median():,.0f} points (median plant-point NN spacing {p4.nn_spacing_median_mm.median():.2f} mm); "
            f"TomatoWUR clouds {tw.points.median():,.0f} points ({tw.nn_spacing_median_mm.median():.2f} mm). Synthetic tomato TLS clouds hold {syn_t.points.median():,.0f} points "
            f"({syn_t.nn_spacing_median_mm.median():.2f} mm) and triangulation clouds {syn_tri.points.median():,.0f} ({syn_tri.nn_spacing_median_mm.median():.2f} mm). "
            f"Synthetic clouds are about {p4.points.median() / max(syn_tri.points.median(), 1):.0f} times sparser than Pheno4D at the point-count level.")
    traits = (f"Matched stage (days 12-21 since emergence), tomato: height {pair(m_t['height_mm'])} mm; leaf instances {pair(m_t['leaf_instances'])}. "
              f"Maize: height {pair(m_m['height_mm'])} mm; leaf instances {pair(m_m['leaf_instances'])}.")
    leaf = (f"Median leaf-instance length, tomato: {pair(m_t['leaf_length_mm'])} mm; maize: {pair(m_m['leaf_length_mm'])} mm. "
            "Tomato instance granularity differs (leaflets vs whole leaves), so the tomato comparison is indicative only.")
    info = json.loads(Path(args.data_info).read_text(encoding="utf-8")) if args.data_info else []
    data_table = "<table><tr><th>dataset</th><th>source</th><th>file</th><th>bytes</th><th>sha256</th></tr>" + "".join(
        f"<tr><td>{i['name']}</td><td>{i['url']}</td><td>{i['file']}</td><td>{i['bytes']:,}</td><td style='font-size:10px'>{i['sha256']}</td></tr>" for i in info) + "</table>"
    cols = ["dataset", "crop", "scanner", "clouds", "points_median", "nn_spacing_median_mm", "height_median_mm", "leaf_instances_median", "leaf_length_median_mm", "soil_fraction"]
    summary_table = "<table><tr>" + "".join(f"<th>{c}</th>" for c in cols) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{r[c]:,.2f}</td>" if isinstance(r[c], float) else f"<td>{r[c]}</td>" for c in cols) + "</tr>" for r in table) + "</table>"
    max_real = int(p4.leaf_count.max())
    (out / "index.html").write_text(HTML.format(data_table=data_table, summary_table=summary_table, density_text=dens,
                                                traits_text=traits, leaf_text=leaf, max_real_leaf=max_real), encoding="utf-8")
    (out / "gap_summary.json").write_text(json.dumps({"table": table, "matched_tomato": m_t, "matched_maize": m_m}, indent=1), encoding="utf-8")
    print(f"report written to {out / 'index.html'}")


if __name__ == "__main__":
    main()
