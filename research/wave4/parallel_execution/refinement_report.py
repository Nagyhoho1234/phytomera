"""Combine audited single-depth reports without rerunning native experiments.

Each source report is paired with its evidence manifest. Receipt bytes are checked
against that manifest; the source report SHA is preserved in the resulting report.
Scientific acceptance uses the existing prospective depth-4/5 rule unchanged.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import controlled_report as report


def combine(source_pairs, root, output):
    root = root.resolve(strict=True)
    cells, runs, provenance = {}, {}, []
    primary = cross = None
    observed_depths = set()
    for report_path, manifest_path in source_pairs:
        report_path = report_path.resolve(strict=True)
        manifest_path = manifest_path.resolve(strict=True)
        source = json.loads(report_path.read_text(encoding="utf-8"))
        manifest = report.load_small(manifest_path)
        evidence_root = manifest_path.parent
        report.need(source["schema_version"] == "controlled-report-1" and source["synthetic"] is False
                    and manifest["synthetic"] is False and manifest["execution_status"] == "valid",
                    "source must be an actual completed experiment")
        report.need(source["estimand_units"] == report.ESTIMANDS and source["daily_units"] == report.DAY_UNITS,
                    "source metric contract differs")
        report.need(source["build"] == manifest["build"] and source["cross_build"] == manifest["cross_build"],
                    "source report build differs from its manifest")
        if primary is None:
            primary, cross = source["build"], source["cross_build"]
        report.need((primary, cross) == (source["build"], source["cross_build"]), "source builds differ")
        valid = [cell for cell in source["cells"] if cell["status"] == "valid"]
        depths = {cell["depth"] for cell in valid}
        report.need(len(depths) == 1 and len(valid) == 12, "expected one fully audited depth per source")
        depth, = depths
        report.need(depth not in observed_depths, "source depth supplied twice")
        observed_depths.add(depth)
        for original in valid:
            case = original["case_id"]
            cell = copy.deepcopy(original)
            endpoints = {row["metric"]: row["value"] for row in source["dat80_endpoints"]
                         if row["case_id"] == case and row["depth"] == depth and row["status"] == "valid"}
            report.need(endpoints.keys() == report.ESTIMANDS.keys(), "incomplete source endpoints")
            days = [row for row in source["days"] if row["case_id"] == case and row["depth"] == depth]
            events = [row for row in source["events"] if row["case_id"] == case and row["depth"] == depth]
            report.need([row["dat"] for row in days] == list(range(81)), "incomplete source daily trajectory")
            cell.update(endpoint=endpoints, audit={"days": days, "events": events})
            cells[case, depth] = cell
        for original in source["evidence_receipts"]:
            run = copy.deepcopy(original)
            relative = run.get("receipt_path")
            report.need(relative is not None and run["audit_status"] == "valid", "source receipt was not audited")
            receipt = report.receipt_path(evidence_root, relative)
            sha = report.digest_file(receipt)
            report.need(sha == run["receipt_raw_sha256"] == manifest["receipt_sha256"][relative],
                        "source receipt identity differs")
            run["receipt_path"] = receipt.relative_to(root).as_posix()
            artifact_root = report.receipt_path(evidence_root, run["artifact_root"]) if run.get("artifact_root") else evidence_root
            run["artifact_root"] = artifact_root.relative_to(root).as_posix()
            report.need(run["run_id"] not in runs, "duplicate cross-depth run ID")
            runs[run["run_id"]] = run
        provenance.append({"report": report_path.relative_to(root).as_posix(),
                           "report_sha256": report.digest_file(report_path),
                           "manifest": manifest_path.relative_to(root).as_posix(),
                           "manifest_sha256": report.digest_file(manifest_path), "depth": depth})
    report.need(observed_depths == set(report.DEPTHS) and len(cells) == 36,
                "depths 1, 4 and 5 must all be complete")
    combined = report.assemble_report(cells, runs, False, primary, cross)
    combined["cross_depth_sources"] = provenance
    report.publish_report(combined, root, output)
    return combined


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", nargs=2, action="append", metavar=("REPORT", "MANIFEST"), required=True)
    parser.add_argument("--evidence-parent", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = combine([(Path(a), Path(b)) for a, b in args.source], args.evidence_parent, args.out)
    except (OSError, KeyError, TypeError, ValueError, EOFError) as error:
        parser.error(str(error))
    print(json.dumps(result["refinement_coverage"]))


if __name__ == "__main__":
    main()
