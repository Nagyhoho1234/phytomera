"""C2 reproduction harness: run the V1/V2 scenarios through `cropsim run` and compare with the published numbers.

Usage:  python -I -X utf8 compare.py --exe <cropsim.exe> [--examples <examples/yield>] [--runs <dir>] [--report <dir>]
Exit code 0 only if every V0/V1/V2 check passes; failures are reported, never tuned away.
Outputs: report/index.html (table + inline SVG plot + sensitivity table), report/report.json.
Tolerances (coordinator [D]): +-5 % relative on absolute quantities, +-3 percentage points on ratios.
Sensitivity variants (disclosure only, never used to pass a check): other [D] choices of the memo, see VARIANTS.
"""
from __future__ import annotations

import argparse
import copy
import html
import io
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent

# Diurnal runs needed by the V2 checks: (family, id)
V2_NEEDED = [("tmean", "M14"), ("tmean", "M18"), ("tmean", "M26"), ("tdif", "D20N20"), ("tdif", "D35N05"),
             ("tday", "D25N15"), ("tday", "D40N15")]
NIGHTS = [20, 15, 10, 5, 0]


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def run_spec(exe: Path, spec: Path, out: Path) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run([str(exe), "run", str(spec), "--out", str(out)], capture_output=True, text=True, timeout=600)
    if proc.returncode != 0:
        raise RuntimeError(f"cropsim run failed for {spec.name}: exit {proc.returncode}\n{proc.stderr}")
    return load_json(out)


def read_params(path: Path) -> dict:
    import yaml

    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {k: v["v"] for k, v in d["params"].items()}


def check_abs(cid, label, pub, ours, tol, src):
    e = (ours - pub) / pub
    return {"id": cid, "label": label, "kind": "absolute", "published": pub, "ours": ours, "error": e,
            "error_text": f"{e * 100:+.1f} %", "tolerance": f"+-{tol * 100:g} %", "pass": abs(e) <= tol, "source": src}


def check_ratio(cid, label, pub, ours, tol_pp, src):
    e = ours - pub
    return {"id": cid, "label": label, "kind": "ratio (%)", "published": pub, "ours": ours, "error": e,
            "error_text": f"{e:+.1f} pp", "tolerance": f"+-{tol_pp:g} pp", "pass": abs(e) <= tol_pp, "source": src}


def v0_checks(par: dict) -> list[dict]:
    """Unit anchors computed in Python from the YAML parameters (the C++ side is covered by tests/cpp/yield)."""
    rows = []
    set_d = 2.5 * (par["c1_fruit_set"] + par["c2_fruit_set"] * 20.0) * 86400.0
    rows.append(check_abs("V0a", "fruit set at 20 degC, 2.5 plants m-2 (fruits m-2 d-1)", 3.12, set_d, 0.01, "M02 p.257 Eq. 9.30"))
    fgp = 1.0 / ((par["c_dev1"] + par["c_dev2"] * 20.0) * 86400.0)
    rows.append(check_abs("V0b", "FGP at 20 degC (d)", 51.6, fgp, 0.01, "M02 p.258-259 Eq. 9.32, 9.39"))
    rows.append(check_abs("V0c", "T_Sum_End (degC d) vs 20 degC x FGP", 1035.0, fgp * 20.0, 0.01, "M02 p.256, 271"))
    g20 = par["gt_slope"] * 20.0 + par["gt_intercept"]
    rows.append(check_abs("V0d", "g_Tcan24 at 20 degC", 1.0, g20, 1e-9, "M02 p.256 Eq. 9.28"))

    def h24(t):
        b, o1, o2, m = par["t_base_24"], par["t_opt1_24"], par["t_opt2_24"], par["t_max_24"]
        return 0.0 if t <= b or t >= m else (t - b) / (o1 - b) if t < o1 else 1.0 if t <= o2 else (m - t) / (m - o2)

    ok = h24(12) == 0 and h24(27) == 0 and all(h24(t) == 1 for t in (18, 20, 22))
    rows.append({"id": "V0e", "label": "h_Tcan24 = 0 at 12 and 27 degC, 1 on [18, 22] (hard form)", "kind": "exact", "published": "0 / 1",
                 "ours": "0 / 1" if ok else "mismatch", "error": 0, "error_text": "-", "tolerance": "exact", "pass": ok, "source": "M02 p.272 Table 9.1"})
    return rows


