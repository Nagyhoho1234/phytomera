"""Read-only arithmetic audit of the prospective depth-4/5 comparison.

This module does not import the report generator or its acceptance functions.
It checks paired values against the hash-pinned original source reports.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def execute(path, root):
    joined = json.loads(path.read_text(encoding="utf-8"))
    require(joined["synthetic"] is False, "expected actual experiment results")
    sources = {}
    for source in joined["cross_depth_sources"]:
        source_path = (root / source["report"]).resolve(strict=True)
        require(source_path.is_relative_to(root) and file_hash(source_path) == source["report_sha256"],
                "source report custody differs")
        manifest_path = (root / source["manifest"]).resolve(strict=True)
        require(manifest_path.is_relative_to(root) and file_hash(manifest_path) == source["manifest_sha256"],
                "source manifest custody differs")
        original = json.loads(source_path.read_text(encoding="utf-8"))
        require(original["synthetic"] is False and original["build"] == joined["build"]
                and original["cross_build"] == joined["cross_build"], "source build differs")
        sources[source["depth"]] = original
    require(sources.keys() == {1, 4, 5}, "missing source depth")
    expected = {}
    for depth in (4, 5):
        source = sources[depth]
        for kind, table, column in (("cell", "dat80_endpoints", "case_id"), ("contrast", "contrasts", "contrast")):
            rows = [row for row in source[table] if row["depth"] == depth]
            require(len(rows) == (12 if kind == "cell" else 23) * 47, "source coverage differs")
            for row in rows:
                require(row["status"] == "valid" and row["value"] is not None, "source quantity unavailable")
                expected[depth, kind, row[column], row["metric"]] = row
    observed, counts, reversals = set(), Counter(), 0
    for row in joined["refinement"]:
        key = row["kind"], row["quantity"], row["metric"]
        require(key not in observed, "duplicate refinement quantity")
        observed.add(key)
        originals = [expected[depth, *key] for depth in (4, 5)]
        x4, x5 = (original["value"] for original in originals)
        require(row["depth4"] == x4 and row["depth5"] == x5 and row["depth4_status"] == row["depth5_status"] == "valid",
                "paired values differ from original experiments")
        unit = originals[0]["unit"]
        require(unit == originals[1]["unit"] == row["unit"], "paired units differ")
        contrast = row["kind"] == "contrast"
        if unit == "count per plant":
            absolute, relative = 0, 0
        elif unit == "MJ PAR m\u207b\u00b2":
            absolute, relative = 1e-10, 0
        elif unit in ("mg structural DM per plant", "mg CH\u2082O per plant", "MJ PAR per plant"):
            absolute = (0.0001 if unit == "MJ PAR per plant" else 1.0) * (2 if contrast else 1)
            relative = 0.01 if contrast else 0.005
        else:
            raise ValueError(f"unknown unit {unit}")
        difference = x4 - x5
        tolerance = max(absolute, relative * abs(x5))
        magnitude = abs(difference) <= tolerance
        require(row["absolute_scale"] == absolute and row["relative_allowance"] == relative
                and row["tolerance"] == tolerance and row["magnitude_pass"] == magnitude
                and row["signed_change_4_minus_5"] == difference and row["absolute_change"] == abs(difference),
                "prospective magnitude acceptance differs")
        direction_pass = True
        if contrast:
            directions = ["positive" if x > absolute else "negative" if x < -absolute
                          else "within absolute resolution" for x in (x4, x5)]
            direction_pass = directions[0] == directions[1]
            reversal = x4 < 0 < x5 or x5 < 0 < x4
            reversals += reversal
            require([row["depth4_direction"], row["depth5_direction"]] == directions
                    and row["direction_pass"] == direction_pass and row["raw_sign_reversal"] == reversal
                    and row["direction_unresolved"] == ("within absolute resolution" in directions),
                    "prospective direction classification differs")
        else:
            require(row["direction_pass"] is None, "cell received a contrast direction decision")
        status = "locally-agrees" if magnitude and direction_pass else "resolution-sensitive"
        require(row["status"] == status, "refinement decision differs")
        counts[status] += 1
    require(len(observed) == 35 * 47, "paired comparison is incomplete")
    require(dict(counts) == joined["refinement_coverage"], "coverage summary differs")
    return {"status": "passed", "report_sha256": file_hash(path), "paired_quantities": len(observed),
            "classification_counts": dict(counts), "raw_contrast_sign_reversals": reversals,
            "scope": "source-report custody and independent prospective magnitude/direction arithmetic"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--evidence-parent", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = execute(args.report, args.evidence_parent.resolve(strict=True))
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
