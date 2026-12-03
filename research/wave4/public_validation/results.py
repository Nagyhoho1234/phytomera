"""Check result envelopes, preserve their evidence and build a local HTML report."""

import hashlib
import html
import math
import os
import subprocess
from pathlib import Path
from urllib.parse import quote

from .custody import REVISION, SHA256, decode_json, evidence_path, file_identity, read_json, verify_file, write_json, write_text
from .manifests import MANIFESTS
from .native_witness import REPO, git_blob


ENDPOINTS = ("leaf", "fruit", "dwarf", "agc")
LABELS = {"leaf": "Leaf area and mass", "fruit": "Fruit diameter and mass",
          "dwarf": "Dwarf growth and yield", "agc": "AGC fruit quality"}
VERDICTS = ("pass", "fail", "inconclusive", "blocked")
FROZEN_TOOL_FILES = ("__main__.py", "custody.py", "manifests.py", "native_witness.py",
                     "results.py", "result.schema.json", "manifests/admission.json",
                     "manifests/inputs.json", "manifests/builds.json", "manifests/legacy-witness.json")


def _fields(obj, required, optional=(), *, label):
    if (not isinstance(obj, dict) or not set(required).issubset(obj)
            or set(obj).difference(required, optional)):
        raise ValueError(f"{label} has missing or unrecognized fields")


def _string(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")


def _int(value, minimum, label):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer of at least {minimum}")


def _number(value, label):
    if type(value) not in (int, float) or abs(value) > 1.7976931348623157e308 or not math.isfinite(value):
        raise ValueError(f"{label} must be finite")


def _matching(value, pattern, label):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"{label} has an invalid identity")


def _unique(values, label):
    if len(set(values)) != len(values):
        raise ValueError(f"duplicate {label}")


def validate(result):
    _fields(result, ("schema_version", "endpoint", "contract", "verdict", "scope",
                     "counts", "metrics", "residuals", "findings", "artifacts", "reproduction"),
            label="result")
    if type(result["schema_version"]) is not int or result["schema_version"] != 1:
        raise ValueError("unrecognized result schema_version")
    if result["endpoint"] not in ENDPOINTS or result["verdict"] not in VERDICTS:
        raise ValueError("unrecognized endpoint or verdict")
    _string(result["scope"], "scope")
    contract = result["contract"]
    _fields(contract, ("path", "sha256", "source_commit", "review_commit"),
            ("integration_commit",), label="contract")
    _string(contract["path"], "contract path")
    _matching(contract["sha256"], SHA256, "contract SHA-256")
    _matching(contract["source_commit"], REVISION, "contract source commit")
    if contract["review_commit"] is not None or result["verdict"] != "blocked":
        _matching(contract["review_commit"], REVISION, "independent contract review commit")
    if "integration_commit" in contract:
        _matching(contract["integration_commit"], REVISION, "integration commit")

    for field in ("counts", "metrics", "residuals", "findings", "artifacts", "reproduction"):
        if not isinstance(result[field], list):
            raise ValueError(f"{field} must be an array")
    for field in ("findings", "reproduction"):
        if not result[field]:
            raise ValueError(f"{field} must explain the result")
        for entry in result[field]:
            _string(entry, field)
    for count in result["counts"]:
        _fields(count, ("label", "count"), label="count")
        _string(count["label"], "count label")
        _int(count["count"], 0, "count")
    _unique([row["label"] for row in result["counts"]], "count label")

    for metric in result["metrics"]:
        _fields(metric, ("name", "unit", "value", "n"), ("group",), label="metric")
        for key in ("name", "unit", "group"):
            if key in metric:
                _string(metric[key], f"metric {key}")
        _number(metric["value"], "metric value")
        _int(metric["n"], 1, "metric n")
    _unique([(row["name"], row.get("group"), row["unit"]) for row in result["metrics"]], "metric key")

    for row in result["residuals"]:
        _fields(row, ("sample_id", "group", "unit", "observed", "predicted", "residual"),
                ("target", "role"), label="residual")
        for key in ("sample_id", "group", "unit", "role", "target"):
            if key in row:
                _string(row[key], f"residual {key}")
        for key in ("observed", "predicted", "residual"):
            _number(row[key], f"residual {key}")
        expected = row["predicted"] - row["observed"]
        if not math.isclose(row["residual"], expected, rel_tol=1e-10, abs_tol=1e-12):
            raise ValueError("residual must be predicted minus observed")
    _unique([(row["sample_id"], row["group"], row.get("target"), row["unit"], row.get("role"))
             for row in result["residuals"]], "residual key")

    for artifact in result["artifacts"]:
        _fields(artifact, ("path", "sha256", "size_bytes"), label="artifact")
        _string(artifact["path"], "artifact path")
        _matching(artifact["sha256"], SHA256, "artifact SHA-256")
        _int(artifact["size_bytes"], 0, "artifact byte count")
    _unique([row["path"] for row in result["artifacts"]], "artifact path")
    scored = bool(result["metrics"] or result["residuals"])
    if ((result["verdict"] in ("pass", "fail") and not scored)
            or (result["verdict"] == "blocked" and scored)
            or (scored and not result["artifacts"])):
        raise ValueError("numeric evidence is required for pass/fail, must be pinned and is unavailable if blocked")
    return result


