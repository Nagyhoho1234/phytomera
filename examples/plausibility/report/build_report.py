"""Build examples/plausibility/report/index.html (before/after plausibility report, track E).

Usage: python -I -X utf8 build_report.py <before.json> <after.json> <series_before_dir> <series_after_dir> [out.html]
                                         [--previous <v2_previous_round.json>]
Inputs come from tests/plausibility/run_benchmarks.py (before = model version 1, after = version 2, --series-dir).
--previous: version 2 results of the previous review round (a3e1ce0), re-tagged with the review's F2 categories.
Pure standard library; the page is static HTML with inline SVG.
"""

from __future__ import annotations

import html
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tests" / "plausibility"))
import plausibility_lib as lib  # noqa: E402
from known_failures import KNOWN_FAILURES  # noqa: E402

# Review F.5 (2026-12-04) calibration probe on the previous round (a3e1ce0): checks that flipped when anthesis_delay_days
# was reverted to 25 d; at that round T10 was in-sample for S and B (both used fruit_mass_g).
PREVIOUS_CALIBRATED = ({f"T13la-{p}-S" for p in ("calypso", "calypso_long_cycle", "counter")}
                       | {f"T5max-merlice-{v}" for v in "FBS"} | {"T11-merlice-B"})


def previous_category(r):
    """Review F2 categories for the previous round's results (the tags stored in that file were incomplete)."""
    base = r["id"].split("@")[0]
    if r["key"] in PREVIOUS_CALIBRATED or base in lib.CALIBRATED:
        return "calibrated"
    if base in lib.IN_SAMPLE or base == "T10":
        return "in_sample"
    return "independent"

# Track E review 3, N6: checks tagged independent that carry no literature numbers (stress multiplier, liveness and smoothness rules [D]).
NO_LITERATURE = ("T14", "T15", "T16")
BEFORE_C, AFTER_C, B_C, REF_C = "#8a8f98", "#1f6fb5", "#d9822b", "#2a9d5b"
CROPS = (("tomato", "calypso", "Tomato (calypso)"), ("maize", "modern_hybrid", "Maize (modern_hybrid)"),
         ("potato", "bintje", "Potato (bintje)"))


