"""Render and check the W4 prescribed topology report from reviewed Git artifacts."""

import argparse
import hashlib
from html import escape
import json
import math
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = PurePosixPath("examples/research/development_topology")
REPORT = EXAMPLES / "report"
RESULT_SCHEMA = "cropsim.prescribed_architecture.result.v1"
EXIT_KINDS = ("aborted", "shed", "removed", "harvested")
SHA = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
SERIES = (
    ("planned_capacity", "Planned capacity", "#6a594b", "8 5"),
    ("appeared_positions", "Appeared positions", "#5d51a8", "5 4"),
    ("known_lifetime_set", "Known lifetime set", "#175e94", "7 3"),
    ("standing", "Known standing fruit", "#156446", ""),
    ("known_exits", "Known post-set exits", "#ac4529", "2 4"),
)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def digest(data):
    return {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def load_json(data, label):
    def pairs(fields):
        value = {}
        for key, entry in fields:
            require(key not in value, f"Duplicate JSON key in {label}: {key}")
            value[key] = entry
        return value

    def reject_number(token):
        raise ValueError(f"Nonfinite JSON value in {label}: {token}")

    def checked_float(token):
        value = float(token)
        require(math.isfinite(value), f"Nonfinite JSON value in {label}: {token}")
        return value

    return json.loads(data, object_pairs_hook=pairs, parse_float=checked_float, parse_constant=reject_number)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()


def git(root, *args):
    return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                          check=True, capture_output=True, timeout=30).stdout


def pinned_file(root, record, *, checkout=True):
    name, revision = record["path"], record["revision"]
    path = PurePosixPath(name)
    require(path.parts and path.as_posix() == name and not path.is_absolute()
            and ".." not in path.parts and "\\" not in name and ":" not in name,
            f"Invalid repository path {name!r}")
    require(REVISION.fullmatch(revision) and SHA.fullmatch(record["sha256"]),
            f"Malformed artifact pin for {name}")
    git(root, "merge-base", "--is-ancestor", revision, "HEAD")
    data = git(root, "cat-file", "blob", f"{revision}^{{commit}}:{name}")
    require(digest(data) == {key: record[key] for key in ("size_bytes", "sha256")},
            f"Pinned revision has different bytes for {name}")
    if checkout:
        target = root.joinpath(*path.parts)
        require(target.resolve().is_relative_to(root.resolve()) and target.read_bytes() == data,
                f"Working-tree artifact does not match the reviewed pin {name}")
    return data


def exit_count(row, key):
    exits = row[key]
    require(set(exits) == set(EXIT_KINDS) and all(type(value) is int and value >= 0 for value in exits.values()),
            f"Invalid exit count field {key}")
    return sum(exits.values())


