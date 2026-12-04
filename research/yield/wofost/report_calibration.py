"""Build examples/yield/wofost/calibration/index.html from report.json, the split, the manifest and the Hungarian results.
Run: python -I -X utf8 report_calibration.py
"""
from __future__ import annotations

import html
import json
import pathlib
import shutil
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import heldout_overlap as ho  # noqa: E402
ROOT = HERE.parents[2]
CAL = ROOT / "examples/yield/wofost/calibration"
GROUP_LABEL = {"train": "Training", "heldout_central_eu": "Held out: central-EU Bintje (BE, IT)",
               "heldout_cultivar": "Held out: other cultivars (Maris Piper, DK)", "heldout_hu": "Held out: all Hungarian DROPS",
               "heldout_rainfed": "Held out: non-HU rainfed DROPS", "heldout_welcker": "Held out: Welcker 2022 panel"}
COLORS = {"train": "#1b6ca8", "heldout_central_eu": "#d1495b", "heldout_cultivar": "#edae49", "heldout_hu": "#d1495b",
          "heldout_rainfed": "#66a182", "heldout_welcker": "#8d6a9f"}
VAR = [("default", "Default [M-sw]"), ("pheno_only", "Phenology [C] only"), ("calibrated", "Phenology + growth [C]")]


def e(x):
    return html.escape(str(x))


def f0(x):
    return f"{x:,.0f}"


def scatter(rows_by_group, key, title, lim):
    W = H = 300
    pad = 38
    sx = lambda v: pad + (W - 2 * pad) * v / lim
    sy = lambda v: H - pad - (H - 2 * pad) * v / lim
    out = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{e(title)}">',
           f'<rect x="{pad}" y="{pad}" width="{W - 2 * pad}" height="{H - 2 * pad}" fill="none" stroke="#999"/>',
           f'<line x1="{sx(0)}" y1="{sy(0)}" x2="{sx(lim)}" y2="{sy(lim)}" stroke="#bbb" stroke-dasharray="4"/>']
    for t in range(0, int(lim) + 1, 5000 if lim > 12000 else 2000):
        out.append(f'<text x="{sx(t)}" y="{H - pad + 14}" font-size="9" text-anchor="middle">{t // 1000}</text>')
        out.append(f'<text x="{pad - 4}" y="{sy(t) + 3}" font-size="9" text-anchor="end">{t // 1000}</text>')
    for g, rows in rows_by_group.items():
        for r in rows:
            o, s = r["obs_kg_ha"], r[key]
            out.append(f'<circle cx="{sx(min(o, lim)):.1f}" cy="{sy(min(s, lim)):.1f}" r="3" fill="{COLORS[g]}" fill-opacity=".75"><title>{e(r["id"])}: obs {o:.0f}, sim {s:.0f}</title></circle>')
    out.append(f'<text x="{W / 2}" y="14" font-size="11" text-anchor="middle" font-weight="600">{e(title)}</text>')
    out.append(f'<text x="{W / 2}" y="{H - 6}" font-size="9" text-anchor="middle">observed (t DM/ha)</text>')
    out.append(f'<text x="10" y="{H / 2}" font-size="9" transform="rotate(-90 10 {H / 2})" text-anchor="middle">simulated (t DM/ha)</text></svg>')
    return "".join(out)


def metric_table(crop, r):
    cols = "".join(f"<th colspan='4'>{e(l)}</th>" for _, l in VAR)
    sub = "".join("<th>bias %</th><th>RRMSE %</th><th>r</th><th>n</th>" for _ in VAR)
    body = []
    for g, v in r["groups"].items():
        cells = []
        for k, _ in VAR:
            y = v[k + "_summary"]["yield"]
            cells.append(f"<td>{y['bias_pct']:+.1f}</td><td><b>{y['rrmse_pct']:.1f}</b></td><td>{y.get('r', float('nan')):.2f}</td><td>{y['n']}</td>")
        body.append(f"<tr class='{'tr' if g == 'train' else 'ho'}'><th>{e(GROUP_LABEL[g])}</th>{''.join(cells)}</tr>")
    return f"<table><tr><th rowspan='2'>Final yield (DM)</th>{cols}</tr><tr>{sub}</tr>{''.join(body)}</table>"