def load_series(directory: Path, crop, paramset, variant, t=20, p=6, w=1, n=1):
    name = f"{crop}_{paramset}_{variant}_T{t:g}_P{p:g}_W{w:g}_N{n:g}.json"
    path = directory / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def svg_chart(title, xlabel, ylabel, lines, width=420, height=250, points=(), xmax=None):
    """lines: [(label, color, dash, xs, ys)], points: [(x, y, color, label)] reference markers."""
    left, right, top, bottom = 52, 10, 26, 40
    xs_all = [x for _, _, _, xs, _ in lines for x in xs] + [x for x, *_ in points]
    ys_all = [y for _, _, _, _, ys in lines for y in ys] + [y for _, y, *_ in points]
    x1 = xmax or max(xs_all or [1])
    y1 = max(ys_all or [1]) * 1.05 or 1
    sx = lambda x: left + (width - left - right) * x / x1  # noqa: E731
    sy = lambda y: height - bottom - (height - top - bottom) * y / y1  # noqa: E731
    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}" class="chart">',
           f'<text x="{left}" y="16" class="ct">{html.escape(title)}</text>']
    for i in range(5):
        v = y1 * i / 4
        out.append(f'<line x1="{left}" x2="{width - right}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="grid"/>'
                   f'<text x="{left - 5}" y="{sy(v) + 4:.1f}" class="tick" text-anchor="end">{v:.3g}</text>')
    for i in range(5):
        v = x1 * i / 4
        out.append(f'<text x="{sx(v):.1f}" y="{height - bottom + 15}" class="tick" text-anchor="middle">{v:.0f}</text>')
    out.append(f'<text x="{(left + width - right) / 2:.0f}" y="{height - 6}" class="axl" text-anchor="middle">{html.escape(xlabel)}</text>')
    out.append(f'<text x="12" y="{(top + height - bottom) / 2:.0f}" class="axl" text-anchor="middle" '
               f'transform="rotate(-90 12 {(top + height - bottom) / 2:.0f})">{html.escape(ylabel)}</text>')
    for label, color, dash, xs, ys in lines:
        d = " ".join(f"{'M' if i == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for i, (x, y) in enumerate(zip(xs, ys)))
        out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{f" stroke-dasharray={dash!r}".replace(chr(39), chr(34)) if dash else ""}/>')
    for x, y, color, label in points:
        out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4.5" fill="{color}" stroke="#fff"><title>{html.escape(label)}</title></circle>')
    lx = left + 8
    for i, (label, color, dash, *_rest) in enumerate(lines):
        out.append(f'<line x1="{lx}" x2="{lx + 16}" y1="{top + 6 + 13 * i}" y2="{top + 6 + 13 * i}" stroke="{color}" stroke-width="2"'
                   f'{" stroke-dasharray=" + chr(34) + dash + chr(34) if dash else ""}/>'
                   f'<text x="{lx + 21}" y="{top + 10 + 13 * i}" class="leg">{html.escape(label)}</text>')
    if points:
        out.append(f'<circle cx="{lx + 8}" cy="{top + 6 + 13 * len(lines)}" r="4" fill="{points[0][2]}"/>'
                   f'<text x="{lx + 21}" y="{top + 10 + 13 * len(lines)}" class="leg">{html.escape(points[0][3].split(":")[0])}</text>')
    out.append("</svg>")
    return "".join(out)


def series_xy(s, key, scale=1.0, agg=False):
    src = s["agg" if agg else "m"][key]
    return list(range(len(src))), [v * scale for v in src]


def crop_charts(before_dir, after_dir):
    parts = []
    for crop, paramset, title in CROPS:
        b = load_series(before_dir, crop, paramset, "S")
        a = load_series(after_dir, crop, paramset, "S")
        ab = load_series(after_dir, crop, paramset, "B")
        bb = load_series(before_dir, crop, paramset, "B")
        charts = []
        for key, label, scale, agg in (("height_m", "Plant height (m)", 1, False),
                                       ("live_leaf_area", "Live leaf area (m2/plant)", 1, True),
                                       ("dry_biomass_g", "Standing dry mass (g/plant)", 1, False)):
            lines = []
            for name, s, color, dash in (("v1 S", b, BEFORE_C, "5 3"), ("v2 S", a, AFTER_C, None)):
                if s:
                    xs, ys = series_xy(s, key, scale, agg)
                    lines.append((name, color, dash, xs, ys))
            if key == "dry_biomass_g" and a and "total_dry_matter_g" in a["m"]:
                xs, ys = series_xy(a, "total_dry_matter_g")
                lines.append(("v2 S incl. reserve", REF_C, "4 2", xs, ys))
            if key != "dry_biomass_g":
                for name, s, color, dash in (("v1 B", bb, "#b9bec6", "2 3"), ("v2 B", ab, B_C, None)):
                    if s:
                        xs, ys = series_xy(s, key, scale, agg)
                        lines.append((name, color, dash, xs, ys))
            charts.append(svg_chart(f"{title}: {label}", "day", label, lines))
        parts.append(f'<h3>{html.escape(title)}</h3><div class="row">{"".join(charts)}</div>')
    return "".join(parts)


def merlice_chart(before_dir, after_dir):
    reference = [(440, 13), (560, 27.5), (1035, 110)]  # tomato-038 p11 Fig. 6: height (cm) at thermal time since emergence
    lines = []
    for name, directory, variant, color, dash in (("v1 B", before_dir, "B", BEFORE_C, "5 3"), ("v2 B", after_dir, "B", AFTER_C, None),
                                                  ("v2 S", after_dir, "S", B_C, "2 3")):
        s = load_series(directory, "tomato", "merlice", variant)
        if not s:
            continue
        emerge = s["emergence_day"]
        xs, ys = [], []
        for d, h in enumerate(s["m"]["height_m"]):
            tt = (d - emerge) * 16  # 20 C constant, base 4 C
            if 0 <= tt <= 1200:
                xs.append(tt)
                ys.append(100 * h)
        lines.append((name, color, dash, xs, ys))
    points = [(x, y, REF_C, f"Merlice reference (tomato-038 p11 Fig. 6, raster read +-15 degCd): {y} cm at {x} degCd") for x, y in reference]
    return svg_chart("Tomato Merlice: height vs thermal time (cm)", "thermal time since emergence (degCd, base 4 C)", "height (cm)",
                     lines, width=560, height=300, points=points, xmax=1200)


def light_charts(before_dir, after_dir):
    parts = []
    for paramset in ("calypso", "merlice"):
        for key, label, agg in (("dry_biomass_g", "Total dry matter (g/plant)", False), ("live_leaf_area", "Live leaf area (m2/plant)", True)):
            lines = []
            for name, directory, par, color, dash in (("v1 PAR 6", before_dir, 6, BEFORE_C, "5 3"), ("v1 PAR 3", before_dir, 3, "#b9bec6", "2 3"),
                                                      ("v2 PAR 6", after_dir, 6, AFTER_C, None), ("v2 PAR 3", after_dir, 3, B_C, None)):
                s = load_series(directory, "tomato", paramset, "S", p=par)
                if s:
                    if key == "dry_biomass_g":  # produced dry matter: standing + harvest + removed
                        ys = [x + y + z for x, y, z in zip(s["m"]["dry_biomass_g"], s["m"]["harvest_dry_g"], s["m"]["removed_dry_g"])]
                        xs = list(range(len(ys)))
                    else:
                        xs, ys = series_xy(s, key, 1, agg)
                    lines.append((name, color, dash, xs, ys))
            parts.append(svg_chart(f"Tomato {paramset} S, halved light: {label}", "day", label, lines, width=420, height=260))
    return '<div class="row">' + "".join(parts) + "</div>"


def summary_table(before, after):
    def counts(results):
        c, t = Counter(), Counter()
        for r in results:
            t[(r["crop"], r["variant"])] += 1
            c[(r["crop"], r["variant"])] += r["pass"]
        return c, t

    cb, tb = counts(before)
    ca, ta = counts(after)
    rows = []
    for crop in ("tomato", "maize", "potato"):
        for v in ("F", "B", "S"):
            k = (crop, v)
            rows.append(f"<tr><td>{crop}</td><td>{v}</td><td>{cb[k]} / {tb[k]}</td><td>{ca[k]} / {ta[k]}</td></tr>")
    rows.append(f"<tr class='tot'><td colspan='2'>all</td><td>{sum(r['pass'] for r in before)} / {len(before)}</td>"
                f"<td>{sum(r['pass'] for r in after)} / {len(after)}</td></tr>")
    return ("<table><thead><tr><th>crop</th><th>variant</th><th>v1 (main 5a9bcdf)</th><th>v2 (this branch)</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def evidence_table(before, after, previous=None):
    """Pass counts by evidence category (independent / in-sample / calibrated) and the amended-rule dependents."""
    cols = [(before, lambda r: r.get("category"))]
    if previous:
        cols.append((previous, previous_category))
    cols.append((after, lambda r: r.get("category")))
    names = (("independent", "independent: no parameter was set from this source or tuned to this benchmark"),
             ("in_sample", "in-sample: a parameter under test was set from the same source and quantity (consistency check)"),
             ("calibrated", "calibrated: the check depends on a value chosen so that a benchmark passes [C]"))
    rows = []
    indep_not_a1 = [sum(1 for r in rs if r["pass"] and f(r) == "independent" and not r.get("amended_rule_dependent"))
                    for rs, f in cols]
    rows.append("<tr class='tot'><td>passing independent checks that do not depend on the amended T15/T16 rules</td>"
                + "".join(f"<td>{n}</td>" for n in indep_not_a1) + "</tr>")
    nolit = [sum(1 for r in rs if r["pass"] and f(r) == "independent" and r["id"][:3] not in NO_LITERATURE) for rs, f in cols]
    rows.append("<tr class='tot'><td>passing independent checks with literature evidence only (T14/T15/T16 excluded: design/consistency "
                "checks without literature numbers; not re-tagged)</td>" + "".join(f"<td>{n}</td>" for n in nolit) + "</tr>")
    for key, label in names:
        cells = []
        for rs, f in cols:
            sel = [r for r in rs if f(r) == key]
            cells.append(f"<td>{sum(r['pass'] for r in sel)} / {len(sel)}</td>")
        rows.append(f"<tr><td>{html.escape(label)}</td>{''.join(cells)}</tr>")
    amended = [sum(1 for r in rs if r["pass"] and r.get("amended_rule_dependent")) for rs, _ in cols]
    rows.append("<tr><td>passing checks that pass only under the amended T15/T16 rules (dated [D] amendment A1, audit section 7)</td>"
                + "".join(f"<td>{n}</td>" for n in amended) + "</tr>")
    rows.append("<tr><td>all checks</td>" + "".join(f"<td>{sum(r['pass'] for r in rs)} / {len(rs)}</td>" for rs, _ in cols) + "</tr>")
    head = "<th>v1 pass</th>" + ("<th>v2 previous round (a3e1ce0, review F2 tags)</th>" if previous else "") + "<th>v2 pass (this round)</th>"
    return ("<table><thead><tr><th>evidence category</th>" + head + "</tr></thead><tbody>" + "".join(rows)
            + "</tbody></table>"), indep_not_a1[-1], sum(r["pass"] for r in after if r.get("category") == "independent")


def s_vs_b_table(after_dir):
    """Mechanistic S vs B comparison at fixed days (nominal 20 C, PAR 6)."""
    rows = []
    for crop, paramset, days in (("tomato", "calypso", (60, 90, 120, 150, 211)), ("maize", "modern_hybrid", (60, 90, 120)),
                                 ("potato", "bintje", (60, 90, 120, 140)), ("potato", "tps_reference", (60, 100, 150))):
        sb = {v: load_series(after_dir, crop, paramset, v) for v in "BS"}
        if not all(sb.values()):
            continue
        for d in days:
            cells = []
            for v in "BS":
                s = sb[v]
                d2 = min(d, len(s["days"]) - 1)
                m, ag = s["m"], s["agg"]
                produced = m["dry_biomass_g"][d2] + m["harvest_dry_g"][d2] + m["removed_dry_g"][d2]
                cells.append(f"<td>{ag['live_leaf_area'][d2]:.3f}</td><td>{produced:.1f}</td>"
                             f"<td>{ag['fruit_dry'][d2] + m['harvest_dry_g'][d2]:.1f}</td>")
                if v == "S":
                    reserve = m.get("nonstructural_reserve_dry_g", [float("nan")] * (d2 + 1))[d2]
                    sat = m.get("sink_satisfaction", [float("nan")] * (d2 + 1))[d2]
                    cells.append(f"<td>{reserve:.2f}</td><td>{sat:.2f}</td>")
            rows.append(f"<tr><td>{crop} {paramset}</td><td>{d}</td>{''.join(cells)}</tr>")
    return ("<table><thead><tr><th>run</th><th>day</th><th>B live LA (m2)</th><th>B DM produced (g)</th><th>B fruit+harvest (g)</th>"
            "<th>S live LA (m2)</th><th>S DM produced (g)</th><th>S fruit+harvest (g)</th><th>S free reserve (g)</th>"
            "<th>S sink satisfaction</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def reserve_table(after):
    rows = [r for r in after if r.get("value_incl_reserve") is not None and r["value"] is not None
            and r["value_incl_reserve"] != r["value"]]
    out = []
    for r in rows:
        if r["pass"] == r.get("pass_incl_reserve"):
            flip = ""
        else:
            flip = " (passes incl. reserve)" if r.get("pass_incl_reserve") else " (fails incl. reserve)"
        out.append(f"<tr><td>{html.escape(r['key'])}</td><td>{r['value']:.4g}</td><td>{r['value_incl_reserve']:.4g}</td>"
                   f"<td>{html.escape(str(r['window']))}</td><td>{'pass' if r['pass'] else 'fail'}{flip}</td></tr>")
    return ("<table><thead><tr><th>check</th><th>structural DM (scored)</th><th>incl. free reserve</th><th>window</th>"
            "<th>status</th></tr></thead><tbody>" + "".join(out) + "</tbody></table>")


def benchmark_table(before, after):
    by_id_b, by_id_a = defaultdict(list), defaultdict(list)
    for r in before:
        by_id_b[r["id"]].append(r)
    for r in after:
        by_id_a[r["id"]].append(r)
    rows = []
    for bid, rs in by_id_a.items():
        rb = by_id_b.get(bid, [])
        pb, pa = sum(r["pass"] for r in rb), sum(r["pass"] for r in rs)
        fails = [r for r in rs if not r["pass"]]
        just = "; ".join(sorted({KNOWN_FAILURES.get(r["key"], "UNJUSTIFIED") for r in fails}))
        cls = "ok" if not fails else "warn"
        rows.append(f"<tr class='{cls}'><td>{html.escape(bid)}</td><td>{html.escape(rs[0]['quantity'])}</td>"
                    f"<td>{html.escape(str(rs[0]['window']))}</td><td>{pb} / {len(rb)}</td><td>{pa} / {len(rs)}</td>"
                    f"<td>{html.escape(rs[0].get('category', ''))}{' (amended T15/T16 rule)' if any(r.get('amended_rule_dependent') for r in rs) else ''}</td>"
                    f"<td class='just'>{html.escape(just) if fails else ''}</td></tr>")
    return ("<table class='bench'><thead><tr><th>id</th><th>quantity</th><th>window</th><th>v1 pass</th><th>v2 pass</th>"
            "<th>category</th><th>documented remaining failures (not a claim of acceptability)</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


CSS = """
body{font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:24px auto;max-width:1320px;padding:0 16px;color:#1b1f24}
h1{font-size:22px}h2{margin-top:32px;border-bottom:1px solid #d0d4da;padding-bottom:4px}h3{margin:18px 0 6px}
table{border-collapse:collapse;margin:8px 0}td,th{border:1px solid #d0d4da;padding:3px 8px;text-align:left;vertical-align:top}
th{background:#f1f3f6}tr.tot td{font-weight:600;background:#f7f8fa}tr.warn td{background:#fff8ec}.just{font-size:12px;max-width:640px}
.row{display:flex;flex-wrap:wrap;gap:8px}.chart{width:420px;max-width:100%;background:#fff;border:1px solid #e3e6ea}
.chart .ct{font-size:12px;font-weight:600}.chart .grid{stroke:#e8ebef}.chart .tick{font-size:10px;fill:#555}
.chart .axl{font-size:10px;fill:#333}.chart .leg{font-size:10px;fill:#333}.note{color:#555;max-width:900px}
"""


def main() -> int:
    before = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    after = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    before_dir, after_dir = Path(sys.argv[3]), Path(sys.argv[4])
    args = list(sys.argv[1:])
    previous = None
    if "--previous" in args:
        i = args.index("--previous")
        previous = json.loads(Path(args[i + 1]).read_text(encoding="utf-8"))
        del args[i:i + 2]
    out = Path(args[4]) if len(args) > 4 else HERE / "index.html"
    undocumented = [r["key"] for r in after if not r["pass"] and r["key"] not in KNOWN_FAILURES]
    evidence, independent, independent_all = evidence_table(before, after, previous)
    _ind = [r for r in after if r.get("category") == "independent" and r["id"][:3] not in NO_LITERATURE]
    nolit_indep, nolit_total = sum(r["pass"] for r in _ind), len(_ind)
    passed_b, passed_a = sum(r["pass"] for r in before), sum(r["pass"] for r in after)
    ratio = {r["key"]: r["value"] for r in after if r["id"] in ("T12dm@d120", "T12la@peak")}
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>CropSim baseline plausibility: before / after (track E)</title>
<style>{CSS}</style></head><body>
<h1>CropSim baseline F/B/S plausibility: model version 1 vs version 2</h1>
<p class="note"><b>Headline.</b> <b>{independent}</b> passing checks on version 2 are independent of the model's own parameter sources, of
calibration and of the amended T15/T16 rules ({independent_all} independent checks pass in all; table 1b). Counting in-sample and calibrated
checks too, {passed_a} of {len(after)} pass (version 1: {passed_b}); those extra passes are consistency checks, not independent agreement. T14, T15 and T16 are tagged independent but are design/consistency
checks without literature numbers; without them {nolit_indep} of {nolit_total} independent checks pass (table 1b; not re-tagged). Benchmarks: <code>tests/plausibility</code> (spec: <code>docs/science/BASELINE_MODEL_AUDIT.md</code> section 7).
Version 1 is the frozen legacy model; version 2 is the source/sink reduced-dm S and the thermal-time architecture. The {len(after) - passed_a} remaining
version 2 failures are documented with a source in <code>tests/plausibility/known_failures.py</code> (strict xfail); documenting a failure
does not make the value acceptable. Failures without a documented reason: {len(undocumented)}.</p>
<h2>1. Pass counts</h2>{summary_table(before, after)}
<h3>1b. By evidence category</h3>{evidence}
<h3>1c. Standing dry matter including the free non-structural reserve (reporting view, not scored)</h3>
<p class="note">S keeps unallocated assimilate as a free reserve, bounded at 30% of the leaf dry mass (TOMGRO feedback, tomato-065 p3).
An oven-dry destructive harvest would include it. Checks are scored on structural dry matter as first committed; the values below show
the same checks with the reserve added (metric total_dry_matter_g).</p>{reserve_table(after)}
<h3>1d. S versus B under nominal conditions (20 C, PAR 6 MJ/day)</h3>
<p class="note">B grows to its template potentials without a carbon budget; S grows each organ at its mapped potential rate times the
sink satisfaction R = min(1, supply/demand). The free reserve and R explain the differences (docs/REBASELINE_2026-12.md section 3).</p>
{s_vs_b_table(after_dir)}
<h2>2. Trajectories (nominal 20 C, PAR 6 MJ/day)</h2>
<p class="note">Grey = version 1, blue = version 2 reduced-dm (S), orange = version 2 botanical (B); light grey dotted = version 1 B.</p>
{crop_charts(before_dir, after_dir)}
<h2>3. Seedling height versus the Merlice trajectory</h2>
<p class="note">Reference points: tomato-038 p11 Fig. 6 (raster read, +-15 degCd): 13, 27.5 and 110 cm at 440, 560 and 1035 degCd after emergence.</p>
{merlice_chart(before_dir, after_dir)}
<h2>4. Half-light response (PAR 3 versus PAR 6 MJ/day)</h2>
<p class="note">Target (tomato-018 p4 Table 2, TOMSIM elasticities): total dry matter ratio 0.40-0.75 and leaf area ratio 0.35-0.85.
Version 1 gave 0.010 for both. In version 2 the leaf-area response emerges from source limitation (no catch-up rule); the dry-matter
ratio at day 120 is too low (documented failure: seed-started crop compounds the lower relative growth rate). Dry matter is standing + harvested + removed.</p>
{light_charts(before_dir, after_dir)}
<h2>5. All benchmarks</h2>{benchmark_table(before, after)}
</body></html>"""
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"wrote {out} ({len(page) // 1024} KiB), independent passing {independent}, undocumented failures {len(undocumented)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
