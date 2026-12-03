"""Verify pinned model-correction evidence and render its declared results."""

import argparse
import csv
import hashlib
import html
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
from urllib.parse import quote

from ..public_validation.custody import (
    REVISION, decode_json, evidence_path, file_identity, verify_file,
)


REPO = Path(__file__).resolve().parents[3]
KINDS = {
    "fitted_adequacy": "Fitted adequacy",
    "retrospective_transfer": "Retrospective transfer",
    "prospective_validation": "Prospective validation",
    "numerical_parity": "Numerical parity",
    "unsupported_endpoint": "Unsupported endpoints",
}
ARTIFACT_ROLES = {
    "contract", "exposure", "implementation", "calibration", "input", "result", "review", "native",
    "tool",
}
OUTPUTS = ("index.html", "scores.json", "residuals.csv", "custody.json")
RESIDUAL_FIELDS = (
    "assessment", "sample", "group", "unit", "observed", "predicted", "residual",
    "in_support", "source_ref", "reason",
)


def _records(value, required, label, optional=()):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing or extra:
        raise ValueError(f"{label} fields: missing {sorted(missing)}, unexpected {sorted(extra)}")
    return value


def _list(value, label, *, required=False):
    if not isinstance(value, list) or (required and not value):
        description = "a nonempty list" if required else "a list"
        raise ValueError(f"{label} must be {description}")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value


def _choice(value, choices, label):
    if _text(value, label) not in choices:
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def _identifier(value, label):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]*", _text(value, label)):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def _finite(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _add_unique(key, keys, label):
    if key in keys:
        raise ValueError(f"duplicate {label}: {key!r}")
    keys.add(key)


def _revision(value, label):
    if not REVISION.fullmatch(_text(value, label)):
        raise ValueError(f"{label} must be a full Git commit")
    return value


def _git_query(repo, *args, error):
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(repo), "cat-file", *args],
        capture_output=True, timeout=15, check=False,
    )
    if result.returncode:
        raise ValueError(error)
    return result.stdout


def _check_git_blob(repo, row):
    revision = _revision(row["revision"], "artifact revision")
    locator = f'{revision}^{{commit}}:{row["path"]}'
    data = _git_query(repo, "blob", locator, error=f"unavailable pinned Git blob: {locator}")
    expected = {"sha256": row["sha256"], "size_bytes": row["size_bytes"]}
    if _identity(data) != expected:
        raise ValueError(f"Git blob identity mismatch: {locator}")


def _artifact_paths(rows, roots, input_path):
    paths = {}
    seen = {input_path.resolve()}
    for row in _list(rows, "artifacts", required=True):
        _records(row, ("id", "role", "root", "path", "sha256", "size_bytes"), "artifact",
                 optional=("revision",))
        name = _identifier(row["id"], "artifact id")
        _choice(row["role"], ARTIFACT_ROLES, "artifact role")
        root = _choice(row["root"], roots, "artifact root")
        if name in paths:
            raise ValueError(f"duplicate artifact id: {name!r}")
        source = evidence_path(roots[root], row["path"])
        _add_unique(source, seen, "artifact path")
        if not source.is_file():
            raise ValueError(f"missing artifact {name!r}: {source}")
        verify_file(source, sha256=row["sha256"], size_bytes=row["size_bytes"])
        if "revision" in row:
            if root != "repo":
                raise ValueError(f"external artifact {name!r} cannot be pinned to a Git blob")
            _check_git_blob(roots[root], row)
        paths[name] = source
    return paths


def _evidence_refs(value, artifacts, label, *, required=False):
    refs = set()
    for ref in _list(value, f"{label} evidence", required=required):
        _choice(ref, artifacts, f"{label} evidence artifact")
        _add_unique(ref, refs, f"{label} evidence reference")
    return refs