def _require_commit(repo, revision):
    check = subprocess.run(["git", "-C", str(repo), "cat-file", "-t", revision],
                           check=False, capture_output=True, timeout=15)
    if check.returncode or check.stdout.strip() != b"commit":
        raise ValueError(f"unavailable Git commit: {revision}")


def verify_result(result, repo, evidence_root, gates):
    validate(result)
    contract = result["contract"]
    gate = gates["endpoints"].get(result["endpoint"])
    if contract["review_commit"] is not None:
        if gate is None or any(contract[key] != gate[key] for key in ("path", "source_commit", "review_commit")):
            raise ValueError(f"result does not match the independent admission gate: {result['endpoint']}")
        review = git_blob(repo, contract["review_commit"], gates["review_path"])
        if contract["source_commit"].encode("ascii") not in review:
            raise ValueError("the independent review does not name this frozen contract source")
    elif gate is not None:
        raise ValueError(f"an admitted endpoint must include its independent review: {result['endpoint']}")
    path = evidence_path(repo, contract["path"])
    if file_identity(path)["sha256"] != contract["sha256"]:
        raise ValueError(f"working contract differs from pinned SHA-256: {path}")
    _require_commit(repo, contract["source_commit"])
    blob = git_blob(repo, contract["source_commit"], contract["path"])
    if hashlib.sha256(blob).hexdigest() != contract["sha256"]:
        raise ValueError(f"frozen source commit contract differs from pinned SHA-256: {path}")
    for key in ("review_commit", "integration_commit"):
        if contract.get(key) is not None:
            _require_commit(repo, contract[key])
    for row in result["artifacts"]:
        verify_file(evidence_path(evidence_root, row["path"]),
                    sha256=row["sha256"], size_bytes=row["size_bytes"])
    return result


def _escape(value):
    return html.escape(str(value))


def _list(items, *, code=False):
    return "<ul>" + "".join(f"<li><code>{_escape(item)}</code></li>" if code
                            else f"<li>{_escape(item)}</li>" for item in items) + "</ul>"