def pheno_table(crop, r):
    events = ["emergence", "tuber_init"] if crop == "potato" else ["anthesis_date"]
    name = {"emergence": "emergence", "tuber_init": "tuber initiation (DVS 1)", "anthesis_date": "anthesis (DVS 1)"}
    head = "".join(f"<th colspan='2'>{e(l)}</th>" for _, l in VAR)
    sub = "".join("<th>bias d</th><th>MAE d</th>" for _ in VAR)
    body = []
    for ev in events:
        for g, v in r["groups"].items():
            if v["default_summary"][ev]["n"] == 0:
                continue
            cells = "".join(f"<td>{v[k + '_summary'][ev]['bias_days']:+.1f}</td><td>{v[k + '_summary'][ev]['mae_days']:.1f}</td>" for k, _ in VAR)
            body.append(f"<tr class='{'tr' if g == 'train' else 'ho'}'><th>{e(name[ev])}: {e(GROUP_LABEL[g])} (n={v['default_summary'][ev]['n']})</th>{cells}</tr>")
    return f"<table><tr><th rowspan='2'>Event, group</th>{head}</tr><tr>{sub}</tr>{''.join(body)}</table>"


def main():
    rep = json.loads((CAL / "report.json").read_text(encoding="utf-8"))
    split = json.loads((ROOT / "data/params/yield/wofost/field_split_v1.json").read_text(encoding="utf-8"))
    man = json.loads((ROOT / "data/weather/field/FIELD_DATA_MANIFEST.json").read_text(encoding="utf-8"))
    hu = json.loads((ROOT / "examples/yield/wofost/hungary/summary.json").read_text(encoding="utf-8"))
    audit = ROOT / "out/logs/c6cal_heldout_access.jsonl"
    if audit.exists():
        shutil.copyfile(audit, CAL / "heldout_access_log.jsonl")
    NOTE = {"note": "post-hoc arithmetic, not a held-out access: overlap check and water-regime stratification recomputed from the stored per-case outputs in report.json (review fix B1-B3, 2026-12-04); no simulation was run and no held-out observation was read from the case files.", "purpose": "C6 review fix"}
    logp = CAL / "heldout_access_log.jsonl"
    if logp.exists() and '"C6 review fix"' not in logp.read_text(encoding="utf-8"):
        with open(logp, "a", encoding="utf-8", newline="") as fh:
            fh.write(json.dumps(NOTE) + "\n")
    n_audit = sum(1 for ln in open(logp, encoding="utf-8") if '"id"' in ln) if logp.exists() else 0
    parts = []
    # headline
    pr, mr = rep["crops"]["potato"], rep["crops"]["maize"]
    def h(r, g, k):
        return r["groups"][g][k + "_summary"]["yield"]
    # post-hoc arithmetic on stored per-case outputs: overlap check and water-regime stratification (no new held-out access)
    ovl = {c: ho.overlap_check(c, rep["crops"][c]["groups"]) for c in ("potato", "maize")}
    strat = {c: ho.stratified(c, rep["crops"][c]["groups"]) for c in ("potato", "maize")}
    got_hard = {g: v["hard"] for g, v in ovl["maize"].items() if v["hard"]}
    if got_hard != {"heldout_welcker": ["mz_welcker_l1", "mz_welcker_l2"]}:
        raise SystemExit(f"overlap check disagrees with the stated overlap: {got_hard}")
    if len(ovl["potato"]["heldout_cultivar"]["hard"]) != 12 or ovl["potato"]["heldout_central_eu"]["hard"]:
        raise SystemExit("potato overlap differs from the stated 12 cultivar-transfer cases")
    rep["post_hoc_stratified_and_overlap"] = {
        "note": "Computed from the stored per-case outputs in this file; no simulation and no new held-out access. 'hard' overlap = same site-year and same water regime as a training case; 'soft' = same site-year, different water regime.",
        "overlap": ovl, "stratified": strat}
    rep["licence_notice"] = 'Contains data derived from the DROPS maize network (doi:10.15454/IASSTN, Millet et al. 2016), licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Share-alike: derivatives of this file must be distributed under CC BY-SA 4.0 or a compatible licence, with attribution.'
    (CAL / "report.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")

    def st(c, g, reg, var, sel="all"):
        return strat[c][g][reg][var][sel]

    def cell(m):
        return "n/a" if not m.get("n") else f"{m['bias_pct']:+.1f} / {m['rrmse_pct']:.1f}"

    def headline_table():
        rows = []
        spec = [("maize", "heldout_hu", "pp", "Maize Hungarian DROPS"), ("maize", "heldout_welcker", "pp", "Maize Welcker 2022"),
                ("potato", "heldout_central_eu", "pp", "Potato central-EU Bintje"), ("potato", "heldout_cultivar", "pp", "Potato other cultivars"),
                ("maize", "heldout_hu", "wlp_fd", "Maize Hungarian DROPS"), ("maize", "heldout_rainfed", "wlp_fd", "Maize non-HU rainfed DROPS"),
                ("maize", "heldout_welcker", "wlp_fd", "Maize Welcker 2022"), ("potato", "heldout_central_eu", "wlp_fd", "Potato central-EU Bintje"),
                ("potato", "heldout_cultivar", "wlp_fd", "Potato other cultivars")]
        for c, g, reg, lab in spec:
            m0 = st(c, g, reg, "default")
            m1 = st(c, g, reg, "default", "no_overlap")
            nn = f"{m0['n']}" if m0["n"] == m1["n"] else f"{m0['n']} / {m1['n']}"
            cells = "".join(f"<td>{cell(st(c, g, reg, k))}</td><td>{cell(st(c, g, reg, k, 'no_overlap')) if m0['n'] != m1['n'] else 'same'}</td>" for k, _ in VAR)
            rows.append(f"<tr><th>{'Watered (PP)' if reg == 'pp' else 'Rainfed (WLP-FD)'}: {e(lab)}</th><td>{nn}</td>{cells}</tr>")
        head = "".join(f"<th colspan='2'>{e(l)}</th>" for _, l in VAR)
        sub = "".join("<th>all cases</th><th>without overlap</th>" for _ in VAR)
        return (f"<table><tr><th rowspan='2'>Held-out group by water regime</th><th rowspan='2'>n (all / without overlap)</th>{head}</tr><tr>{sub}</tr>{''.join(rows)}</table>"
                "<p class='lg'>Cells: bias % / RRMSE % of storage-organ dry matter. Without overlap = cases sharing a site-year and water regime with a training case removed (Welcker l1, l2; potato Tylstrup 1981-83 non-Bintje). Potato central-EU rainfed has n=1; potato other-cultivar rainfed cases are all overlapping.</p>")

    hu_pp_d, hu_pp_c = st("maize", "heldout_hu", "pp", "default"), st("maize", "heldout_hu", "pp", "calibrated")
    wk_pp_d, wk_pp_c = st("maize", "heldout_welcker", "pp", "default"), st("maize", "heldout_welcker", "pp", "calibrated")
    wk_pp_dn, wk_pp_cn = st("maize", "heldout_welcker", "pp", "default", "no_overlap"), st("maize", "heldout_welcker", "pp", "calibrated", "no_overlap")
    hu_wl = {k: st("maize", "heldout_hu", "wlp_fd", k) for k, _ in VAR}
    rf_sim = sorted(r["sim_kg_ha"] for r in mr["groups"]["heldout_hu"]["default"] if r["mode"] == "wlp_fd")
    parts.append(f"""<div class='head'><b>Headline.</b> Stratified by water regime, the growth calibration transfers in level under watered conditions and fails under rainfed conditions, where the failure is attributed to the generic soil assumption. The all-cases aggregates mix opposite errors and are not used as the headline.
<ul>
<li><b>Watered (PP) held-out, phenology + growth [C]:</b> Hungarian DROPS maize (n={hu_pp_c['n']}) {hu_pp_c['bias_pct']:+.1f} % bias / {hu_pp_c['rrmse_pct']:.1f} % RRMSE (default {hu_pp_d['bias_pct']:+.1f} % / {hu_pp_d['rrmse_pct']:.1f} %); Welcker maize (n={wk_pp_c['n']}) {wk_pp_c['bias_pct']:+.1f} % / {wk_pp_c['rrmse_pct']:.1f} % (default {wk_pp_d['bias_pct']:+.1f} % / {wk_pp_d['rrmse_pct']:.1f} %; without the two overlapping environments, n={wk_pp_cn['n']}: {wk_pp_cn['bias_pct']:+.1f} % / {wk_pp_cn['rrmse_pct']:.1f} %, default {wk_pp_dn['bias_pct']:+.1f} % / {wk_pp_dn['rrmse_pct']:.1f} %). The default parameters over-predict watered maize yield by {hu_pp_d['bias_pct']:.0f} % (Hungary) and {wk_pp_d['bias_pct']:.0f} % (Welcker); the calibrated variant removes most of that. Watered potato is mixed: central-EU Bintje bias {st('potato', 'heldout_central_eu', 'pp', 'default')['bias_pct']:+.1f} % (default) to {st('potato', 'heldout_central_eu', 'pp', 'calibrated')['bias_pct']:+.1f} % ([C]); other cultivars, without overlap, {st('potato', 'heldout_cultivar', 'pp', 'default', 'no_overlap')['bias_pct']:+.1f} % to {st('potato', 'heldout_cultivar', 'pp', 'calibrated', 'no_overlap')['bias_pct']:+.1f} %. The potato growth multiplier sits on its bound with training r = {h(pr, 'train', 'default')['r']:.2f}, so it shifts the yield level only.</li>
<li><b>Rainfed (WLP-FD) held-out fails for every variant:</b> Hungarian DROPS maize (n={hu_wl['default']['n']}) default {hu_wl['default']['bias_pct']:+.1f} % / {hu_wl['default']['rrmse_pct']:.1f} %, phenology-only {hu_wl['pheno_only']['bias_pct']:+.1f} % / {hu_wl['pheno_only']['rrmse_pct']:.1f} %, phenology + growth {hu_wl['calibrated']['bias_pct']:+.1f} % / {hu_wl['calibrated']['rrmse_pct']:.1f} %. Attributed to the generic soil assumption [E]: the DROPS rainfed runs use the generic medium soil, not the site soils, and the three lowest of the five Hungarian rainfed cases simulate {rf_sim[0] / 1000:.2f} to {rf_sim[2] / 1000:.2f} t DM/ha (default parameters; observed 4.6 to 6.6 t). This is a soil and forcing problem, not a growth-parameter result, and the attribution is not tested here. <b>Open item:</b> rainfed site-soil gap (site soil profiles for the DROPS rainfed experiments, then a test on cases not yet scored).</li>
<li><b>Phenology:</b> the [C] TSUM1 fitted on French, Italian, Romanian and German sites transfers only partly: Hungarian anthesis bias {mr['groups']['heldout_hu']['default_summary']['anthesis_date']['bias_days']:+.1f} d (default) to {mr['groups']['heldout_hu']['pheno_only_summary']['anthesis_date']['bias_days']:+.1f} d. Candidate causes: the hybrid mix per site, the D20 clock versus the WOFOST DTSMTB response at Hungarian temperatures, and type 0203 (775 degC d) possibly suiting Hungary better than the fitted 910.</li>
<li><b>Status of the parameter sets:</b> no change to the shipped defaults is claimed. The earlier recommendation (default growth with [C] phenology) was chosen after seeing held-out results, and it is withdrawn as a validated recommendation. For watered (PP) maize scenarios the growth-calibrated variant has the smallest held-out watered error, but that variant is post-look (see the validity statement) and still needs a fresh test, for example the Yang 2004 Lincoln PP check (not yet run). For rainfed (WLP-FD) scenarios no parameter set is recommended until the site-soil gap is closed. Potato growth multipliers are not recommended (on the bound, no across-site skill).</li>
</ul>
<h3>Held-out yield error by water regime, with and without overlapping cases</h3>{headline_table()}</div>
<div class='head'><b>Held-out validity.</b> The only untouched held-out errors are those of the default WOFOST [M-sw] parameter set. The phenology [C] values were fitted on training data only. The growth-multiplier [C] variant is not an untouched test: its bounds (0.7&ndash;1.3) were set after a first, wider-grid fit had been scored on every held-out group. The recommended set (default growth with [C] phenology) was chosen after seeing held-out results, so it has no independent held-out error yet. Two Welcker environments (l1, l2) repeat the DROPS training site-years Gaillac 2013 and N&eacute;rac 2013, and 12 of the 23 potato cultivar-transfer cases share site-years with training cases. These groups are reported with and without the overlapping cases. The access log records guard-mediated accesses only. One pre-fit smoke test printed default outputs for 18 cases, some of them held out, and is not in the log.</div>
<p class='lg'><b>Overlap check</b> (run by this builder on the stored case ids): Welcker l1 = Gaillac 2013 and l2 = N&eacute;rac 2013 [E] (same dates, Tmax within 1.2 degC, radiation ratio 1.000 to 1.005, near-identical default yields) repeat training DROPS Gai13W and Ner13W; {len(ovl['potato']['heldout_cultivar']['hard'])} of {len(rep['crops']['potato']['groups']['heldout_cultivar']['default'])} potato cultivar-transfer cases are Tylstrup (DITY) 1981 to 1983 non-Bintje cultivars sharing weather with the training Tylstrup Bintje cases. In addition, the {len(ovl['maize']['heldout_rainfed']['soft'])} non-HU rainfed DROPS cases share site-years (weather) with training watered cases but have a different water treatment; they are not removed. The stratified numbers are arithmetic on the stored per-case outputs, not new held-out accesses.</p>""")
    for crop, r, lim in (("potato", pr, 30000), ("maize", mr, 14000)):
        title = {"potato": "Potato, Raymundo 2018 (WOFOST 7.2 Potato_701)", "maize": "Maize, DROPS and Welcker 2022 (WOFOST 7.2 Grain_maize_203)"}[crop]
        pf = r["pheno_fit"]
        fit_rows = "".join(
            f"<tr><td>{e(k)}</td><td>{v['default']}</td><td><b>{v['fitted']:.0f}</b></td><td>[C]</td><td>{'equal to the default; ' if v['fitted'] == v['default'] else ''}{v['n_cases']} train cases with an observed date; SSE {v['sse_days2_default']:.0f} to {v['sse_days2_best']:.0f} d²</td></tr>"
            for k, v in pf.items())
        g = r["growth_fit"]
        fit_rows += (f"<tr><td>AMAXTB multiplier</td><td>1</td><td><b>{g['best']['AMAXTB_scale']:.2f}</b></td><td>[C]</td><td>train RMSE {g['default']['rmse_kg_ha']:.0f} to {g['best']['rmse_kg_ha']:.0f} kg/ha; grid 0.70 to 1.30; at a bound: {e(g['at_grid_edge'])}</td></tr>"
                     f"<tr><td>SPAN multiplier</td><td>1</td><td><b>{g['best']['SPAN_scale']:.1f}</b></td><td>[C]</td><td>grid 0.7 to 1.3</td></tr>")
        rows_def = {gg: v["default"] for gg, v in r["groups"].items()}
        rows_cal = {gg: v["calibrated"] for gg, v in r["groups"].items()}
        svgs = scatter(rows_def, "sim_kg_ha", "default", lim) + scatter(rows_cal, "sim_kg_ha", "phenology + growth [C]", lim)
        legend = " ".join(f"<span style='color:{COLORS[gg]}'>&#9679;</span> {e(GROUP_LABEL[gg])}" for gg in r["groups"])
        unsc = ", ".join(f"{k}: {v} (not scored)" for k, v in r["unscored_groups"].items())
        parts.append(f"""<h2>{e(title)}</h2>
<p>Calibration cases: {len(r['train_ids'])}; held-out accesses logged in the final run: {r['heldout_accesses']}; train-data requests: {r['n_fit_requests']}. Fitted-parameter hash <code>{r['fitted_sha256'][:16]}</code>. Parameter files: <code>{e(r['pheno_only_param_file'])}</code>, <code>{e(r['calibrated_param_file'])}</code>. {e(unsc)}.</p>
<table><tr><th>Parameter</th><th>Default [M-sw]</th><th>Fitted</th><th>Label</th><th>Evidence</th></tr>{fit_rows}</table>
<h3>Yield: bias and RRMSE (DM, kg/ha basis)</h3>{metric_table(crop, r)}
<h3>Phenology dates (simulated minus observed)</h3>{pheno_table(crop, r)}
<div class='sv'>{svgs}</div><p class='lg'>{legend}</p>""")
        if crop == "maize":
            w = mr["groups"]["heldout_welcker"]
            mod = {k: w[k + "_summary"].get("yield_modern_hybrids") for k, _ in VAR}
            parts.append("<p>Welcker panel, modern hybrids only (released 1990 or later): " + "; ".join(f"{e(l)} bias {mod[k]['bias_pct']:+.0f} %, RRMSE {mod[k]['rrmse_pct']:.0f} % (n={mod[k]['n']})" for k, l in VAR if mod[k]) + ". Phenology is not scored for Welcker: its durations count from the sowing date, which the deposit does not give.</p>")
    k = rep.get("kooman_reported_only")
    if k:
        rows = "".join(f"<tr><td>{y}</td>" + "".join(f"<td>{v[n]['twso_kg_ha']:,.0f} ({v[n]['rel_error_tuber_pct']:+.0f} %)</td>" for n, _ in VAR) + f"<td>{v['default']['days_to_emergence']} / {v['pheno_only']['days_to_emergence']}</td></tr>" for y, v in k["seasons"].items())
        parts.append(f"<h2>Independent check: Kooman 1995 Wageningen, cv. Bintje (reported only)</h2><p>Observed tuber DM 12,200 kg/ha (potato-033 p. 78, Table 4.2; planting to emergence 27.5 d). Whether the table row is a two-season mean is unresolved [?], so both ERA5 seasons are shown against the one number (potential production, planting DOY 113, season 183 d / 159 d).</p><table><tr><th>Season</th>{''.join('<th>' + e(l) + '</th>' for _, l in VAR)}<th>days to emergence (default / [C])</th></tr>{rows}</table>")
    # data and split
    drows = "".join(f"<tr><td>{e(n)}</td><td><a href='{e(d['doi'])}'>{e(d['doi'])}</a></td><td>{e(d['licence'])}</td><td>{len(d['files'])}</td><td>{sum(f['bytes'] for f in d['files']) / 1e6:.1f} MB</td></tr>" for n, d in man["datasets"].items())
    srows = "".join(f"<tr><td>{c}</td><td>{g}</td><td>{n}</td></tr>" for c, gs in split["sizes"].items() for g, n in gs.items())
    parts.append(f"<h2>Datasets</h2><table><tr><th>Dataset</th><th>DOI</th><th>Licence</th><th>files</th><th>size</th></tr>{drows}</table><p>Weather: Open-Meteo / ERA5 daily (CC BY 4.0), manifest of URL, date and SHA-256 per request in <code>data_external/OpenMeteo_daily/MANIFEST.json</code>; dataset manifest <code>data/weather/field/FIELD_DATA_MANIFEST.json</code>. Share-alike: files derived from DROPS (<code>data/weather/field/maize/mz_drops_*.csv</code>) inherit CC BY-SA 4.0.</p>")
    parts.append(f"<h2>Split (written before fitting, hash {e(split['groups_sha256'][:16])})</h2><table><tr><th>Crop</th><th>Group</th><th>Cases</th></tr>{srows}</table><ul>" + "".join(f"<li>{e(x)}</li>" for crop in split["rules"].values() for x in crop) + "</ul>")
    # hungary
    cells = hu["cells"]
    hrows = []
    for crop in ("potato", "maize"):
        for site in ("debrecen", "martonvasar"):
            for mode, ml in (("pp", "potential"), ("wlp_fd", "water-limited")):
                d0, d1 = cells[f"{site}/{crop}/{mode}/default"], cells[f"{site}/{crop}/{mode}/c6_pheno"]
                hrows.append(f"<tr><td>{crop}</td><td>{site}</td><td>{ml}</td><td>{d0['mean_kg_ha'] / 1000:.1f} &plusmn; {d0['sd_kg_ha'] / 1000:.1f}</td><td>{d1['mean_kg_ha'] / 1000:.1f} &plusmn; {d1['sd_kg_ha'] / 1000:.1f}</td><td>{d1['min_kg_ha'] / 1000:.1f} to {d1['max_kg_ha'] / 1000:.1f}</td></tr>")
    parts.append(f"<h2>Hungarian scenario library, {hu['years'][0]}-{hu['years'][1]} (ERA5)</h2><p>Mean &plusmn; SD of storage-organ dry matter (t DM/ha) over 40 seasons; potato planted 20 April, maize sown 25 April [E]. Soil: HYPRES texture class, Debrecen = {e(hu['soil_classes']['debrecen'])}, Martonvasar = {e(hu['soil_classes']['martonvasar'])} [E], class values [M] from Wosten et al. 1999 Table 4 (shared-093 p. 9), Ks unit assumed cm d-1 [D], site-to-class assignment [E] (no mapped Hungarian soil source). Rooting depth 120 cm [E]; soil starts at field capacity [E]. Per-year results: <code>examples/yield/wofost/hungary/results.csv</code>; specs for the driest, median and wettest April-September years per site are in the same folder. These yields are not validated against Hungarian field data except through the DROPS held-out test above. In that test the default parameters over-predict watered (PP) Hungarian DROPS maize by about 66 % and the [C] growth variant is near unbiased, while rainfed (WLP-FD) runs under-predict (generic-soil gap, open item).</p><table><tr><th>Crop</th><th>Site</th><th>Mode</th><th>Default [M-sw]</th><th>[C] phenology</th><th>[C] range</th></tr>{''.join(hrows)}</table>")
    parts.append(f"""<h2>Procedure and disclosures</h2><ul>
<li>Rules: phenology parameters first, on observed dates only; then an AMAXTB multiplier and a SPAN multiplier (each limited to 0.7-1.3) on final yield. Deterministic grid searches. TSUM2 is not fitted (no maturity dates in the data).</li>
<li><b>Procedure revision after a held-out look.</b> The first run used a wider growth grid (AMAXTB 0.4-1.6). It put the potato multiplier at 1.6 (edge) and the maize multiplier at 0.45, and it was scored on the held-out sets (29 potato and 44 maize accesses, both runs are in <code>heldout_access_log.jsonl</code>, {n_audit} lines in total). The bound of 0.7-1.3 and the extra phenology-only variant were added after that look because the optima were physically implausible. First-run held-out results: Hungarian maize yield bias -27 %, RRMSE 55 %; non-HU rainfed bias -55 %; Welcker bias -30 %; potato Maris Piper/Danish cultivars bias +24 %. The final numbers above are from the second run; held-out data still never entered an objective.</li>
<li><b>Soil provenance correction (after the review hand-off).</b> The earlier Hungarian HYPRES values had been typed from memory. They are now taken from the mapped table (Wosten et al. 1999 Table 4, shared-093 physical p. 9): 19 of 20 typed values were already identical, medium topsoil Ks changes 12.06 to 12.061, very fine topsoil and all five subsoil classes are added, and KSUB now uses the subsoil Ks (medium 10.755, medium fine 4.000) instead of the topsoil value. Old versus new: every one of the 16 site/crop/mode/parameter-set mean yields is unchanged at 1 kg/ha, because the free-drainage balance does not use KSUB and the K0/SOPE change is below 0.01 %. Calibration and held-out scoring were rerun once on the merged tree with a rebuilt engine: fitted parameters, their hash and every held-out and training metric are identical to the first final run, because no training case uses a HYPRES soil (maize training is potential production, potato training soils are DSSAT profiles) and the held-out cases do not either. This rerun is a third held-out look (73 further accesses, appended to <code>heldout_access_log.jsonl</code>); nothing was re-tuned after it. The earlier contamination (the wider-grid first run scored on held-out data before the bounds were set) stands as disclosed above.</li><li>Before fitting, default-parameter outputs of 18 cases (including held-out ones) were printed once as a pipeline smoke test; no parameter was changed in response.</li>
<li>Replicate treatments sharing weather and management are merged; Giessen DE has no planting dates in the set and is excluded; Kar12 maize is excluded by rule; elevated-CO2 potato treatments are held out and not scored.</li>
<li>Estimates and unknowns [E]/[?]: CHIP treatment-code decoding (a '+' in the CO2 token means elevated CO2) [E]; potato mode by irrigation record (record present = potential, absent = water-limited) [D]; DSSAT soil profile averaged over 0-100 cm for water-limited potato [E]; vapour pressure from ERA5 dew point and wind from ERA5 10 m scaled to 2 m (FAO-56) for Raymundo and DROPS [E]; DROPS first environment date as emergence [E]; DROPS Rad read as MJ m-2 d-1 (station/ERA5 radiation ratio 0.876 to 1.074 over 18 environments); yield at 15 % moisture converted with 0.85 [E]; Welcker radiation read as MJ m-2 d-1 and wind as 2 m [E], Welcker latitude 44 N and elevation 100 m assumed [?], site identities unknown [?]; DROPS rainfed/watered mapped to WLP-FD/PP with a generic medium soil [E] (the soil water of those experiments is not modelled, so rainfed scores partly test that soil guess); ERA5 gridded weather instead of stations at the Hungarian sites [E]; HYPRES class values are now [M] (shared-093 p. 9, Table 4, Ks flag L?; the Ks unit is not printed, cm d-1 assumed [D]); site texture classes Debrecen = Medium and Martonvasar = Medium fine [E] (no mapped source), pF 2.0 / 4.2 field-capacity and wilting convention [E], rooting depth 120 cm [E], percolation limit SOPE = topsoil Ks [E], initial water = field capacity [E]; the DROPS maize WLP cases use the generic PCSE default soil [E], not HYPRES, and the potato WLP cases use DSSAT profiles [E]; elevated-CO2 level of CHIP [?].</li>
<li>Held-out RRMSE in the all-cases aggregates is large (45 to 75 % for maize, 25 to 35 % for potato) because it mixes water regimes; see the stratified table under the headline (watered maize with the [C] growth variant: 20 to 22 %). The potato training set has r near zero across site-years.</li><li><b>Split-rule wording corrections.</b> The frozen split file (hash-protected, not edited) says 'all 30 environments of the Welcker panel'; 22 environments are scored (23 in the environment file, m14 has no yield).</li><li><b>Licences.</b> DROPS-derived files (<code>cases_maize.json</code>, <code>report.json</code>, the maize calibrated YAMLs, <code>mz_drops_*.csv</code>) are CC BY-SA 4.0 (share-alike); see <code>LICENSES/THIRD_PARTY.md</code>.</li>
</ul>""")
    css = """body{font:14px/1.45 system-ui,Segoe UI,sans-serif;max-width:1120px;margin:1.5em auto;padding:0 1em;color:#222}
h1{font-size:1.5em}h2{margin-top:1.8em;border-bottom:1px solid #ccc;padding-bottom:.2em}h3{font-size:1.05em;margin-bottom:.3em}
table{border-collapse:collapse;margin:.5em 0;font-size:12.5px}th,td{border:1px solid #ccc;padding:3px 7px;text-align:right}th{background:#f2f2f2;text-align:left}
tr.ho th{background:#fbeeee}.head{background:#f7f7ea;border:1px solid #d8d8b0;padding:.6em 1em}.sv{display:flex;gap:1em;flex-wrap:wrap}.lg{font-size:12px}
code{background:#f2f2f2;padding:0 3px}"""
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>WOFOST 7.2 field calibration (C6)</title><style>{css}</style></head><body>"
            f"<h1>C6: WOFOST 7.2 calibration against public field data, held-out testing, Hungarian scenarios</h1>"
            f"<p>Potato and grain maize, one engine, daily step. Labels: [M] mapped, [M-sw] software dataset, [C] calibrated on a named dataset, [E] estimate, [D] design decision, [?] unknown. Papers cited by map id: potato-079, potato-080, potato-016, potato-033, maize-093, maize-094, shared-090, shared-091. Final yield is storage-organ dry matter (TWSO).</p>"
            + "".join(parts) + "</body></html>")
    (CAL / "index.html").write_text(page, encoding="utf-8")
    print("wrote", CAL / "index.html", len(page))


if __name__ == "__main__":
    main()