def _check_candidates(rows, artifacts, repo):
    candidates = {}
    checked_commits = set()
    for row in _list(rows, "candidates"):
        _records(row, ("id", "endpoint", "source", "revision", "disposition", "decision", "evidence"),
                 "candidate")
        name = _identifier(row["id"], "candidate id")
        if name in candidates:
            raise ValueError(f"duplicate candidate id: {name!r}")
        for field in ("endpoint", "source", "decision"):
            _text(row[field], f"{name} {field}")
        revision = _revision(row["revision"], f"{name} candidate revision")
        if revision not in checked_commits:
            error = f"{name} candidate revision is not an available Git commit: {revision}"
            if _git_query(repo, "-t", revision, error=error).strip() != b"commit":
                raise ValueError(error)
            checked_commits.add(revision)
        _choice(row["disposition"], ("baseline", "candidate", "selected", "rejected", "held"),
                "candidate disposition")
        refs = _evidence_refs(row["evidence"], artifacts, f"{name} candidate", required=True)
        pinned = {
            ref for ref in refs
            if artifacts[ref]["role"] in {"implementation", "result", "calibration"}
            and artifacts[ref].get("revision") == revision
        }
        if not pinned:
            raise ValueError(f"{name} candidate requires an implementation, calibration or result pin at {revision}")
        candidates[name] = (row["endpoint"], pinned)
    return candidates


def _check_metric(metric, seen):
    _records(metric, ("metric", "group", "value", "unit", "n"), "score",
             optional=("criterion", "met"))
    name = _text(metric["metric"], "metric")
    group = _text(metric["group"], "metric group")
    _add_unique((name, group), seen, "score")
    _text(metric["unit"], "metric unit")
    _finite(metric["value"], "metric value")
    if type(metric["n"]) is not int or metric["n"] < 1:
        raise ValueError("metric n must be a positive integer")
    if "criterion" in metric or "met" in metric:
        _text(metric.get("criterion"), "metric criterion")
        if type(metric.get("met")) is not bool:
            raise ValueError("metric met must be a boolean")


def _normalize_residual(row, assessment_id, seen):
    _records(row, ("sample", "group", "unit", "observed", "predicted", "source_ref"),
             "residual", optional=("in_support", "reason"))
    for field in ("sample", "group", "unit", "source_ref"):
        _text(row[field], f"residual {field}")
    _add_unique((row["sample"], row["group"]), seen, "residual")
    in_support = row.get("in_support")
    if in_support is not None and type(in_support) is not bool:
        raise ValueError("in_support must be true, false or null")
    observed, predicted = row["observed"], row["predicted"]
    for value in (observed, predicted):
        if value is not None:
            _finite(value, "residual operand")
    reason = row.get("reason")
    if reason is not None or observed is None or predicted is None or in_support is False:
        _text(reason, "residual reason")
    residual = None
    if observed is not None and predicted is not None:
        residual = _finite(predicted - observed, "signed residual")
    return {**row, "assessment": assessment_id, "residual": residual}


def _assessment_evidence(row, artifacts, candidates):
    name = row["id"]
    kind = _choice(row["kind"], KINDS, "assessment kind")
    status = _choice(row["status"], ("reported", "pending", "unsupported"), "assessment status")
    for field in ("endpoint", "cohort", "grouping", "selection", "scope", "finding"):
        _text(row[field], f"{name} {field}")
    if "label" in row:
        _text(row["label"], f"{name} label")
    exposed = row["prior_exposure"]
    if exposed is not None and type(exposed) is not bool:
        raise ValueError(f"{name} prior_exposure must be true, false or null")
    candidate = row["candidate"]
    if candidate is not None:
        _choice(candidate, candidates, f"{name} candidate")
        if candidates[candidate][0] != row["endpoint"]:
            raise ValueError(f"{name} endpoint differs from its candidate endpoint")
    if "independence" in row:
        _text(row["independence"], f"{name} independence")
    refs = _evidence_refs(row["evidence"], artifacts, f"{name} assessment")
    evidence_roles = {artifacts[ref]["role"] for ref in refs}
    if (kind == "unsupported_endpoint") != (status == "unsupported"):
        raise ValueError(f"{name} unsupported scope must use the unsupported category and status")
    if status != "reported":
        return
    if candidate is None:
        raise ValueError(f"{name} reported assessment requires a versioned candidate")
    if not refs.intersection(candidates[candidate][1]):
        raise ValueError(f"{name} assessment must reference evidence pinned to its candidate revision")
    if kind == "numerical_parity":
        if "native" not in evidence_roles:
            raise ValueError(f"{name} numerical parity requires a native witness")
        return
    pinned_results = any(artifacts[ref]["role"] == "result" and "revision" in artifacts[ref]
                         for ref in refs)
    if exposed is None or not pinned_results:
        raise ValueError(f"{name} measured assessment requires declared exposure and a pinned result")
    if not {"calibration", "input"}.issubset(artifact["role"] for artifact in artifacts.values()):
        raise ValueError(f"{name} measured assessment requires calibration and input artifacts")
    if kind == "retrospective_transfer" and row.get("selection_within_training") is not True:
        raise ValueError(f"{name} retrospective transfer requires selection within training folds")
    if kind == "prospective_validation":
        if exposed or row.get("candidate_frozen_before_assessment") is not True:
            raise ValueError(f"{name} prospective validation requires fresh data and a frozen candidate")
        _text(row.get("independence"), f"{name} independence")
        if "review" not in evidence_roles:
            raise ValueError(f"{name} prospective validation requires a review artifact")