def ledger_checks(case, result):
    require(result["schema"] == RESULT_SCHEMA
            and all(result[name] == case[name] for name in ("scenario_id", "start_day", "end_day")),
            "Result discriminator or case identity differs")
    history = result["history"]
    require(history == case["opening"]["history"] and history in {"complete", "partial"},
            "Opening history scope differs")
    start, end = result["start_day"], result["end_day"]
    daily = result["daily"]
    require(result["opening"]["day"] is None and [row["day"] for row in daily] == list(range(start, end + 1)),
            "Daily result does not cover the declared run")
    all_events = [(phase, event) for phase, inputs in (("opening", case["opening"]["events"]), ("run", case["events"]))
                  for event in sorted(inputs, key=lambda event: (event["day"], event["order"]))]
    ledger = result["ledger"]
    require(len(ledger) == len(all_events)
            and all(row["phase"] == phase and all(row[key] == value for key, value in event.items())
                    for row, (phase, event) in zip(ledger, all_events)),
            "Accepted ledger does not match the ordered prescribed events")

    opening = result["opening"]
    events_by_day = {row["day"]: [] for row in daily}
    for phase, event in all_events:
        if phase == "run":
            events_by_day[event["day"]].append(event["kind"])
    set_events = 0
    exits = dict.fromkeys(EXIT_KINDS, 0)
    exit_names = {"abort": "aborted", "shed": "shed", "remove": "removed", "harvest": "harvested"}
    for row in [opening, *daily]:
        if row["day"] is not None:
            for kind in events_by_day[row["day"]]:
                if kind == "set":
                    set_events += 1
                elif kind in exit_names:
                    exits[exit_names[kind]] += 1
        counts = [value for key, value in row.items()
                  if key not in {"day", "opening_known_exits", "run_exits", "lifetime_set", "lifetime_exits"}]
        require(all(type(value) is int and value >= 0 for value in counts), "Daily summary count is invalid")
        opening_exits = exit_count(row, "opening_known_exits")
        run_exits = exit_count(row, "run_exits")
        standing, issued = row["standing"], row["known_lifetime_set"]
        require(
            row["opening_standing"] == opening["standing"]
            and row["opening_known_exits"] == opening["opening_known_exits"]
            and row["run_set"] == set_events and row["run_exits"] == exits
            and row["planned_capacity"] == len(case["inventory"]["positions"])
            and standing == row["attached_green"] + row["attached_ripe"]
            and row["planned_capacity"] == row["appeared_positions"] + row["planned_positions"] + row["unknown_positions"]
            and row["never_issued"] == row["planned_positions"] + row["buds"] + row["flowers"] + row["floral_aborted"]
            and row["appeared_positions"] == row["buds"] + row["flowers"] + row["floral_aborted"] + issued
            and row["planned_capacity"] == row["never_issued"] + issued + row["unknown_positions"]
            and row["opening_standing"] + row["run_set"] == standing + run_exits
            and issued == standing + opening_exits + run_exits,
            f"Inventory or event accounting differs at {case['scenario_id']} day {row['day']}",
        )
        if history == "complete":
            require(type(row["lifetime_set"]) is int and row["lifetime_set"] == issued
                    and row["lifetime_set"] == standing + exit_count(row, "lifetime_exits")
                    and row["lifetime_exits"] == {
                        kind: row["opening_known_exits"][kind] + row["run_exits"][kind] for kind in EXIT_KINDS
                    }, "Complete lifetime ledger differs")
        else:
            require(row["lifetime_set"] is None and row["lifetime_exits"] is None,
                    "Partial history publishes complete lifetime totals")
    return len(daily) + 1