def _table(columns, rows, links=None):
    heading = "".join(f'<th scope="col">{_escape(column)}</th>' for column in columns)
    links = links or {}
    body = []
    for row in rows:
        first = _escape(row[0])
        if row[0] in links:
            first = f'<a href="{_escape(links[row[0]])}">{first}</a>'
        cells = "".join(f"<td>{_escape(value)}</td>" for value in row[1:])
        body.append(f"<tr><td>{first}</td>{cells}</tr>")
    body = "".join(body)
    return (f'<div class="table"><table><thead><tr>{heading}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _section(result, links):
    endpoint = result["endpoint"]
    verdict = result["verdict"]
    lines = [f'<section id="{endpoint}"><h2>{LABELS[endpoint]}</h2>',
             f'<p class="verdict {verdict}">{verdict.capitalize()}</p>',
             f'<p>{_escape(result["scope"])}</p><h3>Findings</h3>', _list(result["findings"])]
    if result["counts"]:
        lines += ["<h3>Counts</h3>", _table(("Measure", "Count"),
                  [(row["label"], row["count"]) for row in result["counts"]])]
    if result["metrics"]:
        lines += ["<h3>Metrics</h3>", _table(("Name", "Group", "Value", "Unit", "N"),
                  [(r["name"], r.get("group", ""), r["value"], r["unit"], r["n"])
                   for r in result["metrics"]])]
    if result["residuals"]:
        lines += [f'<details><summary>Residuals ({len(result["residuals"])} rows)</summary>',
                  _table(("Sample", "Group", "Target", "Role", "Observed", "Predicted",
                          "Residual", "Unit"),
                         [(r["sample_id"], r["group"], r.get("target", ""), r.get("role", ""),
                           r["observed"], r["predicted"], r["residual"], r["unit"])
                          for r in result["residuals"]]), "</details>"]
    contract = result["contract"]
    provenance = [("Frozen contract", contract["path"]), ("Contract SHA-256", contract["sha256"]),
                  ("Frozen source commit", contract["source_commit"]),
                  ("Independent review commit", contract["review_commit"] or "Pending")]
    if "integration_commit" in contract:
        provenance.append(("Integration commit", contract["integration_commit"]))
    lines += ["<details><summary>Evidence and reproduction</summary>",
              _table(("Item", "Identity"), provenance)]
    if result["artifacts"]:
        lines.append(_table(("Evidence file", "SHA-256", "Bytes"),
                            [(r["path"], r["sha256"], r["size_bytes"]) for r in result["artifacts"]], links))
    lines += [_list(result["reproduction"], code=True), "</details></section>"]
    return "\n".join(lines)


def render(results, links=None):
    links = links or {}
    nav = "".join(f'<a href="#{result["endpoint"]}">{LABELS[result["endpoint"]]}</a>'
                  for result in results)
    coverage = ", ".join(LABELS[key] for key in ENDPOINTS
                         if not any(result["endpoint"] == key for result in results))
    missing = f"<p>Results supplied for {len(results)} of 4 endpoints. Awaiting {coverage}.</p>" if coverage else ""
    section_html = "\n".join(_section(result, links) for result in results)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CropSim public dataset validation</title>
<style>
:root {{color-scheme: light; color:#172d2a; background:#edf2ef; font: 16px/1.5 system-ui,sans-serif}}
body {{max-width:76rem; margin:0 auto; padding:2rem 1rem}}
header,section {{border:1px solid #c8d8d0; background:#fff; border-radius:.6rem; padding:1.5rem; margin-bottom:1.25rem}}
h1,h2,h3 {{line-height:1.25}}
h1,h2 {{margin-top:0}} h3 {{margin-bottom:.4rem}}
nav a {{display:inline-block; padding:.3rem .6rem .3rem 0; color:#0e6255}}
p,li {{max-width:85ch}}
.verdict {{display:inline-block; padding:.2rem .65rem; border-radius:1rem; font-weight:700; margin:0}}
.pass {{background:#d9f4e3}} .fail {{background:#fce0d9}} .blocked,.inconclusive {{background:#f4ebcf}}
.table {{overflow-x:auto; margin:0 0 1rem}}
table {{border-collapse:collapse; text-align:left; width:100%; font-variant-numeric:tabular-nums}}
th,td {{padding:.4rem .55rem; border-bottom:1px solid #d5e0dc; overflow-wrap:anywhere; vertical-align:top}}
th {{background:#edf4f1}}
summary {{cursor:pointer; font-weight:650; margin:.6rem 0}}
code {{overflow-wrap:anywhere; white-space:pre-wrap}}
</style></head>
<body><header><h1>CropSim public dataset validation</h1>
<p>W4-72 endpoint results. The signed residual is predicted minus observed, in the reported unit.</p>
{missing}<nav aria-label="Endpoints">{nav}</nav><p><a href="results.json">Machine-readable results</a> &middot; <a href="report-manifest.json">Report manifest</a></p></header>
<main>{section_html}</main></body></html>
"""


def _verify_revision_records(repo, revision, records):
    for record in records:
        raw = git_blob(repo, revision, record["path"])
        if len(raw) != record["size_bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError(f"Git result snapshot differs from checked bytes: {record['path']}")


def build_report(paths, output, *, repo=REPO, evidence_root=None, checked_revision=None,
                 tool_revision=None, link_dir=None):
    repo = Path(repo).resolve()
    evidence_root = Path(evidence_root or repo).resolve()
    output = Path(output).resolve()
    link_dir = Path(link_dir).resolve() if link_dir else output
    if checked_revision is not None:
        _matching(checked_revision, REVISION, "report Git revision")
        _require_commit(repo, checked_revision)
        if evidence_root != repo:
            raise ValueError("revision checking requires repository-relative evidence")
    tool_revision = tool_revision or checked_revision
    if tool_revision is not None:
        _matching(tool_revision, REVISION, "report tool Git revision")
        _require_commit(repo, tool_revision)
    if output.exists():
        raise ValueError(f"report output already exists: {output}")
    gates = read_json(MANIFESTS / "admission.json")
    evidence = {}
    links = {}
    for value in paths:
        path = Path(value).resolve(strict=True)
        if not path.is_relative_to(evidence_root):
            raise ValueError(f"result file must be inside the evidence root: {value}")
        raw = path.read_bytes()
        result = verify_result(decode_json(raw), repo, evidence_root, gates)
        endpoint = result["endpoint"]
        if endpoint in evidence:
            raise ValueError(f"duplicate endpoint result: {endpoint}")
        source = {"path": path.relative_to(evidence_root).as_posix(),
                  "sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)}
        for artifact in result["artifacts"]:
            relative = artifact["path"]
            artifact_path = evidence_path(evidence_root, relative)
            links[relative] = quote(Path(os.path.relpath(artifact_path, link_dir)).as_posix())
        evidence[endpoint] = {"result_file": source, "result": result}
    if not evidence:
        raise ValueError("no endpoint result files supplied")
    ordered = [evidence[key] for key in ENDPOINTS if key in evidence]
    payload = {"schema_version": 1, "endpoints": ordered,
               "missing_endpoints": [key for key in ENDPOINTS if key not in evidence]}
    tool_dir = Path(__file__).parent
    tool_files = [{"path": f"research/wave4/public_validation/{name}", **file_identity(tool_dir / name)}
                  for name in FROZEN_TOOL_FILES]
    snapshot_records = [entry["result_file"] for entry in ordered]
    for entry in ordered:
        snapshot_records.extend(entry["result"]["artifacts"])
    if checked_revision is not None:
        _verify_revision_records(repo, checked_revision, snapshot_records)
    if tool_revision is not None:
        _verify_revision_records(repo, tool_revision, tool_files)

    page = render([entry["result"] for entry in ordered], links)
    output.mkdir(parents=True)
    write_json(output / "results.json", payload)
    write_text(output / "index.html", page)
    outputs = [{"path": name, **file_identity(output / name)} for name in ("index.html", "results.json")]
    write_json(output / "report-manifest.json",
               {"schema_version": 1, "checked_revision": checked_revision, "tool_revision": tool_revision,
                "tool_files": tool_files,
                "result_files": [entry["result_file"] for entry in ordered], "outputs": outputs})
    return payload