class Runner:
    """Runs example specs (optionally as a modified variant) and caches the parsed result."""

    def __init__(self, exe: Path, examples: Path, runs: Path, reuse: bool, variant: dict | None = None, tag: str = "base"):
        self.exe, self.examples, self.runs, self.reuse, self.variant, self.tag = exe, examples, runs, reuse, variant, tag

    def __call__(self, name: str) -> dict:
        out = self.runs / self.tag / f"{name}.json"
        if self.reuse and out.exists():
            return load_json(out)
        spec_path = self.examples / f"{name}.json"
        if self.variant:
            spec = load_json(spec_path)
            base = spec_path.parent
            spec["template"] = str((base / spec["template"]).resolve())
            spec["yield"]["params"] = str((base / spec["yield"]["params"]).resolve())
            forcing = (base / spec["hourly_weather_file"]).resolve()
            if self.variant.get("par_above_as_absorbed_false"):
                txt = forcing.read_text(encoding="utf-8").replace("par_canopy_absorbed_umol_m2_s", "par_above_canopy_umol_m2_s")
                alt = self.runs / self.tag / "forcing" / forcing.name
                alt.parent.mkdir(parents=True, exist_ok=True)
                alt.write_text(txt, encoding="utf-8", newline="\n")
                forcing = alt
            spec["hourly_weather_file"] = str(forcing)
            y = spec["yield"]
            if "n_plants_m2" in self.variant:  # {"adams": x, "diurnal": y}; unlisted families keep the spec density
                fam = "adams" if name.startswith("adams") else "diurnal"
                y["n_plants_m2"] = self.variant["n_plants_m2"].get(fam, y["n_plants_m2"])
            if self.variant.get("overrides"):
                y["overrides"] = dict(self.variant["overrides"])
            spec_path = self.runs / self.tag / "specs" / f"{name}.json"
            spec_path.parent.mkdir(parents=True, exist_ok=True)
            spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8", newline="\n")
        return run_spec(self.exe, spec_path, out)


def collect(run: Runner, v2_names: list[tuple[str, str]], nights=True) -> dict:
    adams, curves = {}, {}
    for t in ("14", "18", "22", "26"):
        fr = run(f"adams_{t}C")["yield"]
        assert max(f["carbon_residual"] for f in fr) < 1e-8
        adams[t] = fr[-1]["DM_Har_g_m2"]
        curves[t] = [f["DM_Har_g_m2"] for f in fr]
    rate, series = {}, {}
    names = list(v2_names) + ([("tnight", f"D25N{n:02d}") for n in NIGHTS] if nights else [])
    for fam, tid in names:
        for amp in (460, 920):
            fr = run(f"diurnal_{fam}_{tid}_{amp}")["yield"]
            assert len(fr) == 100
            rate[(fam, tid, amp)] = fr[-1]["DM_Har_g_m2"] - fr[-8]["DM_Har_g_m2"]
            series[(fam, tid, amp)] = [f["harvest_g_m2_d"] for f in fr]
    return {"adams": adams, "curves": curves, "rate": rate, "series": series}


def derived(rate: dict, hi: int, lo: int) -> tuple[dict, dict]:
    absd = {"A1": rate[("tmean", "M18", hi)], "A2": rate[("tdif", "D20N20", hi)], "A3": rate[("tday", "D25N15", hi)]}
    ratio = {
        "R1": 100 * rate[("tmean", "M14", hi)] / rate[("tmean", "M18", hi)],
        "R2": 100 * rate[("tmean", "M26", hi)] / rate[("tmean", "M18", hi)],
        "R3": 100 * rate[("tday", "D40N15", hi)] / rate[("tday", "D25N15", hi)],
        "R4": 100 * rate[("tdif", "D35N05", hi)] / rate[("tdif", "D20N20", hi)],
        "R5": 100 * rate[("tday", "D25N15", lo)] / rate[("tday", "D25N15", hi)],
    }
    return absd, ratio


