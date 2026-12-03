"""Negative checks of the export verifier. Player artifacts are checked by its CLI."""

import json
import runpy
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "verify_single_plant_workflow.py"
VERIFIER = runpy.run_path(str(SCRIPT))
VerificationError = VERIFIER["VerificationError"]


@pytest.mark.parametrize("path", ["", "../A.csim.json", "runs/../A.csim.json", "/A.csim.json", r"runs\A.csim.json", "C:/A.csim.json"])
def test_verifier_refuses_to_follow_a_nonportable_bundle_path(tmp_path, path):
    with pytest.raises(VerificationError, match="invalid relative bundle path"):
        VERIFIER["local_bundle"](tmp_path, path)


@pytest.mark.parametrize("seed", [-1, 2**64, 17.0, "17", True])
def test_verifier_refuses_non_uint64_seed_tokens(seed):
    with pytest.raises(VerificationError, match="exact unsigned 64-bit"):
        VERIFIER["verify_seed"](seed, 17, "fixture seed")


@pytest.mark.parametrize(("tabular_text", "reason"), [
    ("A\tA\n1\t2\n", "repeated column headings"),
    ("A\tB\n1\n", "has 1 cells"),
])
def test_verifier_refuses_malformed_tsv(tmp_path, tabular_text, reason):
    table = tmp_path / "table.tsv"
    table.write_text(tabular_text, encoding="utf-8")
    with pytest.raises(VerificationError, match=reason):
        VERIFIER["read_tsv"](table)


def test_missing_player_artifacts_return_failed_machine_evidence(tmp_path):
    evidence = tmp_path / "verification.json"
    arguments = [
        "--native", str(tmp_path / "cropsim.exe"), "--artifacts", str(tmp_path / "unfinished"),
        "--alignment", "chronological", "--spec-a", str(tmp_path / "A.json"), "--spec-b", str(tmp_path / "B.json"),
        "--observation-seed-a", "0", "--observation-seed-b", "18446744073709551615", "--evidence-out", str(evidence),
    ]
    assert VERIFIER["main"](arguments) == 1
    result = json.loads(evidence.read_text(encoding="utf-8"))
    assert result["verified"] is False
    assert "comparison_selftest.json" in result["error"]


def frame(day, stage, height, emergence):
    return {
        "day": day, "stage": stage, "metrics": {"height_m": height},
        "lifecycle": {"actual_emergence_day": emergence},
    }


@pytest.mark.parametrize(("row", "replacement", "reason"), [
    (0, "-2\tunavailable\t\t\t\tavailable\t0\tgermination\tb0\t0\t0\t", "unavailable observation"),
    (1, "-1\tavailable\t0\tgermination\ta0\tavailable\t0\tgermination\tb0\t0\t1\t1", "run B identity differs"),
    (2, "0\tavailable\t1\temergence\ta1\tavailable\t2\temergence\tb2\t2\t4\t-2", "expected 2"),
    (2, "", "exact aligned day union"),
])
def test_verifier_detects_false_values_and_missing_rows_in_an_aligned_table(tmp_path, row, replacement, reason):
    reference = {
        "A": {"frames": [frame(0, "germination", 0, None), frame(1, "emergence", 2, 1)]},
        "B": {"frames": [frame(0, "germination", 0, None), frame(1, "germination", 1, None), frame(2, "emergence", 4, 2)]},
    }
    hashes = {"A": ["a0", "a1"], "B": ["b0", "b1", "b2"]}
    columns = [
        "aligned_day", "A_availability", "A_day", "A_stage", "A_state_hash",
        "B_availability", "B_day", "B_stage", "B_state_hash",
        "height_m Height (m) A", "height_m Height (m) B", "height_m Height (m) B-A",
    ]
    rows = [
        "-2\tunavailable\t\t\t\tavailable\t0\tgermination\tb0\t\t0\t",
        "-1\tavailable\t0\tgermination\ta0\tavailable\t1\tgermination\tb1\t0\t1\t1",
        "0\tavailable\t1\temergence\ta1\tavailable\t2\temergence\tb2\t2\t4\t2",
    ]
    rows[row] = replacement
    table = tmp_path / "comparison.tsv"
    table.write_text("\n".join(["\t".join(columns), *(item for item in rows if item)]) + "\n", encoding="utf-8")
    with pytest.raises(VerificationError, match=reason):
        VERIFIER["verify_aligned_tsv"](table, "emergence", reference, hashes)
