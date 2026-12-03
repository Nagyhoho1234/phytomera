"""Render the verified evidence as a deterministic, self-contained local HTML report."""

from collections import Counter
from html import escape
import json
import posixpath

from .evidence import REPORT


STATE = ("sucrose_umol", "hexose_umol", "repeat_umol", "water_g",
         "dry_mass_g", "fresh_mass_g", "carbon_umol")
STOCK_NAMES = ("Sucrose (µmol)", "Effective hexose (µmol)", "Glucosyl repeat (µmol)",
               "Free water (g)", "Modeled dry mass (g)", "Modeled fresh mass (g)", "Retained carbon (µmol C)")
BUDGETS = {"carbon_umol_budget": "Retained carbon (µmol C)", "water_g_budget": "Free water (g)",
           "dry_mass_g_budget": "Modeled dry mass (g)", "fresh_mass_g_budget": "Total modeled fruit mass (g)"}
COLORS = ("#146c58", "#a74016", "#234d9e")
STYLE = """
*{box-sizing:border-box}
body{margin:0;color:#172b28;background:#f9fbf8;font:16px/1.55 system-ui,sans-serif}
header{background:#e8f2eb;border-bottom:1px solid #c0d3ca;padding:2.5rem 1.25rem}
main,.wrap{max-width:76rem;margin:auto}
main{padding:1.75rem 1.25rem 4rem}
nav{display:flex;flex-wrap:wrap;gap:.45rem 1.2rem}
h1,h2,h3,h4{line-height:1.2;color:#12382d}
h1{font-size:clamp(2rem,4vw,3rem);margin:.25rem 0}
h2{margin-top:2.5rem;border-bottom:1px solid #c0d3ca;padding-bottom:.35rem}
h3{margin-top:1.6rem}
a{color:#145c49;text-underline-offset:.18em}
code,pre,td.number{font-family:ui-monospace,monospace;font-variant-numeric:tabular-nums}
code{overflow-wrap:anywhere}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3ed;padding:.75rem}
table{border-collapse:collapse;font-size:.88rem;width:100%;margin:.5rem 0 1rem}
thead{background:#e8f2eb}
th,td{text-align:left;padding:.4rem .55rem;border-bottom:1px solid #d6e1d8;vertical-align:top}
td.number{text-align:right}
.scroll{overflow:auto}
details{margin:.65rem 0;border:1px solid #c0d3ca;background:white;padding:.65rem .85rem}
summary{cursor:pointer;font-weight:650}
.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,21rem),1fr));gap:.7rem}
figure{margin:.4rem 0;padding:.6rem;background:white;border:1px solid #d6e1d8}
figcaption{font-size:.875rem}
svg{display:block;width:100%;height:auto}
@media print{body{background:white}header{padding:.75rem}main{padding:.5rem}nav{display:none}}
"""


def esc(value):
    return escape(str(value), quote=True)


def fmt(value, significant=9):
    if value is None:
        return "—"
    if isinstance(value, float):
        return format(value, f".{significant}g")
    return str(value)


def json_block(value):
    return f"<pre>{esc(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))}</pre>"


def link(label, target):
    return f'<a href="{esc(target)}">{esc(label)}</a>'