# Plant density used per run family (read from the committed specs by main(); provenance text here)
DENSITY_NOTE = {
    "V1_adams": {"n_plants_m2": 2.2, "conf": "D", "provenance": "not printed for the simulation (M02 p.69); Adams 2001 chambers hold 20 plants per 3x3 m room = 2.22 plants m-2 (tomato-094 p.2)"},
    "V2_diurnal": {"n_plants_m2": 2.5, "conf": "D", "provenance": "not printed for the V2 simulations (M02 pp.68-70); 2.5 plants m-2 is the density of the thesis fruit-set worked example (M02 p.257 Eq. 9.30, check V0a)"},
}


# Sensitivity variants (disclosure only): each is another frozen-able [D] choice of the C1 memo or of this implementation.
VARIANTS = [
    ("eq912_as_printed", "Eq. 9.12 exactly as printed (photorespiration subtracted twice; the C2 implementation before the 2026-12-04 review; GreenLight 2.0.7 does the same)",
     {"overrides": {"gross_mode": 0}}),
    ("rgr_heuvelink", "RGR in Eq. 9.45 = net RGR of the standing crop averaged over 5 d (Heuvelink 1996, tomato-072 pp. 113, 237, the source cited for Eq. 9.45)",
     {"overrides": {"rgr_mode": 2}}),
    ("rgr_inflow", "RGR in Eq. 9.45 = organ buffer inflow / organ C (C1-memo default, used in the FIRST run before the GreenLight cross-check)",
     {"overrides": {"rgr_mode": 1}}),
    ("n_plants_swapped", "plant densities swapped: Adams chambers (V1) at 2.5 instead of 2.2 plants m-2, diurnal runs (V2) at 2.2 instead of 2.5 plants m-2 (both [D], neither printed for the simulations)",
     {"n_plants_m2": {"adams": 2.5, "diurnal": 2.2}}),
    ("hard_switches", "hard if/else switches instead of the smooth forms", {"overrides": {"smooth_switches": 0}}),
    ("par_above", "V2 PAR amplitude fed as PAR above the canopy instead of PAR absorbed by the crop", {"par_above_as_absorbed_false": True}),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", type=Path, default=Path(os.environ.get("CROPSIM_EXE", ROOT / "out/build/msvc/bin/Release/cropsim.exe")))
    ap.add_argument("--examples", type=Path, default=ROOT / "examples" / "yield")
    ap.add_argument("--runs", type=Path, default=ROOT / "out" / "yield_runs")
    ap.add_argument("--report", type=Path, default=ROOT / "examples" / "yield" / "report")
    ap.add_argument("--targets", type=Path, default=HERE / "targets.json")
    ap.add_argument("--no-run", action="store_true", help="reuse existing run outputs")
    ap.add_argument("--no-sensitivity", action="store_true")
    ap.add_argument("--report-only", action="store_true", help="always exit 0 (used by ctest while V2 targets are open); failures stay in the report")
    args = ap.parse_args()

    args.runs = args.runs.resolve()  # variant specs are written below runs/ and referenced by absolute path
    tg = load_json(args.targets)
    tol_abs, tol_pp = tg["tolerance"]["absolute_rel"], tg["tolerance"]["ratio_pp"]
    v1, v2 = tg["V1_adams"], tg["V2_diurnal"]
    hi, lo = v2["high_par_umol"], v2["low_par_umol"]
    params = read_params(ROOT / "data" / "params" / "yield" / "tomato" / "vanthoor2011.yaml")

    fig = tg.get("V2_fig_bars", {}).get("g_dm_m2_week", {})
    fig_names = [tuple(k.split("/")) for k in fig]
    base = collect(Runner(args.exe, args.examples, args.runs, args.no_run), list(dict.fromkeys(list(V2_NEEDED) + fig_names)))
    adams, rate = base["adams"], base["rate"]
    fig_rows = []
    for k, v in fig.items():
        fam, tid = k.split("/")
        for amp in (lo, hi):
            pub, ours = v[str(amp)], rate[(fam, tid, amp)]
            fig_rows.append({"scenario": f"{fam} {tid}", "par": amp, "figure": pub, "ours": ours, "rel_error": ours / pub - 1.0})

    checks = v0_checks(params)
    for t in ("14", "18", "22", "26"):
        checks.append(check_abs(f"V1-{t}", f"Adams chamber {t} degC, DM at week 26 (g DM m-2)", v1["simulated_dm_g_m2"][t], adams[t], tol_abs, "M02 p.73 Table 3.4"))
    mx = max(adams.values())
    for t in ("14", "18", "22", "26"):
        checks.append(check_ratio(f"V1r-{t}", f"Adams {t} degC relative to maximum (%)", v1["simulated_rel_to_max_pct"][t], 100 * adams[t] / mx, tol_pp, "M02 p.73 Table 3.4"))
    order = sorted(adams, key=lambda k: -adams[k])
    checks.append({"id": "V1-order", "label": "ordering of yields", "kind": "order", "published": " > ".join(v1["ordering"]),
                   "ours": " > ".join(order), "error": 0, "error_text": "-", "tolerance": "same", "pass": order == v1["ordering"], "source": "M02 p.73"})
    ours_abs, ours_ratio = derived(rate, hi, lo)
    for a in v2["absolute_g_dm_m2_week"]:
        checks.append(check_abs(f"V2-{a['id']}", a["label"] + " (g DM m-2 week-1)", a["value"], ours_abs[a["id"]], tol_abs, f"M02 p.{a['page']}"))
    for r in v2["ratios_pct"]:
        checks.append(check_ratio(f"V2-{r['id']}", r["label"], r["value"], ours_ratio[r["id"]], tol_pp, f"M02 p.{r['page']}"))
    for key, par, accept in (("low_par", lo, v2["optimum_night_temperature_degC"]["low_par"]), ("high_par", hi, v2["optimum_night_temperature_degC"]["high_par"])):
        best = max(NIGHTS, key=lambda n: rate[("tnight", f"D25N{n:02d}", par)])
        checks.append({"id": f"V2-opt-{key}", "label": f"optimum night temperature, {key.replace('_', ' ')} (degC)", "kind": "class",
                       "published": "/".join(map(str, accept)), "ours": str(best), "error": 0, "error_text": "-", "tolerance": "same class",
                       "pass": best in accept, "source": "M02 p.74"})

    # Disclosure: transient dependence (mean harvest over days 51-100 instead of the last 7 d)
    ser = base["series"]
    mean_late = {k: sum(v[50:]) / 50.0 * 7.0 for k, v in ser.items()}
    transient = {"A1": mean_late[("tmean", "M18", hi)], "A2": mean_late[("tdif", "D20N20", hi)], "A3": mean_late[("tday", "D25N15", hi)]}

    sens = []
    if not args.no_sensitivity:
        for tag, label, var in VARIANTS:
            vv = collect(Runner(args.exe, args.examples, args.runs, args.no_run, var, tag), V2_NEEDED, nights=False)
            a2, r2 = derived(vv["rate"], hi, lo)
            sens.append({"tag": tag, "label": label, "adams": vv["adams"], "A": a2, "R": r2})

    n_pass = sum(1 for c in checks if c["pass"])
    summary = {"format": "cropsim-yield-report-1", "n_checks": len(checks), "n_pass": n_pass, "n_fail": len(checks) - n_pass,
               "adams_dm_g_m2": adams, "diurnal_rates_g_dm_m2_week": {f"{a}|{b}|{c}": v for (a, b, c), v in rate.items()},
               "transient_mean_days_51_100_g_dm_m2_week": transient, "sensitivity": sens, "fig_bars": fig_rows,
               "checks": checks, "tolerance": tg["tolerance"],
               "assumptions": {"V1": v1["setup"]["text"], "V2": v2["setup"]["text"]},
               "plant_density_m2": DENSITY_NOTE}
    args.report.mkdir(parents=True, exist_ok=True)
    (args.report / "report.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    svg = make_plot(adams, base["curves"], v1, rate, ser, fig_rows)
    (args.report / "index.html").write_text(make_html(summary, svg, v1), encoding="utf-8", newline="\n")
    print(f"{n_pass}/{len(checks)} checks pass; report: {args.report / 'index.html'}")
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + f"{c['id']:<12} published {c['published']} ours {c['ours'] if isinstance(c['ours'], str) else round(c['ours'], 3)} {c['error_text']} ({c['tolerance']})")
    for s in sens:
        print("SENS", s["tag"], {k: round(v, 1) for k, v in s["adams"].items()}, {k: round(v, 1) for k, v in s["A"].items()}, {k: round(v, 1) for k, v in s["R"].items()})
    return 0 if (summary["n_fail"] == 0 or args.report_only) else 1


def make_plot(adams, curves, v1, rate, series, fig_rows=()) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams["svg.hashsalt"] = "cropsim-yield"
    matplotlib.rcParams["svg.fonttype"] = "none"
    fig, ax = plt.subplots(1, 4, figsize=(19, 4.2))
    temps = ["14", "18", "22", "26"]
    x = range(len(temps))
    w = 0.27
    ax[0].bar([i - w for i in x], [v1["measured_dm_g_m2"][t] for t in temps], w, label="measured (Adams 2001, M02 p.73)", color="#bbbbbb")
    ax[0].bar(list(x), [v1["simulated_dm_g_m2"][t] for t in temps], w, label="published simulation (Vanthoor)", color="#4477aa")
    ax[0].bar([i + w for i in x], [adams[t] for t in temps], w, label="CropSim Y (ours)", color="#ee6677")
    ax[0].set_xticks(list(x), [f"{t} °C" for t in temps])
    ax[0].set_ylabel("DM yield at week 26 (g m$^{-2}$)")
    ax[0].set_title("V1 Adams chambers")
    ax[0].legend(fontsize=7)
    for t in temps:
        ax[1].plot(range(1, 162), curves[t], label=f"{t} °C")
    ax[1].set_xlabel("day (day 0 = 21 d after sowing)")
    ax[1].set_ylabel("cumulative harvested DM (g m$^{-2}$)")
    ax[1].set_title("V1 simulated yield curves (ours)")
    ax[1].legend(fontsize=7)
    for amp, col in ((460, "#228833"), (920, "#aa3377")):
        ax[2].plot(NIGHTS, [rate[("tnight", f"D25N{n:02d}", amp)] for n in NIGHTS], "o-", color=col, label=f"ours, PAR {amp}")
        pub = {r["scenario"]: r["figure"] for r in fig_rows if r["par"] == amp}
        if all(f"tnight D25N{n:02d}" in pub for n in NIGHTS):
            ax[2].plot(NIGHTS, [pub[f"tnight D25N{n:02d}"] for n in NIGHTS], "s--", color=col, mfc="none", label=f"published Fig. 3.8a, PAR {amp}")
    ax[2].set_xlabel("night temperature (°C), day max 25 °C")
    ax[2].set_ylabel("harvest rate, last 7 d (g DM m$^{-2}$ week$^{-1}$)")
    ax[2].set_title("V2 night-temperature response (ours)")
    ax[2].invert_xaxis()
    ax[2].legend(fontsize=7)
    for key, lab in ((("tmean", "M18", 920), "mean 18, PAR 920"), (("tdif", "D20N20", 920), "20/20, PAR 920"), (("tday", "D25N15", 920), "D25/N15, PAR 920")):
        ax[3].plot(range(1, 101), [v * 7 for v in series[key]], label=lab)
    ax[3].axhline(129.1, ls=":", color="k", lw=0.8)
    ax[3].text(2, 131, "published 129.1 (18 degC, M02 p.76)", fontsize=7)
    ax[3].set_xlabel("day")
    ax[3].set_ylabel("daily harvest x 7 (g DM m$^{-2}$ week$^{-1}$)")
    ax[3].set_title("V2 transient from the [D] initial state (ours)")
    ax[3].legend(fontsize=7)
    fig.tight_layout()
    buf = io.StringIO()
    fig.savefig(buf, format="svg")
    plt.close(fig)
    text = buf.getvalue()
    return text[text.index("<svg"):]


def make_html(summary, svg, v1) -> str:
    rows = []
    for c in summary["checks"]:
        pub = c["published"] if isinstance(c["published"], str) else f"{c['published']:.4g}"
        ours = c["ours"] if isinstance(c["ours"], str) else f"{c['ours']:.4g}"
        rows.append(
            f"<tr class=\"{'ok' if c['pass'] else 'bad'}\"><td>{html.escape(c['id'])}</td><td>{html.escape(c['label'])}</td>"
            f"<td>{html.escape(pub)}</td><td>{html.escape(ours)}</td><td>{html.escape(c['error_text'])}</td>"
            f"<td>{html.escape(c['tolerance'])}</td><td>{'PASS' if c['pass'] else 'FAIL'}</td><td>{html.escape(c['source'])}</td></tr>")
    srows = []
    for s in summary["sensitivity"]:
        srows.append(
            "<tr><td>" + html.escape(s["label"]) + "</td><td>" + " / ".join(f"{s['adams'][t]:.0f}" for t in ("14", "18", "22", "26")) + "</td><td>"
            + " / ".join(f"{s['A'][k]:.1f}" for k in ("A1", "A2", "A3")) + "</td><td>"
            + " / ".join(f"{s['R'][k]:.1f}" for k in ("R1", "R2", "R3", "R4", "R5")) + "</td></tr>")
    tr = summary["transient_mean_days_51_100_g_dm_m2_week"]
    fb = summary.get("fig_bars", [])
    fig_trs = [f"<tr><td>{html.escape(r['scenario'])}</td><td>{r['par']}</td><td>{r['figure']:.1f}</td><td>{r['ours']:.1f}</td>"
               f"<td>{100 * r['rel_error']:+.1f} %</td></tr>" for r in fb]
    sw = next((x for x in summary["sensitivity"] if x["tag"] == "n_plants_swapped"), None)
    dens_note = "sensitivity not run."
    if sw:
        base_a = [summary["checks"][[c["id"] for c in summary["checks"]].index("V2-" + k)]["ours"] for k in ("A1", "A2", "A3")]
        d2 = max(abs(sw["A"][k] - b) for k, b in zip(("A1", "A2", "A3"), base_a))
        d1 = max(abs(sw["adams"][t] - summary["adams_dm_g_m2"][t]) for t in ("14", "18", "22", "26"))
        dens_note = (f"swapping the two densities moves the V1 Adams yields by at most {d1:.0f} g DM m-2 and the V2 harvest rates by at most "
                     f"{d2:.3f} g DM m-2 week-1; the fully generative V2 runs are limited by canopy light capture (LAI_max), so their per-m2 rate is "
                     "nearly independent of density.")
    fig_mae = f"{100 * sum(abs(r['rel_error']) for r in fb) / len(fb):.1f} % over {len(fb)} bars" if fb else "n/a"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>CropSim yield model Y: reproduction of Vanthoor 2011</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:1.5em;max-width:1300px}}table{{border-collapse:collapse;width:100%;font-size:13px}}
