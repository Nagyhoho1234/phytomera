"""Domain-gap report v2 (A5.4): synthetic CropSim clouds vs Pheno4D (tomato, maize) and TomatoWUR (tomato).

usage:
  python -I -X utf8 domain_gap.py --synthetic DIR --pheno4d Pheno4D.zip --tomatowur TomatoWUR.zip --out report_dir
         [--cache-dir DIR] [--workers 40] [--data-info JSON] [--legacy-summary JSON] [--force-real]

Runs unchanged on any dataset version (path argument). Metrics: tools/dataset/gap_metrics.py (unit-tested).
Defaults: --workers 40, --cache-dir C:/cropsim_work/a54 (fast SSD; real and synthetic stat caches).
Outputs in --out: gap_summary.json (D1-D5 pass/fail, per-profile tables, signatures, class shares, stage windows),
index.html, v2_*.png, holdout_looks.jsonl (append-only look log).

Held-out discipline (binding): Pheno4D and TomatoWUR are evaluation-only and are read to MEASURE the gap. Nothing computed
here is written back to any generator, scanner or plant parameter. Every run that touches real-data statistics appends a
line to holdout_looks.jsonl. A failed check leads to a fix justified from literature, sensor specification or design rule.

Units: report in millimetres; Pheno4D is mm, TomatoWUR and CropSim are metres. Day axis: synthetic = days since emergence + 1;
Pheno4D file date 0305 (tomato) / 0313 (maize) = day 1 (an alignment assumption, not a fit).
"""

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I removes the script dir from sys.path

import numpy as np
import pandas as pd

import gap_metrics as gm

DT = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("i", "<f4"), ("id", "<u4"), ("c", "<u2"), ("d", "<u2")])
PRIMARY_PROFILE = "triangulation_pheno4d"   # the Pheno4D-matched scanner (D3, D9)
SIG_KEYS = ["stem_z50", "stem_r50", "leaf_z50", "leaf_r50", "soil_z50", "soil_r50"]


def finish(rec, mm_scale):
    """Convert input-unit lengths to mm and flatten."""
    rec["height_mm"] = rec.pop("H_in") * mm_scale
    rec["unit_mm"] = rec.pop("unit_in") * mm_scale
    rec["nn_mm"] = rec["nn_norm"] * rec["unit_mm"]
    rec["leaf_lengths_mm"] = [v * mm_scale for v in rec.pop("leaf_lengths_in")]
    return rec


def real_task(task):
    zip_path, member, kind, plant, day = task
    with zipfile.ZipFile(zip_path) as z, z.open(member) as f:
        d = pd.read_csv(f, sep=" ", header=None, engine="c")
    xyz = d.iloc[:, :3].to_numpy(np.float32)
    lab = d.iloc[:, 3].to_numpy(np.int32)   # tomato: label; maize: leaf-collar label (column 4)
    group = np.where(lab == 0, 0, np.where(lab == 1, 1, 2)).astype(np.uint8)
    rec = finish(gm.cloud_record(xyz, group, np.where(lab >= 2, lab, 0)), 1.0)
    rec.update({"dataset": "pheno4d", "crop": kind, "plant": plant, "day": day})
    return rec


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
            day = (date - first + 1) - (7 if date >= 400 else 0)
            tasks.append((str(zip_path), name, kind, int(m.group(2)), day))
    return tasks


def tomatowur_records(zip_path):
    """Whole-plant clouds (metres, no soil, no labels in the cloud files): label-free metrics only."""
    out = []
    with zipfile.ZipFile(zip_path) as z:
        for n in sorted(x for x in z.namelist() if re.search(r"point_clouds/.*\.(csv|txt|ply)$", x)):
            with z.open(n) as f:
                d = pd.read_csv(f, engine="c")
            cols = {c.lower(): c for c in d.columns}
            xyz = d[[cols[k] for k in ("x", "y", "z")]].to_numpy(np.float32) * 1000.0
            rec = finish(gm.cloud_record(xyz, np.full(len(xyz), 3, np.uint8), np.zeros(len(xyz), np.int64), has_soil=False), 1.0)
            for k in [k for k in rec if k.startswith(("share_", "plant_", "stem_of", "counts")) or k.split("_")[0] in ("stem", "leaf", "soil", "other")]:
                if k not in ("leaf_count", "leaf_lengths_mm"):
                    rec.pop(k, None)
            rec.update({"dataset": "tomatowur", "crop": "tomato", "plant": Path(n).stem, "day": -1})
            out.append(rec)
    return out