def table(headings, rows):
    def cell(value):
        numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
        return f'<td class="number">{esc(fmt(value))}</td>' if numeric else f"<td>{esc(fmt(value))}</td>"

    heading = "".join(f'<th scope="col">{esc(label)}</th>' for label in headings)
    body = "".join("<tr>" + "".join(cell(value) for value in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div>'


def detail(title, body, expanded=False):
    state = " open" if expanded else ""
    return f"<details{state}><summary>{esc(title)}</summary>{body}</details>"


def plot(rows, title, labels, fields):
    """Draw the recorded states with independent vertical scales for each unit."""
    times = [r["time_min"] for r in rows]
    series = [[r[key] for r in rows] for key in fields]
    low, high = min(min(line) for line in series), max(max(line) for line in series)
    plot_high = high if high > low else low + max(abs(low) * 0.1, 1e-12)
    start, stop = times[0], times[-1]
    duration = stop - start or 1
    axis_left, axis_right = 110, 450
    traces = []
    for line, color in zip(series, COLORS):
        coords = [(axis_left + (axis_right - axis_left) * (t - start) / duration,
                   140 - 110 * (v - low) / (plot_high - low))
                  for t, v in zip(times, line)]
        points = " ".join(f"{x:.3f},{y:.3f}" for x, y in coords)
        traces.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        traces.extend(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="2.4" fill="{color}"/>' for x, y in coords)
    legend = " · ".join(f'<span style="color:{color}">{esc(label)}</span>'
                        for label, color in zip(labels, COLORS))
    return (
        f'<figure><svg viewBox="0 0 480 174" role="img" aria-label="{esc(title)}">'
        f'<title>{esc(title)}</title><path d="M{axis_left} 30V140H{axis_right} M{axis_left} 30H{axis_right}" '
        f'fill="none" stroke="#92a89d"/>'
        f'<g font-family="system-ui,sans-serif" font-size="12" fill="#172b28">'
        f'<text x="{axis_left - 4}" y="34" text-anchor="end">{esc(fmt(plot_high, 6))}</text>'
        f'<text x="{axis_left - 4}" y="144" text-anchor="end">{esc(fmt(low, 6))}</text>'
        f'<text x="{axis_left}" y="159">{esc(fmt(start, 6))} min</text>'
        f'<text x="{axis_right}" y="159" text-anchor="end">{esc(fmt(stop, 6))} min</text></g>'
        f'{"".join(traces)}</svg><figcaption>{esc(title)} · {legend}</figcaption></figure>'
    )


def case_report(name, trace, checked):
    rows = trace["rows"]
    info = [f'<p><strong>{esc(trace["status"])}</strong> at {esc(fmt(rows[-1]["time_min"]))} min. '
            f'{checked["checked_windows"]} audited windows and {checked["panels"]} quadrature panels.</p>']
    if len(rows) > 1:
        info.append('<div class="charts">' +
                    plot(rows, "Carbohydrate stocks (µmol)", ("Sucrose", "Effective hexose", "Repeat"), STATE[:3]) +
                    plot(rows, "Free water (g)", ("Free water",), (STATE[3],)) + "</div>")
    info.append(table(("Row", "Time (min)", "Markers", *STOCK_NAMES),
                      ((i, row["time_min"], ", ".join(row["markers"]), *(row[key] for key in STATE))
                       for i, row in enumerate(rows, 1))))
    channels = tuple(rows[-1]["cumulative"])
    info.append(detail("Cumulative accepted transfers, reaction extents and demand shortfalls",
                       table(("Row", "Time (min)", *channels),
                             ((i, row["time_min"], *(row["cumulative"][key] for key in channels))
                              for i, row in enumerate(rows, 1)))))
    info.append(detail("Accepted donor modes, certified events and oracle extrema",
                       table(("Start (min)", "End (min)", "Donor mode"), checked["accepted_modes"]) +
                       json_block({"reference": trace["event_evidence"],
                                   "oracle_contact_brackets": checked["oracle_contact_brackets"],
                                   "oracle_interior_water_extrema": checked["oracle_interior_water_extrema"]})))
    sided = (dict(row=i, time_min=row["time_min"], markers=row["markers"], rates_left=row["rates_left"],
                  rates_right=row["rates_right"]) for i, row in enumerate(rows, 1)
             if row["rates_left"] != row["rates_right"])
    info.append(detail("Incoming and outgoing rates at discontinuities and endpoints", json_block(list(sided))))
    return detail(name, "".join(info), expanded=name == "coupled_refill")


def budget_table(checked):
    rows = []
    for name, result in checked.items():
        for key, label in BUDGETS.items():
            metric = result["metrics"].get(key)
            if metric:
                rows.append((name, label, *(metric[k] for k in (
                    "actual", "expected", "absolute_error", "limit", "fraction_of_limit"))))
    return table(("Fixture", "Basis", "Endpoint change", "Independent integral", "Absolute error",
                  "Allowed error", "Fraction of limit"), rows)


def reservoir_table(reservoirs):
    channels = ("time_min", "oxygen_umol", "carbon_dioxide_umol", "total_mass_g", "carbon_umol",
                "mass_residual_g", "carbon_residual_umol")
    return table(("Time (min)", "O₂ (µmol)", "CO₂ (µmol)", "Mass (g)", "Carbon (µmol C)", "Mass residual (g)",
                  "Carbon residual (µmol C)"), ([row[channel] for channel in channels] for row in reservoirs))


def worst(metrics):
    if not metrics:
        return None
    return max(metric["fraction_of_limit"] for metric in metrics.values())


def numerical_checks(verification):
    precision = []
    for name, case in verification["cases"].items():
        ladder = case["oracle_precision_ladder"]
        precision.append((name, case["rows_checked"], case["checked_windows"], case["panels"],
                          worst(ladder["40_vs_80_digits"]), worst(ladder["120_vs_80_digits"])))
    sampling = ((name, len(run["samples_requested"]), run["shared_rows_identical"], run["audited_windows"],
                 "Yes" if run["same_accepted_intervals"] else "No",
                 "Yes" if run["same_event_evidence"] else "No")
                for name, alternatives in verification["sampling_grid_independence"].items()
                for run in alternatives)
    refinement = ((name, level["subintervals_per_span"], level["checked_checkpoints"],
                   level["checked_windows"], level["quadrature_panels"], worst(level["maximum_errors"]))
                  for name, levels in verification["forcing_subsegmentation"].items() for level in levels)
    dims = verification["dimensions"]
    alternates = dims["unit_reexpression"]
    scale = ((case["factor"], case["rows_checked"], case["checked_windows"], worst(case["maximum_errors"]))
             for case in dims["uniform_amount_and_flux_scaling"])
    gauss = ((name, channel, value) for name, case in verification["cases"].items()
             for channel, value in case["max_local_gauss_disagreement"].items())
    return (
        "<h3>Independent oracle precision</h3>"
        "<p>The oracle integrates a reflected hexose donor independently of the simulator’s event replay. "
        "The table reports each comparison’s largest fraction of its allowed error.</p>" +
        table(("Fixture", "Rows", "Windows", "Panels", "40 vs 80 decimal digits", "120 vs 80 decimal digits"),
              precision) +
        "<h3>Output sampling</h3>" +
        table(("Fixture", "Requested samples", "Identical shared rows", "Audited windows",
               "Same advancement", "Same event evidence"), sampling) +
        "<h3>Identical forcing split externally</h3>" +
        table(("Fixture", "Subintervals per forcing span", "Checkpoints", "Windows", "Quadrature panels",
               "Worst fraction of limit"), refinement) +
        "<h3>Dimensional checks</h3>"
        f'<p>The independent oracle re-expressed {alternates["checked_rows"]} rows in '
        f'{esc(", ".join(alternates["units"]))}. Its worst fraction of limit was '
        f'{esc(fmt(worst(alternates["maximum_errors"])))}.</p>' +
        table(("Uniform amount and flux factor", "Rows", "Audited windows", "Worst fraction of limit"), scale) +
        detail("Largest local order-8 vs order-16 quadrature disagreements",
               table(("Fixture", "Quadrature channel", "Absolute difference in channel units"), gauss))
    )


def reviewed_numerics():
    return (
        "<h3>Independent stiffness cross-check</h3>"
        "<p>The independent numerical reviewer integrated the rapid hydrolysis case with SciPy Radau "
        "and BDF at relative tolerances 10⁻⁶, 10⁻⁸ and 10⁻¹⁰ and maximum steps of 1, 0.5 and 0.25 min. "
        "Over that forcing span k Δt = 80. The table gives maximum absolute stock error from a separately "
        "derived exponential solution divided by the unit floor plus absolute expected stock.</p>" +
        table(("Method", "First", "Second", "Third"),
              (("Radau", 7.0081e-8, 6.7446e-10, 4.0893e-12), ("BDF", 2.5066e-6, 6.1643e-8, 1.4037e-9))) +
        "<p>The analytic reference’s maximum error on this scale was 1.218 × 10⁻¹⁶. The reviewer "
        "independently reproduced all three frozen reference evidence files byte for byte and verified "
        "all 34 input blob hashes.</p>"
    )


def failures(verification):
    custody = verification["artifact_custody"]
    return (
        table(("Malformed request", "Disposition", "Diagnostic"),
              ((result["case"], result["status"], result["error"]) for result in verification["invalid_requests"])) +
        table(("CLI exercise", "Exit status"),
              ((label, custody[key]) for label, key in (
                  ("Invalid request", "validation_failure_exit"), ("Late numerical failure", "late_numerical_failure_exit"),
                  ("Unavailable publication destination", "publication_failure_exit")))) +
        table(("Replay and custody checks", "Observed result"),
              (("Same-runtime replay SHA-256", custody["same_runtime_replay_sha256"]),
               ("Prior artifact bytes preserved", custody["prior_artifact_bytes_preserved"]),
               ("No partial outputs", custody["no_partial_outputs"]))) +
        detail("Late numerical failure and last accepted checkpoint", json_block(custody["late_numerical_failure"]))
    )


def scope():
    return """
<h3>Declared model and balances</h3>
<p>One fruit retains sucrose, effective hexose, glucosyl repeat units and free water. Hydrolysis consumes water,
construction releases water, and both realized oxidation routes consume external O₂ and release CO₂ and water.
Maintenance has priority over paired construction and growth oxidation when the hexose donor is empty. Unmet
requests are diagnostic. Modeled dry mass is the summed mass of the declared carbohydrate constituents. It changes
with sucrose input, reaction water exchange and oxidation. Modeled fresh mass adds free water. The verifier derives
endpoint changes from the constituent stocks and compares them with independently integrated accepted transfers
and reaction rates. The fruit has no retained gas stocks. Its open fresh-mass budget credits O₂ uptake and debits CO₂
venting. The sealed oxidation test uses the same reaction trajectory and enlarges the accounting boundary to
include finite external O₂ and CO₂ reservoirs.</p>
<h3>Numerical operating envelope</h3>
<p>The declared request accepts up to 1,024 piecewise-constant forcing spans of at least 0.000001 min, with
a horizon of up to 10,000 min and up to 16,384 ordered output queries. Opening carbohydrate stocks each range
from 0 to 1,000,000 µmol and free water from 0 to 1,000 g. At 20 °C the base hydrolysis coefficient ranges from
0 to 1 min⁻¹, maintenance and construction requests each from 0 to 10,000 µmol/min, and growth oxidation from
0 to 10 µmol hexose per µmol repeat. The prescribed temperature range is 0–40 °C. Sucrose input ranges from 0 to
10,000 µmol/min, each one-way solvent flux from 0 to 16 g/min, and signed xylem exchange from −16 to 16 g/min.</p>
<p>The first free-water zero terminates an accepted trajectory. Tests cover interior contacts, forcing and
horizon ties, two ordered events with identical reported times, and a positive interior water minimum. For its exact
event decisions the Python reference uses rational input and authored mass values, with directed 160-digit
decimal enclosures where needed. A varying decreasing water crossing uses up to 192 bisections with a target
bracket width of 10⁻⁴⁴ min. A valid request can still encounter an uncertifiable sign, ordering or binary64
result. The diagnostic then retains the last accepted checkpoint. The published fixtures sample a bounded set
of conditions within the declared request limits.</p>
<h3>Biological assumptions and existing holds</h3>
<p>Opening stocks, exchange and temperature histories, the Q10 law, donor priority and idealized oxygen
availability are authored for this synthetic verification. No empirical calibration or fit was performed.
The effective hexose pool assumes equivalent
access to glucose and fructose, including lumped isomer conversion for construction. The repeat-only basis
omits the one H₂O equivalent of end groups per finite linear glucan chain and omits polymer water sorption.
Hydraulics, turgor, geometry, development and expansion, V27, oxygen limitation, downstream biochemistry and
whole-plant coupling are outside this model. Dry and fresh mass describe the declared constituents. Equivalence
to laboratory whole-fruit assays, cultivar parameters and predictive performance remain unvalidated.</p>
<p>All 23 registered cohorts are exposed and zero are blind. W4-75 remains without a qualified native
operator. W4-77 preserves partial A2-012 documentary evidence with complete full-fruit material closure held.
The W4-78 executable full-fruit reference and W4-79 full-fruit native module remain held. W4-80 remains a
bounded documentary eligibility audit with numerical and empirical acceptance pending. Original BIO,
A2-014, Twiggy paired-internode and exact-publication-run claims retain their holds.</p>
"""


def reference_report(trajectories, verification):
    cases = verification["cases"]
    statuses = Counter(trajectories[name]["status"] for name in cases)
    reservoirs = trajectories["sealed_oxidation_enlarged_boundary"]
    return {
        "trajectories": (
            f'<p>{len(cases)} audited requests, {sum(c["rows_checked"] for c in cases.values())} published rows. '
            f'{esc(", ".join(f"{n} {status}" for status, n in sorted(statuses.items())))}. '
            "The state plots join recorded points. Ordered rows preserve separate mathematical instants "
            "when the displayed binary64 minute coincides.</p>" +
            "".join(case_report(name, trajectories[name], cases[name]) for name in cases)),
        "budgets": (
            "<p>Each row gives the window with the highest error relative to its limit for that fixture "
            "and balance. The independent integral includes the relevant solvent, reaction and gas "
            "contributions. A dry opening has no elapsed balance window.</p>" + budget_table(cases) +
            "<h3>Sealed oxidation with enclosing gas reservoirs</h3>" +
            reservoir_table(reservoirs)),
        "numerics": numerical_checks(verification),
        "failures": failures(verification),
    }


def report_link(path):
    return link(path, posixpath.relpath(path, REPORT))


def native_report(manifest, trajectories, verification):
    results = []
    failures = []
    for compiler, build in manifest["builds"].items():
        run = verification["builds"][compiler]
        rows = []
        for case, checked in run["cases"].items():
            native = trajectories[compiler][case]
            rows.append((case, native["status"], native["rows"][-1]["time_min"], checked["rows_checked"],
                         checked["events_checked"], checked["checked_windows"], worst(checked["metrics"]),
                         worst(checked["python_reference_metrics"])))
        results.append(
            f"<h3>{esc(compiler)}</h3>"
            f'<p>{run["cli_processes"]} CLI invocations and {run["same_runtime_byte_replay_cases"]} '
            'successful same-build byte replays.</p>' + detail("Executed build fingerprint", json_block(build)) +
            table(("Fixture", "Disposition", "Final time (min)", "Compared rows", "Events", "Budget windows",
                   "Worst independent check / limit", "Worst reference error / limit"), rows) +
            detail("Native event certificates and independent time witnesses",
                   json_block({case: checked["event_witnesses"] for case, checked in run["cases"].items()
                               if checked["event_witnesses"]})) +
            detail("Independent native stock-change budgets", budget_table(run["cases"])) +
            detail("Sealed oxidation with enclosing gas reservoirs",
                   reservoir_table(trajectories[compiler]["sealed_oxidation_enlarged_boundary"])) +
            detail("Sampling-grid parity", json_block(run["sampling_grid_independence"])) +
            detail("Dimensional checks", json_block(run["dimensions"]))
        )
        failures.append(
            f"<h3>{esc(compiler)}</h3>" + detail("Invalid requests", json_block(run["invalid_requests"])) +
            detail("Deliberate failures and artifact custody", json_block(run["artifact_custody"]))
        )
    cross = []
    for pair in verification["compiler_parity"]:
        matches = sum(case["identical_parsed_rows"] for case in pair["cases"].values())
        largest = max(worst(case["maximum_errors"]) for case in pair["cases"].values())
        cross.append((" and ".join(pair["builds"]), pair["comparisons"], pair["rows_checked"], matches, largest))
    if cross:
        results.append("<h3>Cross-build comparisons</h3>" +
                       table(("Build pair", "Fixtures", "Rows", "Fixtures with identical parsed rows",
                              "Worst error / limit"), cross))
    native_hashes = [run["successful_trace_sha256"] for run in verification["builds"].values()]
    if native_hashes and all(hashes == native_hashes[0] for hashes in native_hashes):
        results.append(f"<p>All {len(native_hashes[0])} nominal raw result hashes matched across "
                       f"{len(native_hashes)} builds.</p>")
    results.append(
        "<h3>Independent native reviews</h3>"
        "<p>The independent numerical review checked 300 nominal rows and 297 endpoint windows across the three builds. "
        "Its largest recomputed budget error consumed 3.548 × 10⁻⁶ of the allowed bound. Each build also passed "
        "14 supplemental numerical cases spanning 71 rows.</p>"
        "<p>Each Release build passed 209 registered checks and 100 independent CLI probes. Each also passed "
        "45 legacy regressions with zero skips, covering 1,572 frozen daily trajectory hashes. All 93 C API export "
        "ordinal/name pairs matched the accepted baseline. The targeted AddressSanitizer suite passed 22 checks. "
        f'{report_link("docs/science/W4_DERIVED_FRUIT_NATIVE_NUMERICAL_REVIEW.md")} · '
        f'{report_link("docs/science/W4_DERIVED_FRUIT_NATIVE_ENGINEERING_REVIEW.md")}</p>'
    )
    return (
        ("Native parity", "<p>Each compiler’s native traces are compared with the frozen reference. "
         "The comparison covers constituent states, projections, accepted fluxes, sided rates, "
         "cumulative transfers, independent stock-change budgets and the ordered event stream. "
         "The independent check column includes certified event-bracket widths alongside numerical errors.</p>"
         + "".join(results)),
        ("Native failures", "".join(failures)),
    )


def release_custody(manifest, reference_manifest, native_manifest):
    groups = []
    for role, pin in manifest["pins"].items():
        files = "".join(f"<li>{report_link(path)} <code>{esc(sha)}</code></li>" for path, sha in pin["sha256"].items())
        groups.append(detail(f'{role.replace("_", " ")} · {pin["revision"]}', f"<ul>{files}</ul>"))
    return (
        "<p>Open the evidence next to the report in the repository checkout. "
        f'{report_link(REPORT + "/manifest.json")} · {report_link(REPORT + "/outputs.json")} · '
        f'{report_link("docs/science/W4_DERIVED_FRUIT_REPORT.md")}</p>'
        "<p>The recorded Git revision identifies the build-time bytes of shared files. The links open the "
        "corresponding files in this checkout.</p>"
        + "".join(groups)
        + detail("Reference input and output pins", json_block(reference_manifest))
        + detail("Native builds, input pins and output hashes", json_block(native_manifest))
        + "<h3>Reproduce the HTML</h3>"
        "<pre>python -B -m research.wave4.derived_fruit.report --check\n"
        "python -B -m research.wave4.derived_fruit.report --output NEW_REPORT.html</pre>"
    )


def render(title, admission, manifest, trajectories, verification, native_sections=(), custody=None):
    reference = reference_report(trajectories, verification)
    sections = [
        ("Scope", scope()), ("Trajectories", reference["trajectories"]), ("Balances", reference["budgets"]),
        ("Numerics", reference["numerics"] + (reviewed_numerics() if native_sections else "")),
        ("Reference failures", reference["failures"]),
        *native_sections, ("Evidence custody", custody or json_block(manifest)),
    ]
    nav = " ".join(link(label, "#" + label.lower().replace(" ", "-")) for label, _ in sections)
    body = "".join(f'<section id="{label.lower().replace(" ", "-")}"><h2>{esc(label)}</h2>{html}</section>'
                   for label, html in sections)
    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{esc(title)}</title><style>{STYLE}</style></head>"
        f'<body><header><div class="wrap"><h1>{esc(title)}</h1><p>{esc(admission)}</p>'
        f'<nav aria-label="Report sections">{nav}</nav></div></header>'
        f"<main>{body}</main></body></html>\n"
    ).encode("utf-8")