def _assessment_rows(rows, artifacts, candidates):
    scores = []
    residuals = []
    seen = set()
    for row in _list(rows, "assessments", required=True):
        _records(row, ("id", "kind", "status", "candidate", "endpoint", "cohort", "grouping",
                       "selection", "prior_exposure", "scope", "finding", "evidence", "metrics",
                       "residuals"),
                 "assessment", optional=("label", "selection_within_training",
                                         "candidate_frozen_before_assessment", "independence"))
        name = _identifier(row["id"], "assessment id")
        _add_unique(name, seen, "assessment id")
        for flag in ("selection_within_training", "candidate_frozen_before_assessment"):
            if flag in row and type(row[flag]) is not bool:
                raise ValueError(f"{name} {flag} must be a boolean")
        _assessment_evidence(row, artifacts, candidates)
        reported = row["status"] == "reported"
        metrics = _list(row["metrics"], f"{name} metrics", required=reported)
        measured = reported and row["kind"] != "numerical_parity"
        rows = _list(row["residuals"], f"{name} residuals", required=measured)
        if not reported and (metrics or rows):
            raise ValueError(f"{name} pending or unsupported assessment cannot carry results")
        seen_metrics = set()
        for metric in metrics:
            _check_metric(metric, seen_metrics)
        seen_rows = set()
        for residual in rows:
            residuals.append(_normalize_residual(residual, name, seen_rows))
        scores.append({key: value for key, value in row.items() if key != "residuals"})
    exposed_cohorts = {row["cohort"] for row in scores if row["prior_exposure"] is True}
    for row in scores:
        if (row["kind"] == "prospective_validation" and row["status"] == "reported"
                and row["cohort"] in exposed_cohorts):
            raise ValueError(f'{row["id"]} cohort is also declared exposed')
    return scores, residuals


def _identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}