def synth_task(args):
    root, sample = args
    cloud_file = next(f["path"] for f in sample["files"] if f["path"].endswith(".ply"))
    data = Path(root, cloud_file).read_bytes()
    end = data.index(b"end_header\n") + len(b"end_header\n")
    a = np.frombuffer(data, dtype=DT, offset=end)
    xyz = np.stack([a["x"], a["y"], a["z"]], 1) * 1000.0
    group = gm.group_from_synthetic(a["c"], a["id"])
    leaf_ids = np.where(group == 2, a["id"], 0).astype(np.int64)
    rec = finish(gm.cloud_record(xyz.astype(np.float32), group, leaf_ids), 1.0)
    rec["hash"] = hashlib.sha256(data[end:]).hexdigest()
    truth = json.loads(Path(root, sample["json"]).read_text(encoding="utf-8"))["ground_truth"]
    rec.update({"dataset": "synthetic", "crop": sample["crop"], "variant": sample["variant"], "scenario": sample["scenario"],
                "scanner": sample["scanner"], "seed": sample["seed"], "split": sample["split"], "sim_day": sample["day"],
                "day": truth["days_since_emergence"] + 1, "id": sample["id"]})
    return rec


def git_head():
    try:
        return subprocess.run(["git", "-c", "safe.directory=*", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=Path(__file__).resolve().parent, timeout=20).stdout.strip() or None
    except Exception:
        return None


def load_real(args, cache_dir):
    cache = cache_dir / "cache_real_v2.json"
    if cache.exists() and not args.force_real:
        return json.loads(cache.read_text(encoding="utf-8")), True
    print("Pheno4D...", file=sys.stderr, flush=True)
    with Pool(args.workers) as pool:
        recs = pool.map(real_task, pheno4d_tasks(args.pheno4d), chunksize=1)
    print("TomatoWUR...", file=sys.stderr, flush=True)
    recs += tomatowur_records(args.tomatowur)
    cache.write_text(json.dumps(recs), encoding="utf-8")
    return recs, False


def load_synth(args, manifest, cache_dir):
    cache = cache_dir / f"synth_v2_{manifest['config_sha256'][:12]}_{manifest['sample_count']}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    print("synthetic...", file=sys.stderr, flush=True)
    samples = [(args.synthetic, s) for s in manifest["samples"] if s["crop"] in ("tomato", "maize")]
    with Pool(args.workers) as pool:
        recs = pool.map(synth_task, samples, chunksize=16)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(recs), encoding="utf-8")
    return recs


# ------------------------------------------------------------------ tables

def med(s):
    s = s.dropna()
    return float(s.median()) if len(s) else None


def group_row(g, label, extra=None):
    ll = [v for L in g.leaf_lengths_mm for v in L]
    row = {"group": label, "clouds": int(len(g)), "points_median": med(g.points), "nvox_median": med(g.nvox),
           "nvox_p10": float(g.nvox.quantile(.1)), "share_below_4096_vox": float((g.nvox < gm.N_POINTS).mean()),
           "nn_spacing_mm_median": med(g.nn_mm), "nn_spacing_norm_median": med(g.nn_norm), "height_mm_median": med(g.height_mm),
           "leaf_instances_median": med(g.leaf_count), "leaf_length_mm_median": float(np.median(ll)) if ll else None}
    for k in ("share_soil", "stem_of_stemleaf", "plant_leaf_share", "plant_stem_share") + tuple(SIG_KEYS):
        row[k + "_median"] = med(g[k]) if k in g else None
    if "hash" in g:
        row["duplicate_rate"] = gm.duplicate_rate(g.hash)
        row["unique_clouds"] = int(g.hash.nunique())
    row.update(extra or {})
    return row