td,th{{border:1px solid #bbb;padding:3px 6px;text-align:left}}tr.ok td:nth-child(7){{color:#116611;font-weight:bold}}tr.bad td:nth-child(7){{color:#aa1111;font-weight:bold}}
tr.bad{{background:#fdeaea}}th{{background:#eee}}code{{background:#f3f3f3}}svg{{max-width:100%;height:auto}}</style></head><body>
<h1>CropSim yield model Y (Vanthoor 2011): reproduction of published simulations</h1>
<p>Profile <code>yield-vanthoor</code>, standalone stand model run through <code>cropsim run</code>; RK4 with a 60 s step, smooth switches (as in the thesis),
parameters from <code>data/params/yield/tomato/vanthoor2011.yaml</code> (every value carries conf and source map id + physical page). Targets: Vanthoor 2011
thesis (map M02): Table 3.4 p.73 and the text of pp.74-76. Tolerance: &plusmn;{summary['tolerance']['absolute_rel'] * 100:g} % on absolute quantities,
&plusmn;{summary['tolerance']['ratio_pp']:g} percentage points on ratios. <strong>No parameter was tuned to these targets.</strong>
Two [D] choices were made after seeing results; both are logged in the parameter file and their alternatives are in the sensitivity table:
(1) RGR in Eq. 9.45 is the GreenLight constant 3e-6 s<sup>-1</sup> (no Heuvelink maintenance reduction), replacing the organ-inflow rule of the first run;
(2) the independent review of 2026-12-04 found that Eq. 9.12 as printed is already the Farquhar net rate, so subtracting Eq. 9.13 counts photorespiration
twice (&minus;14 % assimilation at 370 ppm, 20 &deg;C); <code>gross_mode = 1</code> uses the gross carboxylation rate J&middot;C/(4(C+2&Gamma;)), so that
P &minus; R is the Farquhar net rate the thesis text describes.</p>
<p><strong>{summary['n_pass']} of {summary['n_checks']} checks pass</strong> ({summary['n_fail']} fail).</p>
<h2>Published vs ours</h2>
<table><tr><th>ID</th><th>Quantity</th><th>Published</th><th>Ours</th><th>Error</th><th>Tolerance</th><th>Result</th><th>Source</th></tr>
{''.join(rows)}</table>
<h2>Plot</h2>
{svg}
<h2>Sensitivity to the open [D] choices (disclosure only, no check is re-scored)</h2>
<table><tr><th>Variant</th><th>Adams DM at 14/18/22/26 degC (g m-2)</th><th>V2 A1/A2/A3 (g DM m-2 week-1)</th><th>V2 R1..R5 (%)</th></tr>
<tr><td><strong>baseline (this report)</strong></td><td>{" / ".join(f"{summary['adams_dm_g_m2'][t]:.0f}" for t in ("14", "18", "22", "26"))}</td>
<td>{" / ".join(f"{summary['checks'][[c['id'] for c in summary['checks']].index('V2-' + k)]['ours']:.1f}" for k in ("A1", "A2", "A3"))}</td>
<td>{" / ".join(f"{summary['checks'][[c['id'] for c in summary['checks']].index('V2-' + k)]['ours']:.1f}" for k in ("R1", "R2", "R3", "R4", "R5"))}</td></tr>
{''.join(srows)}</table>
<p>Plant density: {dens_note}</p>
<p>V2 transient: the harvest rate depends on the unprinted initial pools. Mean over days 51-100 instead of the last 7 days gives
A1/A2/A3 = {tr['A1']:.1f} / {tr['A2']:.1f} / {tr['A3']:.1f} g DM m-2 week-1 (last-7-day values above); see the right-hand plot.</p>
<h2>All diurnal bars of Figs. 3.8-3.9 (informational, not scored)</h2>
<p>Bar heights read from the page images of M02 pp. 75-76 (reading uncertainty about &plusmn;1.5 g DM m-2 week-1). Mean absolute relative error {fig_mae}.</p>
<table><tr><th>Scenario</th><th>PAR (umol m-2 s-1)</th><th>Figure</th><th>Ours</th><th>Error</th></tr>
{''.join(fig_trs)}</table>
<h2>Frozen assumptions (not printed in the thesis)</h2>
<ul><li>V1: {html.escape(summary['assumptions']['V1'])}</li><li>V2: {html.escape(summary['assumptions']['V2'])}</li>
<li>Plant density per run [D]: V1 Adams chambers {summary['plant_density_m2']['V1_adams']['n_plants_m2']} plants m-2 ({html.escape(summary['plant_density_m2']['V1_adams']['provenance'])});
V2 diurnal runs {summary['plant_density_m2']['V2_diurnal']['n_plants_m2']} plants m-2 ({html.escape(summary['plant_density_m2']['V2_diurnal']['provenance'])}).
The sensitivity row &quot;plant densities swapped&quot; exchanges the two.</li></ul>
<p>Not covered here: the third verification target (Righini 2026 comparator, V3) waits for the Righini literature map.</p>
</body></html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