def _json_text(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n"


def _residual_text(residuals):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=RESIDUAL_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in residuals:
        support = {True: "true", False: "false", None: ""}[row.get("in_support")]
        writer.writerow({**row, "in_support": support})
    return stream.getvalue()


def _table(headers, rows):
    heading = "".join(f'<th scope="col">{html.escape(text)}</th>' for text in headers)
    body = []
    for row in rows:
        cells = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
        body.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{heading}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def _report_html(scores, artifacts, links, commands, input_link):
    lines = [
        "<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>W4 model correction results</title>",
        "<style>",
        "body{font:1rem/1.5 system-ui,sans-serif;max-width:76rem;margin:auto;padding:1.5rem;color:#172131}",
        "section{border-top:1px solid #ccd4df;padding-bottom:1rem}",
        "table{border-collapse:collapse;width:100%;margin-bottom:1rem}",
        "th,td{text-align:left;padding:.45rem;vertical-align:top;border-bottom:1px solid #ccd4df}",
        "th{background:#edf1f6} a{color:#174a81} code{overflow-wrap:anywhere}",
        ".table{overflow-x:auto}",
        "</style></head><body>",
        "<h1>W4 model correction results</h1>",
        "<p>The report verifies file identities and displays the assessment declarations in the evidence envelope. "
        "Scientific decisions remain in the cited reviews.</p>",
        '<nav aria-label="Report files"><a href="scores.json">Machine-readable scores</a> · '
        '<a href="residuals.csv">Residuals</a> · <a href="custody.json">Custody manifest</a></nav>',
    ]
    if scores.get("summary"):
        summary = [(row["endpoint"], row["finding"]) for row in scores["summary"]]
        lines.append("<h2>Assessment outcomes</h2>")
        lines.append(f'<div class="table">{_table(("Endpoint", "Finding"), summary)}</div>')
    menu = " · ".join(f'<a href="#{kind}">{title}</a>' for kind, title in KINDS.items())
    lines.append(f'<nav aria-label="Assessment categories">{menu}</nav>')
    for kind, title in KINDS.items():
        lines.append(f'<section id="{kind}"><h2>{title}</h2>')
        assessments = [row for row in scores["assessments"] if row["kind"] == kind]
        if not assessments:
            lines.append("<p>No assessment was supplied in this category.</p>")
        for row in assessments:
            exposure = {True: "Prior exposure declared", False: "No prior exposure declared",
                        None: "Exposure unspecified"}[row["prior_exposure"]]
            details = [
                ("Status", row["status"]), ("Candidate", row["candidate"] or "—"),
                ("Cohort", row["cohort"]), ("Grouping", row["grouping"]), ("Exposure", exposure),
                ("Selection", row["selection"]), ("Scope", row["scope"]), ("Finding", row["finding"]),
                ("Evidence IDs", ", ".join(row["evidence"]) or "—"),
            ]
            if "independence" in row:
                details.append(("Independence", row["independence"]))
            title = html.escape(row.get("label", row["endpoint"]))
            lines.append(f'<h3 id="assessment-{row["id"]}">{title}</h3>')
            lines.append(f'<div class="table">{_table(("Field", "Declaration"), details)}</div>')
            if row["metrics"]:
                metrics = [
                    (m["metric"], m["group"], m["value"], m["unit"], m["n"],
                     m.get("criterion", ""), {True: "Yes", False: "No", None: ""}[m.get("met")])
                    for m in row["metrics"]
                ]
                headings = ("Metric", "Group", "Value", "Unit", "N", "Criterion", "Met")
                lines.append(f'<details><summary>Metrics ({len(metrics)})</summary>'
                             f'<div class="table">{_table(headings, metrics)}</div></details>')
        lines.append("</section>")
    lines.append("<section><h2>Candidate decisions</h2>")
    if scores["candidates"]:
        candidates = [(row["id"], row["endpoint"], row["source"], row["disposition"],
                       row["decision"], row["revision"], ", ".join(row["evidence"]))
                      for row in scores["candidates"]]
        headings = ("Candidate", "Endpoint", "Source", "Disposition", "Decision", "Revision",
                    "Evidence IDs")
        lines.append(f'<div class="table">{_table(headings, candidates)}</div>')
    else:
        lines.append("<p>No candidate decisions were supplied.</p>")
    lines.append("</section><section><h2>Evidence and reproduction</h2>")
    if input_link is not None:
        lines.append(f'<p><a href="{input_link}">Report evidence envelope</a></p>')
    lines.append("<ul>")
    for row in artifacts:
        name = row["id"]
        label = html.escape(f'{name} ({row["role"]})')
        if name in links:
            label = f'<a href="{links[name]}">{label}</a>'
        path = html.escape(f'{row["root"]}/{row["path"]}')
        lines.append(f'<li>{label} · <code>{path}</code></li>')
    lines.extend(["</ul><ol>", *(f"<li><code>{html.escape(command)}</code></li>"
                                  for command in commands), "</ol></section></body></html>"])
    return "\n".join(lines) + "\n"


def _relative_href(path, link_dir):
    return quote(Path(os.path.relpath(path, link_dir)).as_posix())


def _output_entry(path):
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return None
    attributes = getattr(entry, "st_file_attributes", 0)
    if stat.S_ISLNK(entry.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"redirected report output path: {path}")
    return entry


def _check_output_tree(output, *, check):
    for path in (*reversed(output.parents), output):
        entry = _output_entry(path)
        if entry is None:
            if check:
                raise ValueError(f"report output directory is missing: {path}")
            return
        if not stat.S_ISDIR(entry.st_mode):
            raise ValueError(f"report output path is not a directory: {path}")
    if not check:
        raise ValueError(f"report output directory already exists: {output}")
    for name in OUTPUTS:
        path = output / name
        entry = _output_entry(path)
        if entry is None or not stat.S_ISREG(entry.st_mode):
            raise ValueError(f"report output is missing or not a regular file: {path}")


def _output_path(value):
    path = Path(value)
    if ".." in path.parts or (path.anchor and not path.is_absolute()):
        raise ValueError(f"invalid report output path: {value}")
    if os.name == "nt" and any(
        part.rstrip(" .") != part or ":" in part or Path(part).is_reserved()
        for part in path.parts if part != path.anchor
    ):
        raise ValueError(f"invalid Windows report output path: {value}")
    return path if path.is_absolute() else Path.cwd().resolve() / path


def _publish(rendered, output, *, check):
    _check_output_tree(output, check=check)
    if check:
        for name, content in rendered.items():
            path = output / name
            if path.read_bytes() != content.encode("utf-8"):
                raise ValueError(f"report output differs: {path}")
        return
    output.mkdir(parents=True, exist_ok=False)
    for name, content in rendered.items():
        with (output / name).open("xb") as stream:
            stream.write(content.encode("utf-8"))


def build_report(input_path, output, *, repo=REPO, evidence_roots=None, link_dir=None, check=False):
    """Render into a fresh directory or check an existing report read-only."""
    output = _output_path(output)
    _check_output_tree(output, check=check)
    input_path, repo = Path(input_path).resolve(), Path(repo).resolve()
    link_dir = output if link_dir is None else Path(link_dir).resolve()
    if "repo" in (evidence_roots or {}):
        raise ValueError("repo is reserved for the repository root")
    roots = {"repo": repo, **(evidence_roots or {})}
    input_bytes = input_path.read_bytes()
    data = decode_json(input_bytes)
    _records(data, ("schema_version", "artifacts", "candidates", "assessments", "reproduction"),
             "report input", optional=("summary",))
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported model-correction report schema version")
    commands = [_text(command, "reproduction command") for command in
                _list(data["reproduction"], "reproduction", required=True)]
    artifact_paths = _artifact_paths(data["artifacts"], roots, input_path)
    artifacts = {row["id"]: row for row in data["artifacts"]}
    if not {"contract", "exposure"}.issubset(row["role"] for row in artifacts.values()):
        raise ValueError("contract and exposure artifacts are required")
    candidates = _check_candidates(data["candidates"], artifacts, repo)
    assessments, residuals = _assessment_rows(data["assessments"], artifacts, candidates)
    scores = {"schema_version": 1, "candidates": data["candidates"], "assessments": assessments}
    if "summary" in data:
        scores["summary"] = _list(data["summary"], "summary", required=True)
        for row in scores["summary"]:
            _records(row, ("endpoint", "finding"), "summary row")
            _text(row["endpoint"], "summary endpoint")
            _text(row["finding"], "summary finding")
    links = {
        row["id"]: _relative_href(artifact_paths[row["id"]], link_dir)
        for row in data["artifacts"] if row["root"] == "repo"
    }
    input_identity = _identity(input_bytes)
    input_link = None
    if input_path.is_relative_to(repo):
        input_identity["path"] = input_path.relative_to(repo).as_posix()
        input_link = _relative_href(input_path, link_dir)
    rendered = {
        "index.html": _report_html(scores, data["artifacts"], links, commands, input_link),
        "scores.json": _json_text(scores),
        "residuals.csv": _residual_text(residuals),
    }
    custody_source = Path(__file__).resolve().parents[1] / "public_validation/custody.py"
    rendered["custody.json"] = _json_text({
        "schema_version": 1,
        "report_input": input_identity,
        "tools": [
            {"path": "research/wave4/model_correction/report.py", **file_identity(__file__)},
            {"path": "research/wave4/public_validation/custody.py", **file_identity(custody_source)},
        ],
        "artifacts": data["artifacts"],
        "reproduction": commands,
        "residual_view_rows": len(residuals),
        "residual_view_note": "Assessment views may reuse the same underlying measurements.",
        "outputs": [{"path": name, **_identity(content.encode("utf-8"))}
                    for name, content in rendered.items()],
    })
    _publish(rendered, output, check=check)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="reviewed report evidence envelope")
    parser.add_argument("--output", type=Path, required=True,
                        help="fresh report directory, or published directory with --check")
    parser.add_argument("--repo", type=Path, default=REPO, help="repository evidence root")
    parser.add_argument("--evidence-root", action="append", default=[], metavar="NAME=PATH",
                        help="external custody root, repeatable")
    parser.add_argument("--link-dir", type=Path, help="logical report directory for repository links")
    parser.add_argument("--check", action="store_true", help="compare exact existing report bytes")
    args = parser.parse_args(argv)
    try:
        evidence_roots = {}
        for entry in args.evidence_root:
            name, delimiter, path = entry.partition("=")
            _identifier(name, "evidence root name")
            if not delimiter or not path or name in evidence_roots:
                raise ValueError(f"invalid additional evidence root: {entry!r}")
            evidence_roots[name] = Path(path)
        build_report(args.input, args.output, repo=args.repo, evidence_roots=evidence_roots,
                     link_dir=args.link_dir, check=args.check)
    except (ValueError, OSError, OverflowError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Model correction report error: {error}\n")


if __name__ == "__main__":
    main()