def build(df, profiles, scanner_profile):
    """All per-profile outputs. `profiles`: list of profile names; scanner_profile: scanner id -> profile name."""
    df = df.copy()
    df["profile"] = df.scanner.map(scanner_profile) if "scanner" in df else None
    real = df[df.dataset == "pheno4d"]
    syn = df[df.dataset == "synthetic"]
    wur = df[df.dataset == "tomatowur"]
    checks, tables, shares, windows = [], [], [], []
    for crop in ("tomato", "maize"):
        r = real[real.crop == crop]
        if r.empty:
            continue
        rmax = int(r.day.max())
        tables.append({"crop": crop, "profile": "real", "rows": [group_row(r, f"Pheno4D {crop}")] +
                       ([group_row(wur, "TomatoWUR (label-free metrics only)")] if crop == "tomato" and len(wur) else [])})
        for prof in profiles:
            s = syn[(syn.crop == crop) & (syn.profile == prof)]
            if s.empty:
                continue
            checks.append(gm.evaluate_checks(r, s, crop, prof, real_max_day=rmax))
            win = s[s.day.between(1, rmax)]
            rows = [group_row(s, "all days"), group_row(win, f"matched window days 1-{rmax}")] if len(win) else [group_row(s, "all days")]
            for v, sv in s.groupby("variant"):
                rows.append(group_row(sv, f"variant {v}, all days"))
                wv = sv[sv.day.between(1, rmax)]
                if len(wv):
                    rows.append(group_row(wv, f"variant {v}, matched window"))
            tables.append({"crop": crop, "profile": prof, "rows": rows})
            for v, sv in s.groupby("variant"):
                for dd, sd in sv.groupby("day"):
                    shares.append({"crop": crop, "profile": prof, "variant": v, "day": int(dd), "clouds": int(len(sd)),
                                   "plant_leaf_share_median": med(sd.plant_leaf_share), "plant_stem_share_median": med(sd.plant_stem_share),
                                   "share_soil_median": med(sd.share_soil), "stem_of_stemleaf_median": med(sd.stem_of_stemleaf)})
            windows += gm.stage_window_table(r, s, crop, prof, rmax)
    for crop in ("tomato", "maize"):
        for d, g in real[real.crop == crop].groupby("day"):
            shares.append({"crop": crop, "profile": "pheno4d", "variant": "real", "day": int(d), "clouds": int(len(g)),
                           "plant_leaf_share_median": med(g.plant_leaf_share), "plant_stem_share_median": med(g.plant_stem_share),
                           "share_soil_median": med(g.share_soil), "stem_of_stemleaf_median": med(g.stem_of_stemleaf)})
    dup = []
    for crop in ("tomato", "maize"):
        for prof in profiles:
            s = syn[(syn.crop == crop) & (syn.profile == prof)]
            if len(s):
                dup.append({"crop": crop, "profile": prof, "clouds": int(len(s)), "unique": int(s.hash.nunique()),
                            "duplicate_rate": gm.duplicate_rate(s.hash),
                            "duplicate_rate_by_variant": {v: gm.duplicate_rate(g.hash) for v, g in s.groupby("variant")},
                            "duplicate_rate_by_scenario": {v: gm.duplicate_rate(g.hash) for v, g in s.groupby("scenario")}})
    return {"checks": checks, "tables": tables, "class_shares_per_variant_day": shares, "stage_windows": windows, "duplicates": dup}


# ------------------------------------------------------------------ figures

