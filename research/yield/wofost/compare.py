"""V1/V2 verification through the CLI: run all 24 PCSE WOFOST 7.2 reference cases (potato 40-44, grain maize 10-16;
potential and water-limited) with `cropsim run`, compare every day of every variable named in each file's Precision
block against the file's ModelResults, and write a JSON + HTML report.  Exit code 1 if any value is outside its stated
precision.  Tolerances are never loosened here: the comparison uses the file's own Precision block.

  python -I -X utf8 compare.py --exe <cropsim.exe> --runs <dir> --report <dir> [--html-out <index.html>]
Native crash dialogs are suppressed (CREATE_NO_WINDOW + error mode in the child); diagnostics go to <runs>/<case>.log.
"""
import argparse
import html
import json
import pathlib
import subprocess
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[3]
EX = ROOT / "examples/yield/wofost"
REF = ROOT / "data/params/yield/wofost/wofost72"
INDICES = list(range(10, 17)) + list(range(40, 45))
KIND = {"pp": "potentialproduction", "wlp": "waterlimitedproduction"}
CREATE_NO_WINDOW = 0x08000000


def run_case(exe, spec, out_json, log):
    with open(log, "wb") as lf:
        p = subprocess.run([str(exe), "run", str(spec), "--out", str(out_json)], stdout=lf, stderr=subprocess.STDOUT,
                           creationflags=CREATE_NO_WINDOW if sys.platform == "win32" else 0, timeout=300)
    return p.returncode


def compare_case(mode, idx, runs):
    ref = yaml.load((REF / f"test_{KIND[mode]}_wofost72_{idx}.yaml").read_text(encoding="utf-8"), Loader=yaml.CSafeLoader)
    spec = EX / f"pcse_{mode}_{idx}.json"
    out = runs / f"pcse_{mode}_{idx}.json"
    log = runs / f"pcse_{mode}_{idx}.log"
    rec = {"id": f"{mode}_{idx}", "mode": mode, "index": idx, "crop": json.loads(spec.read_text(encoding="utf-8"))["model_profile"]["id"].split("-")[-1]}
    rc = run_case(compare_case.exe, spec, out, log)
    rec["exit_code"] = rc
    if rc != 0 or not out.exists():
        rec.update(ok=False, error=f"cropsim exit code {rc}; see {log}")
        return rec
    bundle = json.loads(out.read_text(encoding="utf-8"))
    frames = bundle["yield"]
    exp = ref["ModelResults"]
    rec["days_expected"], rec["days_simulated"] = len(exp), len(frames)
    rec["summary"] = bundle["summary"]
    rec["provenance_counts"] = bundle["parameter_provenance_counts"]
    ok = len(frames) == len(exp)
    variables = {}
    for name, prec in ref["Precision"].items():
        n = good = 0
        maxerr = 0.0
        first_fail = None
        for i, e in enumerate(exp):
            n += 1
            if i >= len(frames) or frames[i]["date"] != e["DAY"].isoformat() or name not in frames[i]:
                first_fail = first_fail or (e["DAY"].isoformat() + " (missing/mismatched day)")
                continue
            err = abs(frames[i][name] - e[name])
            maxerr = max(maxerr, err)
            if err <= prec:
                good += 1
            elif first_fail is None:
                first_fail = e["DAY"].isoformat()
        variables[name] = {"precision": prec, "n": n, "pass": good, "max_abs_err": maxerr, "first_fail": first_fail}
        ok = ok and good == n
    rec["variables"] = variables
    rec["ok"] = ok
    rec["series"] = {"days": len(exp),
                     "TWSO_ref": [round(e["TWSO"], 2) for e in exp], "TWSO_sim": [round(f["TWSO"], 2) for f in frames],
                     "LAI_ref": [round(e["LAI"], 3) for e in exp], "LAI_sim": [round(f["LAI"], 3) for f in frames]}
    rec["twso_ref"] = exp[-1]["TWSO"]
    rec["laimax_ref"] = max(e["LAI"] for e in exp)
    return rec


def svg(ref, sim, w=230, h=70):
    top = max(max(ref), max(sim), 1e-9)
    n = max(len(ref), 2)

    def pts(a):
        return " ".join(f"{i * (w - 4) / (n - 1) + 2:.1f},{h - 3 - (v / top) * (h - 6):.1f}" for i, v in enumerate(a))
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="reference versus simulated">'
            f'<rect width="{w}" height="{h}" fill="#fafafa" stroke="#ccc"/>'
            f'<polyline points="{pts(ref)}" fill="none" stroke="#888" stroke-width="3" opacity=".6"/>'
            f'<polyline points="{pts(sim)}" fill="none" stroke="#c2410c" stroke-width="1.2"/></svg>')