def cell(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return escape(format(value, ".8g"))
    return escape(str(value))


def table(headers, rows, caption):
    columns = "".join(f'<th scope="col">{cell(name)}</th>' for name in headers)
    contents = []
    for row in rows:
        first, *rest = row
        values = "".join(f"<td>{cell(value)}</td>" for value in rest)
        contents.append(f'<tr><th scope="row">{cell(first)}</th>{values}</tr>')
    return (f'<div class="table-wrap"><table><caption>{cell(caption)}</caption>'
            f'<thead><tr>{columns}</tr></thead><tbody>{"".join(contents)}</tbody></table></div>')


def graph(case, index):
    title = f"{case['scenario_id']} daily counts"
    rows = [{**row, "known_exits": sum(row["opening_known_exits"].values()) + sum(row["run_exits"].values())}
            for row in case["daily"]]
    first, last = rows[0]["day"], rows[-1]["day"]
    max_count = max(1, rows[0]["planned_capacity"])
    left, top, width, height = 50, 18, 655, 170

    def px(day):
        return left + width * (day - first) / max(1, last - first)

    def py(count):
        return top + height * (1 - count / max_count)

    ticks = sorted({round(max_count * step / 4) for step in range(5)})
    grid = "".join(
        f'<path class="grid" d="M {left} {py(tick):.2f} h {width}"/>'
        f'<text x="{left - 7}" y="{py(tick) + 4:.2f}" text-anchor="end">{tick}</text>'
        for tick in ticks
    )
    x_ticks = sorted({round(first + (last - first) * step / 5) for step in range(6)})
    x_labels = "".join(
        f'<text x="{px(tick):.2f}" y="{top + height + 18}" text-anchor="middle">{tick}</text>'
        for tick in x_ticks
    )
    paths, legend = [], []
    for key, label, colour, dashed in SERIES:
        coords = f"M {px(first):.2f} {py(rows[0][key]):.2f}"
        for row in rows[1:]:
            coords += f" H {px(row['day']):.2f} V {py(row[key]):.2f}"
        # Mark the final observation even for a single-day trajectory.
        dash = f' stroke-dasharray="{dashed}"' if dashed else ""
        paths.append(f'<path d="{coords}" fill="none" stroke="{colour}" stroke-width="2.4"{dash}/>'
                     f'<circle cx="{px(last):.2f}" cy="{py(rows[-1][key]):.2f}" r="2.5" fill="{colour}"/>')
        legend.append(f'<li><span style="color:{colour}">{"┄" if dashed else "━"}</span> {label}</li>')
    chart = (f'<svg viewBox="0 0 730 233" role="img" aria-labelledby="chart-{index}">'
             f'<title id="chart-{index}">{cell(title)}</title>'
             f'<desc>Daily closing counts per plant against scenario day. A data table follows.</desc>'
             f'{grid}{x_labels}{"".join(paths)}'
             f'<text x="{left + width / 2:.2f}" y="{top + height + 38}" text-anchor="middle">Scenario day</text></svg>')
    values = table(("Day", *(label for _, label, _, _ in SERIES)),
                   [[row["day"], *(row[key] for key, _, _, _ in SERIES)] for row in rows],
                   "Daily closing counts per plant")
    return (f'<figure><figcaption>{cell(title)}</figcaption>{chart}'
            f'<ul class="legend">{"".join(legend)}</ul>'
            f'<details><summary>Daily chart data</summary>{values}</details></figure>')


def closing_table(cases):
    rows = []
    for entry in cases:
        result = entry["result"]
        end = result["daily"][-1]
        rows.append((result["scenario_id"], result["history"], end["planned_capacity"], end["appeared_positions"],
                     end["known_lifetime_set"], end["attached_green"], end["attached_ripe"], end["standing"],
                     end["run_set"], exit_count(end, "run_exits"), exit_count(end, "opening_known_exits"),
                     end["unknown_positions"], entry["checked_boundaries"]))
    return table(("Scenario", "History", "Capacity", "Appeared", "Known set", "Green", "Ripe", "Known standing",
                  "Run set", "Run exits", "Known opening exits", "Unknown", "Checked boundaries"),
                 rows, "Final counts per plant and checked accounting boundaries")


def control_text(cases):
    final = {case["result"]["scenario_id"]: case["result"]["daily"][-1] for case in cases}
    one, two, removed = (final[name] for name in ("one-set", "two-retained", "one-removed"))
    require(one["planned_capacity"] == two["planned_capacity"] == removed["planned_capacity"]
            and one["known_lifetime_set"] != two["known_lifetime_set"]
            and two["known_lifetime_set"] == removed["known_lifetime_set"] and two["standing"] != removed["standing"],
            "Synthetic controls do not isolate set and retention")
    big = final["synthetic-capacity-85"]
    require(big["planned_capacity"] > 64, "Synthetic capacity scenario no longer exceeds the legacy cap")
    partial = final["partial-opening"]
    return f"""
<p>The controls with {cell(one['planned_capacity'])} positions issue {cell(one['known_lifetime_set'])} or {cell(two['known_lifetime_set'])}
fruit at fixed capacity. At equal set of {cell(two['known_lifetime_set'])}, the retention controls
close with {cell(two['standing'])} or {cell(removed['standing'])} standing fruit.
The larger synthetic schedule declares {cell(big['planned_capacity'])} positions and closes with
{cell(big['standing'])} standing fruit. Its inventory and timing are authored examples.</p>
<p>The partial history closes with {cell(partial['standing'])} known standing fruit and
{cell(partial['unknown_positions'])} unknown position. For its declared cohort, standing is therefore
between {cell(partial['standing'])} and {cell(partial['standing'] + partial['unknown_positions'])} fruit.
The missing position state remains unresolved.</p>
"""


def disposition_table(cases):
    rows = []
    for case in cases:
        result = case["result"]
        end = result["daily"][-1]
        rows.append((result["scenario_id"], *(end["run_exits"][kind] for kind in EXIT_KINDS),
                     end["floral_aborted"], end["lifetime_set"]))
    return table(("Scenario", "Run aborted", "Run shed", "Run removed", "Run harvested",
                  "Known pre-set floral abortions", "Complete lifetime set"),
                 rows, "Terminal fruit outcomes and flowering loss at the closing boundary")


def retained_section(evidence):
    rows = []
    for row in evidence["primary_crossings"]:
        rows.append((row["group"], row["plants"], row["observed_median"],
                     " / ".join(map(str, row["issued_previous_sampling_next_midnight"])),
                     row["next_midnight_median_excess"], row["eventual_capacity"], row["eventual_median_excess"],
                     f"{row['component_only_plants']} / {cell(row['component_only_next_midnight_median_excess'])}"))
    for row in evidence["component_only_additional_crossings"]:
        rows.append((row["group"], row["primary_plants"], None,
                     " / ".join(map(str, row["issued_previous_sampling_next_midnight"])),
                     None, row["eventual_capacity"], None,
                     f"{row['component_only_plants']} / {cell(row['component_only_next_midnight_median_excess'])}"))
    population = evidence["populations"]
    exposed = evidence["exposure"]
    data = table(("Group", "Primary plants", "Median standing", "Issued previous / sample / next midnight",
                  "Next-midnight excess", "Eventual capacity", "Eventual excess",
                  "Component-only plants / excess"), rows, "Retained high-DLI standing-count mismatches")
    return f"""
<h2 id="retained">Retained dwarf standing-count evidence</h2>
<p>A separate reconstruction checked {cell(evidence['native_readback']['snapshot_count'])} saved snapshots and the raw 4TU crop and climate rows. The
legacy inventory contains eight possible trusses of eight positions. Its eventual ceiling is 64 fruit per plant.
The dated issued ceilings are read directly from the saved graph. Standing medians exceed both ceilings in
the three primary groups. Group labels preserve archive folder, sampling date and stage. Stage IV records the
population milestone for initial harvest in the source study.</p>
{data}
<p>{cell(population['stage_i_initialization_only'])} Stage-I rows remain initialization-only.
The chronology withholds {cell(population['stage_v_chronology_exclusion_plants'])} Stage-V plants
and the primary count excludes {cell(population['reported_count_disagreements'])} rows with inconsistent totals.
Primary chronology has {cell(population['primary_count']['plants'])} plants across {cell(population['primary_count']['groups'])} groups,
including {cell(population['primary_count']['high_dli_plants'])} plants in {cell(population['primary_count']['high_dli_groups'])} high-DLI groups.
The component-only population has {cell(population['component_only']['plants'])} plants across
{cell(population['component_only']['groups'])} groups, including {cell(population['component_only']['high_dli_plants'])} plants
in {cell(population['component_only']['high_dli_groups'])} high-DLI groups. All {cell(exposed['exposed_cohorts'])} registered cohorts
are exposed and {cell(exposed['new_blind_cohorts'])} are newly blind.</p>
<p>The count evidence bounds required fruit issuance by the sampled date. It leaves initialization, branching,
truss appearance, set and retention effects unidentified.
<a href="../../../../docs/science/W4_DEVELOPMENT_TOPOLOGY_EVIDENCE.md">Audit, sources and population rules</a></p>
"""


STYLE = """
:root { color-scheme: light; font-family: system-ui, sans-serif; color: #172d29; background: #f0f3ed; }
* { box-sizing: border-box; }
body { margin: 0; line-height: 1.6; }
main { margin: auto; max-width: 76rem; padding: 2rem clamp(1rem, 3vw, 3.5rem) 4rem; }
header { padding: clamp(1.3rem, 4vw, 3rem); color: #f4fbef; background: #173c34; border-radius: 12px; }
h1 { margin: 0; font-size: clamp(1.95rem, 5vw, 3.45rem); line-height: 1.12; letter-spacing: -.025em; }
header p { max-width: 64ch; margin: .8rem 0 0; color: #e2eee8; }
nav { display: flex; gap: .55rem 1.1rem; flex-wrap: wrap; margin: 1rem 0 1.6rem; font-size: .92rem; }
a { color: #215b49; text-decoration-thickness: .075em; text-underline-offset: .15em; }
a:focus-visible, summary:focus-visible { outline: 2px solid #295dbe; outline-offset: 3px; }
section { margin: 2rem 0; }
h2 { line-height: 1.2; margin-bottom: .65rem; font-size: clamp(1.42rem, 3.5vw, 2rem); }
h3 { line-height: 1.3; }
p { max-width: 78ch; }
figure { margin: 1.25rem 0; padding: 1rem clamp(.8rem, 2vw, 1.4rem); background: #fbfcf9;
         border: 1px solid #c6d3cb; border-radius: 8px; }
figcaption { font-weight: 650; }
svg { display: block; width: min(100%, 56rem); height: auto; margin: 1rem auto 0; }
svg text { fill: #31453d; font-size: 13px; font-family: system-ui, sans-serif; }
.grid { stroke: #d7dfd8; stroke-width: 1; }
.legend { display: flex; flex-wrap: wrap; gap: .3rem 1.2rem; padding: 0; list-style: none;
          justify-content: center; font-size: .85rem; margin: 0 0 .9rem; }
.legend span { font-weight: 700; }
summary { width: fit-content; color: #215b49; cursor: pointer; font-weight: 600; }
.table-wrap { overflow-x: auto; margin: .85rem 0 1.2rem; }
table { border-collapse: collapse; width: 100%; text-align: left; font-size: .9rem;
        background: #fbfcf9; font-variant-numeric: tabular-nums; }
caption { text-align: left; padding: .35rem 0; font-weight: 650; }
thead { background: #dfece4; }
th, td { padding: .55rem .65rem; border-bottom: 1px solid #d5dfd9; vertical-align: top; }
tbody th { font-weight: 590; }
.hash { font-family: ui-monospace, monospace; overflow-wrap: anywhere; }
pre { overflow-x: auto; padding: .9rem; border: 1px solid #c6d3cb; background: #fbfcf9; border-radius: 6px; }
code { font-family: ui-monospace, monospace; font-size: .92em; }
@media print { body { background: white; } section { break-inside: auto; }
               figure { break-inside: avoid; } header { color: #172d29; background: white; }
               header p { color: inherit; } }
"""


def repo_href(path):
    return "../../../../" + quote(path, safe="/")


def custody_section(pins, evidence, commands):
    rows = [(label, pin["path"], pin["revision"], pin["sha256"]) for label, pin in pins]
    custody = table(("Artifact", "Repository file", "Pinned Git revision", "SHA-256"), rows,
                    "Publication inputs from verified Git blobs")
    sources = table(("File", "Bytes", "SHA-256"),
                    [(name, record["size_bytes"], record["sha256"])
                     for name, record in sorted(evidence["provenance"]["source_files"].items())],
                    "Retained 4TU source identities")
    blocks = "".join(f"<h3>{cell(label)}</h3><pre><code>{cell(command)}</code></pre>"
                     for label, command in commands.items())
    links = "".join(f'<li><a href="{repo_href(pin["path"])}">{cell(label)}</a></li>' for label, pin in pins
                    if label in {"Contract", "Evidence audit", "Reference verification", "Native verification"})
    return f"""
<h2 id="reproduce">Provenance and reproduction</h2>
<p>All paths below are relative to the software repository. Report generation verifies the exact source
revision for each Git artifact and working-tree bytes for current inputs. The private build source
pins identify historical Git blobs from the exact tested tree. A non-shallow clone retaining the reviewed revisions
can regenerate this report. The external dwarf replay additionally needs the retained 4TU archive and saved runs.</p>
<ul>{links}<li><a href="inputs.json">Publication input pins</a></li>
<li><a href="manifest.json">Rendered file receipt</a></li></ul>
{blocks}
<details><summary>Git artifact and source hashes</summary>{custody}{sources}</details>
"""


def render(cases, failures, evidence, pins, commands, native_receipt):
    charts = "".join(graph(case["result"], index) for index, case in enumerate(cases, 1) if case["chart"])
    boundaries = sum(case["checked_boundaries"] for case in cases)
    events = sum(len(case["result"]["ledger"]) for case in cases)
    failure_data = table(("Case", "Category", "Reference", "Native", "Result preservation"),
                         [(row["case"], row["category"], row["reference"], row["native"], row["preservation"])
                          for row in failures], "Invalid scenarios exercised against both engines")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Prescribed plant architecture and fruit lifecycle</title>
<style>{STYLE}</style>
</head>
<body><main>
<header>
<h1>Prescribed plant architecture and fruit lifecycle</h1>
<p>Reference and private native replay of declared plant inventories and dated fruit events, with a separate
audit of retained dwarf-tomato standing counts.</p>
</header>
<nav aria-label="Report contents">
<a href="#results">Prescribed results</a><a href="#accounting">Accounting</a>
<a href="#invalid">Invalid scenarios</a><a href="#retained">Retained evidence</a>
<a href="#scope">Predictive admission</a><a href="#reproduce">Reproduce</a>
</nav>
<section>
<h2 id="results">Prescribed scenario results</h2>
<p>The same synthetic schedules ran against the independent Python reference and the private C++ entry.
The report compared the full parsed results for {len(cases)} published cases, including identities,
ordered events, snapshots and both state censuses. This verifies replay under the declared schedules.
Shared CLI registration and integrated regression are separate acceptance steps.</p>
<p>Private native compiler <code>{cell(native_receipt['compiler'])}</code>. Tested binary SHA-256
<code class="hash">{cell(native_receipt['binary_sha256'])}</code>.</p>
{closing_table(cases)}
{control_text(cases)}
<p>Capacity counts every declared position, whatever its current state. Appeared positions include known floral and post-set states.
Standing counts green and ripe fruit still attached. Known exits combine the opening known exits
and the post-set exits recorded during the run.</p>
{charts}
</section>
<section>
<h2 id="accounting">Inventory and event accounting</h2>
<p>The report checked {boundaries} opening and daily accounting boundaries against the declared position
inventories and the {events} accepted opening and run ledger rows across the published cases.</p>
<ul>
<li>Standing fruit equals attached green plus attached ripe fruit.</li>
<li>Capacity equals known never-issued positions plus known lifetime set plus unknown positions.</li>
<li>Opening standing plus in-run set equals standing plus in-run post-set exits.</li>
<li>For complete declared history, lifetime set equals standing plus all post-set exits.</li>
</ul>
<p>Pre-set floral abortion contributes to never-issued positions. Post-set exits remain separate
as abortion, shedding, removal and harvest. Partial opening history carries known opening stock
and exits into the run ledger. Complete lifetime set and exit totals remain null in that mode.</p>
{disposition_table(cases)}
</section>
<section>
<h2 id="invalid">Invalid scenario results</h2>
<p>{len(failures)} recorded invalid cases exercised parser, domain, graph, opening or event rules.
Both engines preserved the last-good result. Each private native rejection also left an absent output absent,
emitted no stdout result and left no temporary result file.</p>
<details><summary>Failure matrix</summary>{failure_data}</details>
</section>
<section>{retained_section(evidence)}</section>
<section>
<h2 id="scope">Predictive admission</h2>
<p>The synthetic schedules prescribe opening states and event timing, including any capacity above 64.
Replay and inventory identities verify implementation behavior conditional on those inputs.
An independent empirical prediction requires cultivar-linked opening shoot and node identity, sowing,
emergence and transplant dates, continuous environmental drivers, and tagged plant, shoot, node,
truss and fruit histories of appearance, anthesis, set, ripening, loss and harvest. Those observations
need a matched census definition and aligned sampling boundaries. Independent measured timelines must be
withheld from schedule construction, model selection and parameter estimation.
Aggregate counts and unrelated source histories cannot reconstruct the tagged trajectories.</p>
<p>The retained count comparison supplies a retrospective transfer bound. Predictive cultivar phenology,
default-profile correction, W4-75 and the original BIO criteria retain their existing dispositions.</p>
</section>
<section>{custody_section(pins, evidence, commands)}</section>
</main></body></html>
""".encode()


def outcome_status(row):
    require(type(row["exit_code"]) is int and row["exit_code"] != 0
            and row["last_good_preserved"] is True and isinstance(row["diagnostic"], str)
            and bool(row["diagnostic"].strip()), "Invalid-case evidence lacks rejection or preservation")
    return f"Rejected · exit {row['exit_code']}"


def failure_rows(reference, native):
    reference_cases = reference["invalid_cases"]
    native_cases = native["invalid_cases"]
    require(reference_cases.keys() == native_cases.keys(), "Reference/native invalid-case inventories differ")
    rows = []
    for case_id, ref in sorted(reference_cases.items()):
        observed = native_cases[case_id]
        require(SHA.fullmatch(ref["input_sha256"]) and ref["input_sha256"] == observed["input_sha256"],
                f"Reference/native invalid scenario inputs differ for {case_id}")
        require(isinstance(ref["expected"], str) and ref["expected"] == observed["expected_context"],
                f"Failure category differs for {case_id}")
        require(all(observed[field] is True for field in ("absent_target_preserved", "stdout_empty", "temporary_files_absent")),
                f"Native failure publication evidence is incomplete for {case_id}")
        rows.append({"case": case_id, "category": ref["expected"], "reference": outcome_status(ref),
                     "native": outcome_status(observed), "preservation": "Both engines preserved the file"})
    return rows


def checked_result_pin(record, receipt, engine):
    require(receipt["result"] == record["path"] and receipt["output_sha256"] == record["sha256"],
            f"{engine} result pin disagrees with engine receipt for {record['path']}")


def generate(root, input_bytes):
    manifest = load_json(input_bytes, "publication inputs")
    require(manifest["schema_version"] == 1, "Unsupported report input manifest")
    pins = []
    evidence_records = {}

    def read(record, label):
        pins.append((label, record))
        return pinned_file(root, record)

    for label, pin in manifest["artifacts"].items():
        evidence_records[label] = read(pin, label)
    evidence = load_json(evidence_records["Evidence audit"], "retained evidence")
    reference_receipt = load_json(evidence_records["Reference verification"], "reference receipt")
    native_receipt = load_json(evidence_records["Native verification"], "native receipt")
    require(reference_receipt["implementation_revision"] == manifest["artifacts"]["Reference implementation"]["revision"],
            "Reference implementation revision differs from its receipt")
    require(native_receipt["schema"] == "cropsim.prescribed_architecture.native_receipt.v1"
            and native_receipt["build_scope"] == "private-harness",
            "Expected a verified private native receipt")
    require(SHA.fullmatch(native_receipt["binary_sha256"]) and native_receipt["compiler"],
            "Private native build identity is missing")
    require(reference_receipt["contract_revision"] == manifest["artifacts"]["Contract"]["revision"],
            "Reference receipt identifies a different contract")
    require(native_receipt["reference_revision"] == reference_receipt["implementation_revision"]
            and all(native_receipt[field] == reference_receipt[field] for field in ("contract_revision", "fixture_revision")),
            "Reference and native verification identify different dependency revisions")
    private_sources = manifest["private_native_sources"]
    require({pin["path"]: pin["sha256"] for pin in private_sources.values()} == native_receipt["source_sha256"],
            "Private native source inventory differs from the tested receipt")
    for label, pin in private_sources.items():
        require(pin["revision"] == native_receipt["implementation_revision"],
                f"Native source revision differs from the native receipt for {pin['path']}")
        pinned_file(root, pin, checkout=False)
        pins.append((label, pin))
    require(manifest["artifacts"]["Native parity harness"]["sha256"] == native_receipt["harness_sha256"],
            "Native parity harness pin differs from the native receipt")
    cases, used = [], set()
    for entry in manifest["cases"]:
        case_id = entry["id"]
        ref = reference_receipt["valid_cases"][case_id]
        native_case = native_receipt["valid_cases"][case_id]
        checked_result_pin(entry["reference"], ref, "Reference")
        checked_result_pin(entry["native"], native_case, "Native")
        require(entry["scenario"]["sha256"] == ref["input_sha256"] == native_case["input_sha256"],
                f"Scenario pin disagrees with engine receipts for {case_id}")
        require(ref["scenario"] == entry["scenario"]["path"] and ref["oracle"] == entry["oracle"]["path"]
                and ref["oracle_sha256"] == entry["oracle"]["sha256"]
                and ref["independent_check"] == "pass" and ref["replay"] == "byte-identical"
                and ref["shuffled_replay"] == "parsed-equal", f"Reference verification is incomplete for {case_id}")
        require(native_case["oracle"] == ref["oracle"] and native_case["scenario"] == ref["scenario"]
                and native_case["reference_output_sha256"] == ref["output_sha256"]
                and native_case["independent_check"] == "pass" and native_case["replay"] == "byte-identical"
                and all(native_case[field] == "parsed-equal" for field in
                        ("reference_parity", "shuffled_replay", "stdout_parity")),
                f"Native verification is incomplete for {case_id}")
        oracle = load_json(read(entry["oracle"], f"{case_id} hand oracle"), "oracle")
        require(oracle["scenario_id"] == case_id, "Hand oracle references a different scenario")
        scenario = load_json(read(entry["scenario"], f"{case_id} schedule"), "scenario")
        reference = load_json(read(entry["reference"], f"{entry['id']} reference result"), "reference result")
        native = load_json(read(entry["native"], f"{entry['id']} native result"), "native result")
        require(entry["id"] == scenario["scenario_id"] and entry["id"] not in used
                and type(entry["chart"]) is bool, "Invalid or duplicate scenario receipt")
        require(json_bytes(reference) == json_bytes(native), f"Reference/native result differs for {entry['id']}")
        checked = ledger_checks(scenario, reference)
        cases.append({"result": reference, "checked_boundaries": checked, "chart": entry["chart"]})
        used.add(entry["id"])
    require(used == set(reference_receipt["valid_cases"]) == set(native_receipt["valid_cases"])
            and any(case["chart"] for case in cases), "Publication case inventory differs from the engine receipts")
    failures = failure_rows(reference_receipt, native_receipt)
    require(failures, "Publication contains no recorded invalid-case outcomes")
    commands = {**manifest["commands"],
                "Build the private native entry": native_receipt["commands"]["build"],
                "Run a native scenario": native_receipt["commands"]["run"],
                "Replay the full native parity matrix": native_receipt["commands"]["verify"]}
    page = render(cases, failures, evidence, pins, commands, native_receipt)
    receipt = {"schema_version": 1, "publication_inputs": digest(input_bytes),
               "report_program": digest(Path(__file__).read_bytes()),
               "outputs": {"index.html": digest(page)}}
    return {"index.html": page, "manifest.json": json_bytes(receipt)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--out", type=Path, help="New report output directory")
    modes.add_argument("--check", action="store_true", help="Compare tracked report bytes without writing")
    parser.add_argument("--inputs", type=Path, default=ROOT / REPORT / "inputs.json")
    args = parser.parse_args()
    try:
        payload = generate(ROOT, args.inputs.read_bytes())
        if args.check:
            for name, data in payload.items():
                require((ROOT / REPORT / name).read_bytes() == data, f"Published {name} is stale")
        else:
            args.out.mkdir(exist_ok=False)
            for name, data in payload.items():
                with (args.out / name).open("xb") as file:
                    file.write(data)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Prescribed topology report failed: {error}\n")


if __name__ == "__main__":
    main()