def figures(df, built, scanner_profile, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    df = df.copy()
    df["profile"] = df.scanner.map(scanner_profile) if "scanner" in df else None
    profs = sorted(df[df.dataset == "synthetic"].profile.dropna().unique())
    names = []

    def save(n):
        plt.tight_layout()
        plt.savefig(out / n, dpi=110)
        plt.close()
        names.append(n)

    fig, ax = plt.subplots(1, 2, figsize=(14, 4.6))
    for k, crop in enumerate(("tomato", "maize")):
        data, labels = [], []
        r = df[(df.dataset == "pheno4d") & (df.crop == crop)]
        data.append(r.nvox.to_numpy()); labels.append("Pheno4D")
        if crop == "tomato":
            data.append(df[df.dataset == "tomatowur"].nvox.to_numpy()); labels.append("TomatoWUR")
        for p in profs:
            data.append(df[(df.dataset == "synthetic") & (df.crop == crop) & (df.profile == p)].nvox.to_numpy()); labels.append(p)
        ax[k].boxplot(data, orientation="horizontal", tick_labels=labels, showfliers=False)
        ax[k].axvline(gm.N_POINTS, color="r", ls="--", label="4096 input points")
        ax[k].set_xscale("log"); ax[k].set_title(f"{crop}: occupied voxels at 0.012 normalised"); ax[k].legend()
    save("v2_occupancy.png")
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.4))
    for k, (key, title) in enumerate((("stem_r50", "stem radial median"), ("leaf_z50", "leaf height median"), ("soil_r50", "soil radial median"))):
        for j, crop in enumerate(("tomato", "maize")):
            r = df[(df.dataset == "pheno4d") & (df.crop == crop)]
            rmax = int(r.day.max())
            vals = [med(r[key])] + [med(df[(df.dataset == "synthetic") & (df.crop == crop) & (df.profile == p) & df.day.between(1, rmax)][key]) for p in profs]
            ax[k].bar(np.arange(len(vals)) + j * (len(vals) + 1), [v or 0 for v in vals],
                      tick_label=["real"] + [p[:6] for p in profs], color=["k"] + ["tab:green", "tab:blue", "tab:orange"][:len(profs)])
        ax[k].set_title(title + " (normalised, tomato | maize, matched window)")
    save("v2_signature.png")
    fig, ax = plt.subplots(1, len(profs), figsize=(7 * len(profs), 4.4), squeeze=False)
    s = pd.DataFrame(built["class_shares_per_variant_day"])
    for k, p in enumerate(profs):
        a = ax[0][k]
        for v, c in zip("FBS", ("tab:blue", "tab:orange", "tab:red")):
            q = s[(s.crop == "tomato") & (s.profile == p) & (s.variant == v) & (s.day <= 40)].sort_values("day")
            a.plot(q.day, q.plant_leaf_share_median, marker="o", color=c, label=f"synthetic {v}")
        q = s[(s.crop == "tomato") & (s.variant == "real")].sort_values("day")
        a.plot(q.day, q.plant_leaf_share_median, "k-s", label="Pheno4D")
        a.axhline(0.10, color="gray", ls=":", label="D2 minimum 0.10")
        a.set_title(f"tomato leaf share of plant points, {p}"); a.set_xlabel("day since emergence + 1"); a.legend()
    save("v2_leaf_share_variants.png")
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.4))
    w = pd.DataFrame(built["stage_windows"])
    for k, crop in enumerate(("tomato", "maize")):
        q = w[(w.crop == crop) & (w.variant == "all") & (w.trait == "height_mm")]
        for j, p in enumerate(profs):
            for i, (_, row) in enumerate(q[q.profile == p].iterrows()):
                b = row.synthetic_p10_p50_p90
                x = i + 0.15 * j - 0.1
                ax[k].plot([x, x], [b[0], b[2]], color=["tab:green", "tab:blue", "tab:orange"][j], lw=4, label=p if i == 0 else None)
                ax[k].plot(x, b[1], "wo", ms=4)
                if j == 0 and row.real_p10_p50_p90:
                    rb = row.real_p10_p50_p90
                    ax[k].plot([i + 0.2, i + 0.2], [rb[0], rb[2]], color="k", lw=4, label="Pheno4D" if i == 0 else None)
                    ax[k].plot(i + 0.2, rb[1], "wo", ms=4)
        ax[k].set_yscale("log"); ax[k].set_title(f"{crop} height by stage window, p10-p50-p90 (mm)"); ax[k].legend()
        ax[k].set_xticks(range(len(q[q.profile == profs[0]]))); ax[k].set_xticklabels([f"{r.window[0]}-{r.window[1]}" for _, r in q[q.profile == profs[0]].iterrows()])
    save("v2_stage_windows.png")
    return names


# ------------------------------------------------------------------ HTML

def f(v, d=2):
    return "n/a" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:,.{d}f}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else str(v)