def html_report(recs, extra):
    total_n = sum(v["n"] for r in recs if "variables" in r for v in r["variables"].values())
    total_ok = sum(v["pass"] for r in recs if "variables" in r for v in r["variables"].values())
    cases_ok = sum(1 for r in recs if r["ok"])
    rows = []
    for r in recs:
        if "variables" not in r:
            rows.append(f'<tr class="bad"><td>{r["id"]}</td><td colspan="8">{html.escape(r.get("error", ""))}</td></tr>')
            continue
        vs = ", ".join(f'{k} {v["pass"]}/{v["n"]}' for k, v in r["variables"].items())
        worst = max(r["variables"].items(), key=lambda kv: kv[1]["max_abs_err"] / kv[1]["precision"])
        s = r["summary"]
        rows.append(
            f'<tr class="{"ok" if r["ok"] else "bad"}"><td>{r["crop"]} {r["index"]}</td><td>{r["mode"].upper()}</td>'
            f'<td>{r["days_simulated"]}/{r["days_expected"]}</td><td>{"PASS" if r["ok"] else "FAIL"}</td>'
            f'<td class="n">{r["twso_ref"]:.1f}</td><td class="n">{s["twso_kg_ha"]:.1f}</td>'
            f'<td class="n">{s["laimax"]:.2f}</td><td>{worst[0]} {worst[1]["max_abs_err"]:.2g} of {worst[1]["precision"]:g}</td>'
            f'<td class="small">{vs}</td></tr>')
    cards = []
    for r in recs:
        if "series" not in r:
            continue
        cards.append(f'<figure><figcaption>{r["crop"]} {r["index"]} {r["mode"].upper()}: TWSO</figcaption>'
                     f'{svg(r["series"]["TWSO_ref"], r["series"]["TWSO_sim"])}</figure>')
    css = ("body{font:14px/1.45 system-ui,sans-serif;max-width:1180px;margin:1.5rem auto;padding:0 1rem;color:#1a1a1a}"
           "h1{font-size:1.5rem}h2{font-size:1.15rem;margin-top:2rem}table{border-collapse:collapse;width:100%;font-size:13px}"
           "th,td{border:1px solid #ddd;padding:3px 6px;text-align:left}th{background:#f1f1f1}td.n{text-align:right;font-variant-numeric:tabular-nums}"
           "tr.bad{background:#fee2e2}tr.ok td:nth-child(4){color:#166534;font-weight:600}.small{font-size:11px;color:#444}"
           "figure{display:inline-block;margin:4px;font-size:11px}.k{background:#f4f4f5;padding:.6rem 1rem;border-radius:6px}code{background:#f1f1f1;padding:0 3px}")
    body = [
        "<h1>WOFOST 7.2 for potato and grain maize: reproduction of the PCSE reference cases (C6a)</h1>",
        f'<p class="k"><b>{cases_ok}/{len(recs)} cases pass</b> with every day of every variable inside the precision stated in the case file '
        f"({total_ok:,} of {total_n:,} daily values). Runs go through <code>cropsim run</code> with profile <code>yield-wofost-potato</code> / "
        f"<code>yield-wofost-maize</code>; the engine is a fresh C++ implementation, PCSE is used only as data and oracle. "
        f"Reference: PCSE <code>cb2286e6</code> <code>tests/test_data/wofost72</code> (EUPL). No parameter was tuned.</p>",
        "<h2>Result per case</h2>",
        "<table><tr><th>Case</th><th>Mode</th><th>Days sim/ref</th><th>Result</th><th>TWSO ref (kg DM/ha)</th><th>TWSO sim</th><th>LAI max</th>"
        "<th>Largest error vs precision</th><th>Pass counts per variable</th></tr>" + "".join(rows) + "</table>",
        "<p class=\"small\">PP = potential production (WaterbalancePP), WLP = water-limited production on the classic free-drainage balance "
        "(WaterbalanceFD). Potato cases start at sowing (emergence from TSUMEM), maize cases at emergence. Grey line: reference, orange: simulated.</p>",
        "<h2>TWSO, reference versus simulated</h2>", "".join(cards),
        extra,
    ]
    return f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>WOFOST 7.2 reproduction report</title><style>{css}</style></head><body>{"".join(body)}</body></html>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--runs", required=True)
    ap.add_argument("--report", required=True)
    ap.add_argument("--html-out", help="also write the HTML page here (examples/yield/wofost/report/index.html)")
    ap.add_argument("--extra-html", help="HTML fragment file appended to the report (notes, provenance)")
    a = ap.parse_args()
    compare_case.exe = pathlib.Path(a.exe)
    runs = pathlib.Path(a.runs)
    runs.mkdir(parents=True, exist_ok=True)
    rep = pathlib.Path(a.report)
    rep.mkdir(parents=True, exist_ok=True)
    recs = [compare_case(m, i, runs) for m in ("pp", "wlp") for i in INDICES]
    (rep / "report.json").write_text(json.dumps(recs, indent=1), encoding="utf-8", newline="\n")
    extra = pathlib.Path(a.extra_html).read_text(encoding="utf-8") if a.extra_html else ""
    page = html_report(recs, extra)
    (rep / "index.html").write_text(page, encoding="utf-8", newline="\n")
    if a.html_out:
        out = pathlib.Path(a.html_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8", newline="\n")
    failed = [r["id"] for r in recs if not r["ok"]]
    for r in recs:
        bad = {k: f'{v["pass"]}/{v["n"]}' for k, v in r.get("variables", {}).items() if v["pass"] != v["n"]}
        print(f'{r["id"]:8s} {"PASS" if r["ok"] else "FAIL"} {bad if bad else ""}{r.get("error", "")}')
    print(f"{len(recs) - len(failed)}/{len(recs)} cases pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
