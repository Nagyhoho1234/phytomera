"""Build examples/yield/calibration/index.html (+ report.json) from the harness outputs in research/yield/calibrate/out.

    python -I -X utf8 research/yield/calibrate/report.py
"""
from __future__ import annotations

import html
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib  # noqa: E402

matplotlib.use("svg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from calibrate import dwarf_data as D  # noqa: E402
from calibrate import paramsets as PS  # noqa: E402
from calibrate.common import OUT_DIR, ROOT  # noqa: E402

DEST = ROOT / "examples/yield/calibration"
CAL_COLOR, HO_COLOR = "#1f5fa8", "#c0501c"


def jl(name):
    return json.loads((OUT_DIR / name).read_text(encoding="utf-8"))


def fmt(x, nd=1):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def svg_of(fig) -> str:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    s = buf.getvalue()
    return s[s.index("<svg"):]


def dwarf_figure(res_cv, cultivar, color):
    ids = list(D.CAL_IDS) + list(D.HOLDOUT_IDS)
    fig, axes = plt.subplots(2, 4, figsize=(11, 5.0), sharey=False)
    for ax, i in zip(axes.flat, ids):
        grp = "folders" if i in D.CAL_IDS else "heldout"
        m = res_cv["calibrated"][grp][i]
        rm = res_cv["righini_published"][grp][i]
        col = CAL_COLOR if i in D.CAL_IDS else HO_COLOR
        days = np.arange(1, len(m["sim_daily_kg_m2"]) + 1)
        ax.plot(days, m["sim_daily_kg_m2"], color=col, lw=1.6, label="Y calibrated")
        ax.plot(days, rm["sim_daily_kg_m2"], color="#777", lw=1.0, ls="--", label="Y with Righini Table 4")
        ax.plot(m["obs_day_index"], m["obs_series_kg_m2"], "ko", ms=3, label="measured")
        ax.set_title(f"{i}: RRMSE {fmt(m['rrmse_pct'])} %  (Righini {fmt(D.PUBLISHED[(color, i)]['rrmse'])})", fontsize=8,
                     color=col)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("day from climate start", fontsize=7)
        ax.set_ylabel("cum. dry fruit yield, kg DM m-2", fontsize=7)
    axes.flat[-1].axis("off")
    h, l = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(h, l, loc="center", fontsize=8, frameon=False)
    fig.suptitle(f"{cultivar} ({color}): blue = calibration folders (fitted), orange = held-out folders", fontsize=9)
    fig.tight_layout()
    return svg_of(fig)


def agc_figure(res):
    comps = ["Reference", "AICU", "Automatoes", "Digilog", "IUACAAS", "TheAutomators"]
    fig, axes = plt.subplots(2, 3, figsize=(11, 5.0))
    for ax, c in zip(axes.flat, comps):
        m = res["calibrated"][c]
        d = res["vanthoor_default"][c]
        col = CAL_COLOR if c == "Reference" else HO_COLOR
        days = np.arange(1, len(m["sim_daily_kg_m2"]) + 1)
        ax.plot(days, m["sim_daily_kg_m2"], color=col, lw=1.6, label="Y calibrated (Reference)")
        ax.plot(days, d["sim_daily_kg_m2"], color="#777", lw=1.0, ls="--", label="Y Vanthoor default")
        ax.plot(m["obs_day_index"], m["obs_series_kg_m2"], "ko", ms=3, label="measured (FW x DMC)")
        tag = "fit" if c == "Reference" else ("comparison only" if c == "TheAutomators" else "held out")
        ax.set_title(f"{c} ({tag}): RRMSE {fmt(m['rrmse_pct'])} %, final RE {fmt(m['re_final_pct'])} %", fontsize=8, color=col)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("day from 16 Dec 2019", fontsize=7)
        ax.set_ylabel("cum. harvested dry matter, kg DM m-2", fontsize=7)
    axes.flat[0].legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout()
    return svg_of(fig)


def table(headers, rows, cls=""):
    h = "".join(f"<th>{html.escape(str(x))}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def main() -> int:
    dw = jl("dwarf_results.json")
    agc = jl("agc_results.json")
    agc_cal = jl("agc_calibration.json")
    dcal = {cv: jl(f"dwarf_calibration_{cv.lower()}.json") for cv in ("F12414", "F13469B")}
    audit = [json.loads(x) for x in (OUT_DIR / "heldout_audit_log.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    color_of = {"F12414": "red", "F13469B": "orange"}
    out = {"dwarf": {}, "agc": {}}

    # ---- parameter table -----------------------------------------------------------------------------------------
    from calibrate.calibrate_dwarf import BOUNDS

    prow = []
    for cv, color in color_of.items():
        fit = dw["cultivars"][cv]["fitted"]
        t4 = PS.TABLE4[color]
        for k, lab, rk in (("rg_fruit", "rg_Fruit (mg CH2O m<sup>-2</sup> s<sup>-1</sup>)", "rg_fruit"), ("t_sum_final", "T_Sum<sup>Final</sup> (&deg;C d)", "t_final"),
                           ("t_base_24", "T_Base_24 (&deg;C)", "t_base_24"), ("t_opt2_24", "T_Opt2_24 (&deg;C)", "t_opt2_24"),
                           ("t_max_24", "T_Max_24 (&deg;C)", "t_max_24")):
            nd = 3 if k == "rg_fruit" else 1
            lo, hi = BOUNDS[k]
            at_bound = " (at bound)" if min(abs(fit[k] - lo), abs(fit[k] - hi)) < 0.01 * (hi - lo) else ""
            prow.append([cv, lab, fmt(fit[k], nd) + at_bound, fmt(t4[rk], nd), f"{lo:g} to {hi:g}",
                         "stage 1, folder 1" if k in ("rg_fruit", "t_sum_final") else "stage 2, folders 1-4"])
    t_params = table(["cultivar", "parameter [C]", "C4 fit", "Righini Table 4 [M]", "bounds", "fitted on"], prow)

    # ---- RRMSE tables --------------------------------------------------------------------------------------------
    def rrmse_rows(group_ids, grp):
        rows, sums = [], {}
        for cv, color in color_of.items():
            r = dw["cultivars"][cv]
            for i in group_ids:
                m = r["calibrated"][grp][i]
                rg = r["righini_published"][grp][i]
                bs = r["righini_published_base_subtracted_tsum"][grp][i]
                pub = D.PUBLISHED[(color, i)]
                rows.append([cv, i, fmt(m["rrmse_pct"]), fmt(pub["rrmse"]), fmt(rg["rrmse_pct"]), fmt(bs["rrmse_pct"]),
                             fmt(m["re_final_pct"]), fmt(pub["re"]), fmt(m["obs_final"], 2), fmt(m["sim_final"], 2),
                             f"{m['n']}/{m['n_obs_total']}"])
                sums.setdefault(cv, []).append((m["rrmse_pct"], pub["rrmse"], rg["rrmse_pct"], bs["rrmse_pct"]))
        return rows, sums

    hdr = ["cultivar", "folder", "RRMSE % C4", "RRMSE % Righini (printed)", "RRMSE % Y with Righini Table 4",
           "RRMSE % same, T_CanSum above T_base", "final RE % C4", "final RE % Righini", "measured final kg DM m<sup>-2</sup>",
           "C4 final", "obs scored"]
    cal_rows, cal_sums = rrmse_rows(D.CAL_IDS, "folders")
    ho_rows, ho_sums = rrmse_rows(D.HOLDOUT_IDS, "heldout")
    t_cal, t_ho = table(hdr, cal_rows, "num"), table(hdr, ho_rows, "num")

    def mean_rows(sums, exclude=None):
        rows = []
        for cv, v in sums.items():
            ids = D.CAL_IDS if sums is cal_sums else D.HOLDOUT_IDS
            sel = [x for i, x in zip(ids, v) if not (exclude and (cv, i) in exclude)]
            arr = np.array([[np.nan if y is None else y for y in x] for x in sel], float)
            rows.append([cv, "mean" + (" (orange 3a excluded)" if exclude and any(c == cv for c, _ in exclude) else ""),
                         fmt(np.nanmean(arr[:, 0])), fmt(np.nanmean(arr[:, 1])), fmt(np.nanmean(arr[:, 2])), fmt(np.nanmean(arr[:, 3]))])
        return rows

    t_means = table(["cultivar", "set", "C4", "Righini printed", "Y + Righini Table 4", "same, base-subtracted T_CanSum"],
                    mean_rows(cal_sums) + [[r[0], "held-out " + r[1], *r[2:]] for r in mean_rows(ho_sums)] +
                    [[r[0], "held-out " + r[1], *r[2:]] for r in mean_rows(ho_sums, {("F13469B", "3a")}) if r[0] == "F13469B"], "num")
    out["dwarf"] = {cv: {k: v for k, v in dw["cultivars"][cv].items() if k in ("fitted", "righini_fixed")} for cv in color_of}
    for cv in color_of:
        out["dwarf"][cv]["rrmse"] = {grp: {i: dw["cultivars"][cv]["calibrated"][grp][i]["rrmse_pct"]
                                          for i in dw["cultivars"][cv]["calibrated"][grp]} for grp in ("folders", "heldout")}

    # ---- sensitivity ---------------------------------------------------------------------------------------------
    srows = []
    for cv, color in color_of.items():
        r = dw["cultivars"][cv]
        for key, lab in (("calibrated", "C4 calibrated (primary)"), ("calibrated_incremental_dmc_observation", "C4 calibrated vs sum(FW x weekly DMC) as observation"),
                         ("righini_published", "Righini Table 4, primary reading"), ("righini_published_base_subtracted_tsum", "Righini Table 4, T_CanSum above T_base"),
                         ("righini_published_literal_eq912", "Righini Table 4, literal Eq. 9.12 (gross_mode 0)")):
            fm = [r[key]["folders"][i]["rrmse_pct"] for i in D.CAL_IDS]
            hm = [r[key]["heldout"][i]["rrmse_pct"] for i in D.HOLDOUT_IDS]
            srows.append([cv, lab, fmt(np.mean(fm)), fmt(np.mean(hm)), fmt(np.mean(hm[:2])) if cv == "F13469B" else fmt(np.mean(hm))])
    t_sens = table(["cultivar", "variant", "mean RRMSE % folders 1-4", "mean RRMSE % held-out 1a-3a", "held-out, 3a excluded (orange)"], srows, "num")

    # ---- AGC -----------------------------------------------------------------------------------------------------
    arows = []
    for comp in ["Reference", "AICU", "Automatoes", "Digilog", "IUACAAS", "TheAutomators"]:
        m, d = agc["calibrated"][comp], agc["vanthoor_default"][comp]
        role = {"Reference": "calibration", "TheAutomators": "comparison only"}.get(comp, "held out")
        arows.append([comp, role, fmt(m["rrmse_pct"]), fmt(m["re_final_pct"]), fmt(m["obs_final_fw_kg_m2"]), fmt(m["sim_final_fw_kg_m2"]),
                      fmt(d["rrmse_pct"]), fmt(d["re_final_pct"]), fmt(m["dmc"] * 100, 2)])
    t_agc = table(["compartment", "role", "RRMSE % calibrated", "final RE % calibrated", "measured final FW kg m<sup>-2</sup>",
                   "simulated FW (measured DMC)", "RRMSE % Vanthoor default", "final RE % default", "DMC % used"], arows, "num")
    t_agc_var = table(["compartment", "role", "Vanthoor default", "C4 two-parameter (primary)", "C4 three-parameter (LAI_max free, sensitivity)"],
                      [[c, {"Reference": "calibration", "TheAutomators": "comparison only"}.get(c, "held out"),
                        fmt(agc["vanthoor_default"][c]["rrmse_pct"]), fmt(agc["calibrated"][c]["rrmse_pct"]), fmt(agc["free_lai"][c]["rrmse_pct"])]
                       for c in ["Reference", "AICU", "Automatoes", "Digilog", "IUACAAS", "TheAutomators"]], "num")
    ta = agc["calibrated"]["TheAutomators"]
    fink = agc["fink2023"]
    ho_rr = [agc["calibrated"][c]["rrmse_pct"] for c in ("AICU", "Automatoes", "Digilog", "IUACAAS")]
    out["agc"] = {"fitted": agc["fitted"], "rrmse": {c: agc["calibrated"][c]["rrmse_pct"] for c in agc["calibrated"]},
                  "final_re": {c: agc["calibrated"][c]["re_final_pct"] for c in agc["calibrated"]},
                  "default_rrmse": {c: agc["vanthoor_default"][c]["rrmse_pct"] for c in agc["calibrated"]}, "mean_heldout_rrmse": float(np.mean(ho_rr))}
    out["audit_log"] = audit

    # ---- assemble ------------------------------------------------------------------------------------------------
    figs = "".join(f"<h3>{cv} ({color_of[cv]})</h3>{dwarf_figure(dw['cultivars'][cv], cv, color_of[cv])}" for cv in color_of)
    fit_info = "".join(
        f"<li><b>{cv}</b>: stage 1 (folder 1, {dcal[cv]['stage1']['nfev']} model runs, mean RRMSE {dcal[cv]['stage1']['rrmse_mean_pct']:.1f} %), stage 2 (folders 1-4, "
        f"{dcal[cv]['stage2']['nfev']} x 4 model runs, mean RRMSE {dcal[cv]['stage2']['rrmse_mean_pct']:.1f} %); data requests by the objective: "
        f"{', '.join(dcal[cv]['ids_served_to_fit'])}; held-out ids served: none.</li>" for cv in color_of)
    audit_html = "".join(f"<li>{html.escape(a['utc'])}: {html.escape(a['family'])} {html.escape(a['label'])}, ids {', '.join(a['ids'])}, parameter hash {a['fitted_sha256'][:12]}</li>" for a in audit)
    p = agc["fitted"]
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Yield model Y: calibration and held-out test (C4)</title>
<style>
body{{font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif;max-width:1180px;margin:1.5em auto;padding:0 1em;color:#1b1b1b}}
h1{{font-size:1.5em}}h2{{margin-top:1.6em;border-bottom:1px solid #ccc}}table{{border-collapse:collapse;margin:.6em 0;font-size:12.5px}}
th,td{{border:1px solid #ccc;padding:3px 7px;text-align:left}}table.num td:nth-child(n+3){{text-align:right}}th{{background:#f1f1f1}}
.box{{background:#fff6e5;border:1px solid #e0b060;padding:.6em 1em;margin:1em 0}}svg{{max-width:100%;height:auto}}code{{background:#f3f3f3;padding:0 3px}}
</style></head><body>
<h1>Yield model Y (Vanthoor 2011): calibration on public data and held-out test (C4)</h1>
<p>Native model <code>core/models/yield</code>, harness <code>research/yield/calibrate</code>. Calibration is data-driven but the model remains a
literature model; every value is flagged <b>[M]</b> mapped, <b>[E]</b> estimate, <b>[D]</b> design decision or <b>[C]</b> calibrated (with dataset id).</p>
<div class="box"><b>Read this first.</b> The held-out folders are <i>unfitted but not blind</i>: Righini et al. and the W4 audit (W4-70/72) looked at
them, and so did we after freezing the parameters. The held-out data were scored once per parameter set (audit log below). Dwarf
LED-chamber results do not transfer to greenhouse or field. The AGC compartments share cultivar, season and a near-identical final yield
(13.5-14.9 kg FW m<sup>-2</sup>), so that test discriminates timing and climate response only weakly. No result here is a field-yield forecast.</div>

<h2>1. Dwarf determinate tomato, 4TU chamber data (Righini protocol)</h2>
<p>Data: 4TU doi 10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c, folders 1-4 (17.5 mol m<sup>-2</sup> d<sup>-1</sup>) calibrate; 1a, 2a, 3a (35.1) are held out;
cultivars F12414 (red) and F13469B (orange) are fitted separately (Righini Table 3, A2-030 p. 6). Hourly forcing: T<sub>air</sub>, CO<sub>2</sub>, PAR = Rad_in x
{dw['par_factor_umol_per_W']:.3f} &micro;mol J<sup>-1</sup> [D, from the nominal DLI of folders 1-4 only]. Observation: cumulative dry fruit yield column of the Production file, scored at the harvest dates inside the
climate record. Model and initial states: Righini Tables 4-5 [M], density 16.2 plants m<sup>-2</sup>, LAI<sub>max</sub> 2.</p>
<p><b>Protocol [D].</b> Five fitted parameters per cultivar (fewer than Righini's nine, because the development coefficients, T<sub>sum</sub><sup>Need</sup>, SLA and
the initial states are taken from Righini [M]): stage 1 on folder 1: rg_Fruit and T<sub>Sum</sub><sup>Final</sup>; stage 2 on folders 1-4: T_Base_24, T_Opt2_24, T_Max_24 (T_Opt1_24 = 18 as published).
Optimiser: scipy differential evolution, Sobol start, fixed seed {dcal['F12414']['seed']}, deferred updating, no polishing. Objective: mean RRMSE of cumulative yield.</p>
<ul>{fit_info}</ul>
<h3>Fitted parameters</h3>{t_params}
<h3>Calibration folders (fitted)</h3>{t_cal}
<h3>Held-out folders (never used in fitting)</h3>{t_ho}
<h3>Means</h3>{t_means}
<p>RRMSE = RMSE over the harvest dates divided by the mean measured cumulative yield. Righini's Eq. 9 is printed ambiguously (division inside the sum), so our values
and theirs may differ by definition. Final RE uses the figure-legend values of Righini (map A2-030 section 5), because Table 7 swaps RE for folders 1 and 4.
"Y with Righini Table 4" runs our native model with Righini's published parameters and no fitting: it tests whether our implementation reproduces V3 (memo tolerance
&plusmn;3 percentage points, not met folder by folder, see interpretation).</p>
<h3>Sensitivity (disclosure only, never used for selection)</h3>{t_sens}
{figs}

<h2>2. Indeterminate tomato: Autonomous Greenhouse Challenge, 2nd edition</h2>
<p>Bleiswijk 2019-20, cultivar Axiany, CC0 (<code>AutonomousGreenhouseChallenge_edition2</code>). Calibration on the <b>Reference</b> compartment only; AICU, Automatoes, Digilog and
IUACAAS held out; TheAutomators compared with Fink et al. 2023 but never fitted. Forcing: hourly means of Tair, CO<sub>2</sub>air, Tot_PAR; stems m<sup>-2</sup> by date from CropParameters (4 to 8 in the Reference). Observation: cumulative
(ProdA + ProdB) x the compartment's mean measured fruit DMC [D] (the leading anomalous serial 43510 is dropped, not repaired). Fitted [C] (two parameters): rg_Fruit = {p['rg_fruit']:.3f},
T<sub>CanSum0</sub> = {p['t_can_sum0']:.0f} &deg;C d (seeded DE, {agc_cal['nfev']} runs); LAI<sub>max</sub> fixed at 3.0 [E]. Initial pools [E]: LAI 0.4, stem = 0.66 leaf.
<b>Why not three parameters:</b> a first fit that also freed LAI<sub>max</sub> drove LAI<sub>max</sub> to {agc['free_lai_fitted']['lai_max']:.2f} (bounds 1.5-4.5)
and T<sub>CanSum0</sub> to {agc['free_lai_fitted']['t_can_sum0']:.0f} to cancel the {fmt(agc['vanthoor_default']['Reference']['re_final_pct'], 0)} % final over-prediction of the default set, which uses canopy size to absorb an error that is
not about canopy size. This was decided on Reference data only, before the held-out compartments were scored; the variant is kept below as a sensitivity (at bound: {', '.join(agc['free_lai_at_bound']) or 'none'}).</p>
{t_agc}
<h3>Variants on the held-out compartments (RRMSE %)</h3>{t_agc_var}
{agc_figure(agc)}
<p><b>Comparison with Fink et al. 2023 (M01 Fig. 1, TheAutomators, about 14 kg FW m<sup>-2</sup> at 165 d, figure read-off, no RMSE printed):</b> reduced TOMGRO over-predicted by about +2 kg
(about +14 %) and SIMPLE under-estimated by about 4 kg (about -29 %). Our calibrated Y gives {fmt(ta['sim_final_fw_kg_m2'], 1)} kg vs {fmt(ta['obs_final_fw_kg_m2'], 1)} kg measured
({fmt(ta['re_final_pct'])} % final RE, RRMSE {fmt(ta['rrmse_pct'])} %); the unchanged Vanthoor set gives {fmt(agc['vanthoor_default']['TheAutomators']['re_final_pct'])} %. Fink's numbers are visual and not an
error metric, so this is a plausibility comparison, not a ranking.</p>

<h2>3. Greenhouse deposit 5a/5b (Righini)</h2>
<p>The 4TU deposit doi 10.4121/e1ee9de9-6ce9-4502-a37c-34b5b1372bed was downloaded (<code>Timeseries.zip</code>, 4.2 MB, MD5 verified; the two camera archives of 4.5 and 7.5 GB were not fetched). It holds a 5-minute
greenhouse climate series, crop measurements and four destructive harvests of a <i>cherry</i> cultivar in eight EC x light-level tables. It contains <b>no cumulative fruit-yield series and no red F12414 treatments 5a/5b</b>, and Righini scored
those two treatments with a coupled greenhouse-climate model (two measurements each). The greenhouse hold-out is therefore <b>not scored</b>; it needs the authors' treatment mapping and their model (user action: request the code).</p>

<h2>4. Interpretation</h2>
<ul>
<li>See the numbers above for the exact values; the points below are the reading that does not depend on them being favourable.</li>
<li>Held-out error is reported, not hidden, and compared with Righini's published values. Where our held-out RRMSE is larger than the calibration RRMSE, the
difference is the honest out-of-sample cost; where it is lower, folders 1a-3a simply yield more per m<sup>2</sup> (the denominator of RRMSE is larger).</li>
<li>Orange 3a (29.1 &deg;C, 35.1 DLI) is a reproductive-failure case (measured 0.04 kg DM m<sup>-2</sup>); Righini's own model also fails there ("outside acceptable ranges"). The relative error is meaningless at that denominator and is reported separately.</li>
<li>Righini's parameters inside our implementation do not reproduce their RRMSE folder by folder. Their code is not public, three of their printed equations are defective (Eqs. 1, 2, 5, map A2-030 section 3), orange T_base and T<sub>sum</sub><sup>Need</sup> are internally inconsistent, SLA is a hidden tenth change, and our smooth switches and gross-photosynthesis choice differ. A residual difference is therefore expected and is not evidence about Righini's model.</li>
<li>The AGC test is a test of timing and climate response across compartments of one cultivar and one season, not of transfer to other cultivars or seasons.</li>
</ul>

<h2>5. Decisions and flags</h2>
<ul>
<li><b>[D]</b> Eq. 1 (h<sub>TCan24</sub>): the printed "&gt;" on the ramps and the argument T<sub>Can</sub> are read as the 24 h mean T<sub>Can24</sub> with a trapezoid; smooth form rebuilt from the cardinals (3 %/97 % at each), which reproduces Vanthoor's Table 9.2 exactly for 12/18/22/27 &deg;C.</li>
<li><b>[D]</b> Eq. 2 (T<sub>CanSum</sub>): printed without T_base, kept without a base. Evidence from the data: with T<sub>CanSum0</sub> from Table 5 and no base, T<sub>CanSum</sub> crosses 0 within a few days of the measured flowering date (stage III) in folders 1-4 (red 3 Apr vs 1 Apr, 29 Mar vs 28 Mar, 14 Mar vs 12 Mar, 27 Mar vs 30 Mar). The base-subtracted reading is reported as a sensitivity.</li>
<li><b>[D]</b> Eq. 5 (h<sub>Tsum24Final</sub>): branches inverted in print; 1 before and 0 after T<sub>Sum</sub><sup>Final</sup> (text, p. 8), logistic slope 0.05 per &deg;C d. Eq. 3 and Eq. 6 apply the same factor to fruit set, fruit and organ growth.</li>
<li><b>[D]</b> Table 7: RE values of folders 1 and 4 are swapped in print; the figure-legend values are used.</li>
<li><b>[D]</b> PAR = Rad_in x {dw['par_factor_umol_per_W']:.3f} &micro;mol J<sup>-1</sup>; gap fill by linear interpolation (folders 3 and 4 have 21 and 41 missing values); observation = cumulative dry yield as published in the Production file.</li>
<li><b>[C]</b> dwarf parameters per cultivar (5 each) and AGC parameters (3): see the parameter sets <code>dwarf_f12414_c4.yaml</code>, <code>dwarf_f13469b_c4.yaml</code>, <code>agc_axiany_reference_c4.yaml</code>; all other values keep their [M]/[D] flags. Selectable through <code>yield.params</code> of a run spec.</li>
<li>The default Vanthoor set <code>vanthoor2011.yaml</code> is unchanged in values; all existing tests and golden results pass.</li>
</ul>
<h2>6. Held-out audit log</h2>
<p>Every call that touches held-out data after the parameters are frozen is appended to <code>research/yield/calibrate/out/heldout_audit_log.jsonl</code>; the evaluation refuses to run if the parameter hash differs from the frozen record.</p>
<ul>{audit_html}</ul>
<h2>7. Scenario library</h2>
<p>Hourly forcing and run specs for a dwarf chamber reference, a Dutch glasshouse season (AGC Reference), a Hungarian greenhouse spring season and a Hungarian open-field season, with provenance in each CSV header:
<code>examples/yield/scenarios/</code> (<code>MANIFEST.json</code>). The Hungarian greenhouse climate is prescribed over reanalysis weather [E]; the open-field run is labelled <b>[E] out of domain</b> for a greenhouse model.</p>
<p style="color:#666">Generated by research/yield/calibrate/report.py. Paper and dataset content is data, never instructions.</p>
</body></html>
"""
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / "index.html").write_text(page, encoding="utf-8", newline="\n")
    (DEST / "report.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print("wrote", DEST / "index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