def render(built, summary, legacy, figs, primary, info):
    css = ("body{font:15px/1.5 system-ui,sans-serif;max-width:1250px;margin:2em auto;padding:0 1em;color:#222}table{border-collapse:collapse;font-size:12px;margin:.5em 0}"
           "td,th{border:1px solid #bbb;padding:3px 7px;text-align:right}th{background:#eee}td:first-child{text-align:left}img{max-width:100%}"
           ".note{background:#fff7e0;border-left:4px solid #e0a800;padding:.5em 1em}.pass{background:#d9f2d9}.fail{background:#f6d0d0}.na{background:#eee}code{background:#f2f2f2;padding:0 3px}")
    h = [f"<!doctype html><html lang='en'><meta charset='utf-8'><title>CropSim domain-gap report v2</title><style>{css}</style>",
         "<h1>Domain gap v2: synthetic CropSim clouds vs real point clouds</h1>",
         "<p class='note'><b>Held-out comparison.</b> Pheno4D and TomatoWUR are evaluation-only; they were used to measure this gap, never to set a CropSim, plant or scanner parameter. "
         f"Each measurement is logged in <code>holdout_looks.jsonl</code>. Synthetic data are simulated virtual plants. Dataset: <b>{summary['dataset']['name']}</b> (config hash {summary['dataset']['config_sha256'][:12]}). "
         "The first-generation report (A3, profiles pooled) is kept at <a href='index_a3_legacy.html'>index_a3_legacy.html</a> and its numbers are in the comparison table below.</p>"]
    h.append("<h2>1. D1 to D5 pass/fail</h2><p>One row per check, separately for each scanner profile. The Pheno4D-matched profile "
             f"(<code>{primary}</code>) decides; other profiles are shown so the mixed reporting of A3 cannot hide a failure. Thresholds are the [D] values of the improvement plan, section 2. D1 unit test (petiole/rachis classes) and D4 training-curve check are generator/training-side and are not assessed here.</p>")
    for c in built["checks"]:
        h.append(f"<h3>{c['crop']} / {c['profile']}{' (matched profile)' if c['profile'] == primary else ''}: matched window days {c['window_days'][0]}-{c['window_days'][1]}, "
                 f"{c['real_clouds']} real and {c['synthetic_clouds']} synthetic clouds</h3><table><tr><th>D</th><th>check</th><th>value</th><th>rule</th><th>status</th></tr>")
        for k in ("D1", "D2", "D3", "D4", "D5"):
            for it in c["checks"][k]:
                st = it["status"]
                extra = ""
                if it.get("offending_variant_days"):
                    extra = " (below: " + ", ".join(sorted({f"{o['variant']}" for o in it["offending_variant_days"]})) + ")"
                h.append(f"<tr><td>{k}</td><td style='text-align:left'>{it['name']}{extra}</td><td>{f(it['value'], 4)}</td><td>{' '.join(map(str, it['rule'])) if isinstance(it['rule'], list) else it['rule']}</td>"
                         f"<td class='{ {'pass': 'pass', 'fail': 'fail'}.get(st, 'na') }'>{st}</td></tr>")
        h.append("</table>")
    cols = [("group", "group"), ("clouds", "clouds"), ("points_median", "points"), ("nvox_median", "voxels (0.012)"), ("nvox_p10", "vox p10"),
            ("share_below_4096_vox", "share <4096 vox"), ("nn_spacing_mm_median", "NN mm"), ("nn_spacing_norm_median", "NN norm"), ("height_mm_median", "height mm"),
            ("leaf_instances_median", "leaf inst."), ("leaf_length_mm_median", "leaf len mm"), ("share_soil_median", "soil share"),
            ("stem_of_stemleaf_median", "stem/(stem+leaf)"), ("plant_leaf_share_median", "leaf share of plant"), ("stem_r50_median", "stem r50"),
            ("leaf_z50_median", "leaf z50"), ("soil_r50_median", "soil r50"), ("duplicate_rate", "dup. rate")]
    h.append("<h2>2. Per-profile tables (profiles never pooled)</h2><p>Normalised signature columns (r = radial, z = height; 1 unit = 1.2 plant heights) are medians over clouds of the per-cloud class median.</p>")
    for t in built["tables"]:
        h.append(f"<h3>{t['crop']} / {t['profile']}</h3><table><tr>" + "".join(f"<th>{n}</th>" for _, n in cols) + "</tr>")
        for r in t["rows"]:
            h.append("<tr>" + "".join(f"<td>{f(r.get(k), 3 if k.endswith(('share', 'norm_median', 'rate', 'r50_median', 'z50_median')) or 'share' in k else 1)}</td>" if k != "group" else f"<td>{r[k]}</td>" for k, _ in cols) + "</tr>")
        h.append("</table>")
    h.append("<h2>3. Normalised voxel occupancy</h2><img src='v2_occupancy.png'><h2>4. Per-class geometric signatures</h2><img src='v2_signature.png'>")
    h.append("<h2>5. Per-variant class shares</h2><img src='v2_leaf_share_variants.png'><p>Per-variant, per-day tables are in <code>gap_summary.json</code> key <code>class_shares_per_variant_day</code>.</p>")
    h.append("<table><tr><th>crop</th><th>profile</th><th>variant</th><th>min over days: leaf share of plant points</th><th>days below 0.10</th></tr>")
    sh = pd.DataFrame(built["class_shares_per_variant_day"])
    for (crop, prof, v), g in sh[sh.variant != "real"].groupby(["crop", "profile", "variant"]):
        gm_ = g[g.day <= (21 if crop == "tomato" else 13)]
        bad = int((gm_.plant_leaf_share_median <= 0.10).sum())
        h.append(f"<tr><td>{crop}</td><td>{prof}</td><td>{v}</td><td class='{'fail' if bad else 'pass'}'>{f(gm_.plant_leaf_share_median.min() if len(gm_) else None, 4)}</td><td>{bad} of {len(gm_)} matched days</td></tr>")
    h.append("</table><h2>6. Duplicate-cloud rate</h2><table><tr><th>crop</th><th>profile</th><th>clouds</th><th>unique</th><th>duplicate rate</th><th>by variant</th><th>by scenario</th></tr>")
    for d in built["duplicates"]:
        h.append(f"<tr><td>{d['crop']}</td><td>{d['profile']}</td><td>{d['clouds']}</td><td>{d['unique']}</td><td>{f(d['duplicate_rate'], 4)}</td>"
                 f"<td>{', '.join(f'{k} {v:.3f}' for k, v in d['duplicate_rate_by_variant'].items())}</td><td>{', '.join(f'{k} {v:.3f}' for k, v in d['duplicate_rate_by_scenario'].items())}</td></tr>")
    h.append("</table><h2>7. Stage-window trait distributions (D8)</h2><img src='v2_stage_windows.png'><p>Coverage = fraction of the real central-80 % interval covered by the synthetic central-80 % interval. Full table (all traits, variants, profiles) in <code>gap_summary.json</code> key <code>stage_windows</code>; rows below are variant 'all'.</p>")
    h.append("<table><tr><th>crop</th><th>profile</th><th>window</th><th>trait</th><th>synthetic p10/p50/p90</th><th>real p10/p50/p90</th><th>coverage</th></tr>")
    tri = lambda b: "n/a" if not b else " / ".join(f(x, 2) for x in b)
    for w in built["stage_windows"]:
        if w["variant"] == "all":
            h.append(f"<tr><td>{w['crop']}</td><td>{w['profile']}</td><td>{w['window'][0]}-{w['window'][1] if w['window'][1] < 999 else 'end'}</td><td>{w['trait']}</td><td>{tri(w['synthetic_p10_p50_p90'])}</td><td>{tri(w['real_p10_p50_p90'])}</td><td>{f(w['coverage_of_real_central80'], 2)}</td></tr>")
    h.append("</table>")
    if legacy:
        h.append("<h2>8. Comparison with the first-generation A3 report (v1 numbers kept)</h2><p>The A3 table pooled nothing across datasets but gave one headline point-count ratio and did not report voxel occupancy, duplicates, class shares or signatures. Old per-(dataset, crop, scanner) medians:</p>"
                 "<table><tr><th>dataset</th><th>crop</th><th>scanner</th><th>clouds</th><th>points median</th><th>NN spacing mm</th><th>height mm</th><th>leaf inst.</th><th>leaf len mm</th><th>soil fraction</th></tr>")
        for r in legacy["table"]:
            h.append("<tr>" + "".join(f"<td>{f(r[k], 2) if isinstance(r[k], float) else r[k]}</td>" for k in ("dataset", "crop", "scanner", "clouds", "points_median", "nn_spacing_median_mm", "height_median_mm", "leaf_instances_median", "leaf_length_median_mm", "soil_fraction")) + "</tr>")
        h.append("</table>")
        h.append(f"<p>Old matched window (days 12-21, TLS only): tomato height [real, synthetic] {legacy['matched_tomato']['height_mm']}, leaf instances {legacy['matched_tomato']['leaf_instances']}, leaf length {legacy['matched_tomato']['leaf_length_mm']}. "
                 "Differences to section 2: v2 reports the window days 1-21 (real range), voxel-level density and profiles separately.</p>")
    h.append("<h2>Caveats</h2><ul><li>Day alignment is an assumption (see header). Leaf-instance granularity differs for tomato (leaflets vs whole leaves).</li>"
             "<li>TomatoWUR clouds carry no labels and no soil; only label-free metrics (voxel occupancy, NN spacing, height) are computed for it. The pole check of D5 needs scene metadata and is not assessed.</li>"
             "<li>Synthetic class groups: stem = classes 1, 16, 17; leaf = 2, 11 (petiole and rachis are still leaf-labelled in v1).</li></ul>"
             f"<p>Generated by <code>tools/dataset/domain_gap.py</code> at commit {summary['code_commit']}. Machine-readable: <a href='gap_summary.json'>gap_summary.json</a>.</p></html>")
    return "".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", required=True)
    ap.add_argument("--pheno4d", required=True)
    ap.add_argument("--tomatowur", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache-dir", default=None)
    ap.add_argument("--workers", type=int, default=40)
    ap.add_argument("--data-info")
    ap.add_argument("--legacy-summary", default=None, help="old A3 gap_summary.json to embed for comparison")
    ap.add_argument("--force-real", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.cache_dir or "C:/cropsim_work/a54")
    cache_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((Path(args.synthetic) / "manifest.json").read_text(encoding="utf-8"))
    scanner_profile = {s["id"]: s["profile"] for s in manifest["config"]["scanners"]}
    real, cached = load_real(args, cache_dir)
    syn = load_synth(args, manifest, cache_dir)
    df = pd.DataFrame(real + syn)
    profiles = sorted(set(scanner_profile.values()), key=lambda p: (p != PRIMARY_PROFILE, p))
    built = build(df, profiles, scanner_profile)
    figs = figures(df, built, scanner_profile, out)
    legacy = None
    if args.legacy_summary and Path(args.legacy_summary).exists():
        legacy = json.loads(Path(args.legacy_summary).read_text(encoding="utf-8"))
    summary = {"schema": "gap_summary_v2", "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
               "code_commit": git_head(),
               "dataset": {"name": manifest["name"], "config_sha256": manifest["config_sha256"], "sample_count": manifest["sample_count"],
                           "path": str(args.synthetic)},
               "primary_profile": PRIMARY_PROFILE, "scanner_profile": scanner_profile, "thresholds": gm.THRESHOLDS,
               "day_alignment": "synthetic day = days_since_emergence + 1; Pheno4D 0305 (tomato) / 0313 (maize) = day 1 (assumption, not a fit)",
               "summary_by_check": {f"{c['crop']}/{c['profile']}": {k: c["checks"][k + "_status"] for k in ("D1", "D2", "D3", "D4", "D5")} for c in built["checks"]},
               "legacy_a3": legacy, **built}
    (out / "gap_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    info = json.loads(Path(args.data_info).read_text(encoding="utf-8")) if args.data_info else []
    (out / "index.html").write_text(render(built, summary, legacy, figs, PRIMARY_PROFILE, info), encoding="utf-8")
    look = {"date": summary["generated"], "dataset": summary["dataset"]["name"], "dataset_config_sha256": manifest["config_sha256"],
            "samples": manifest["sample_count"], "code_commit": summary["code_commit"], "real_data": ["Pheno4D", "TomatoWUR"],
            "real_statistics_recomputed": not cached, "metrics": ["voxel_occupancy", "class_shares", "class_signatures", "duplicate_rate", "stage_windows", "D1-D5 checks"],
            "purpose": "evaluation only; no real statistic is used to set generation parameters",
            "results": summary["summary_by_check"]}
    with open(out / "holdout_looks.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(look) + "\n")
    print(f"report written to {out / 'index.html'}")


if __name__ == "__main__":
    main()
