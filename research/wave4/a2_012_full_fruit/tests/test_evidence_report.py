"""Tests for documentary integrity and offline evidence publication."""

import contextlib
import copy
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evidence_report as report


class EvidenceChecks(unittest.TestCase):
    def test_strict_json_rejects_duplicate_and_nonfinite_fields(self):
        for malformed in (b'{"x": 1, "x": 2}', b'{"x": NaN}', b'{"x": 1e500}'):
            with self.subTest(malformed=malformed), self.assertRaises(report.EvidenceError):
                report.load_json(malformed, "test.json")

    def test_retained_bytes_match_digest_and_size(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = root / "literature" / "source.pdf"
            payload.parent.mkdir()
            payload.write_bytes(b"verified")
            entry = {"path": "literature/source.pdf", **report.fingerprint(b"verified")}
            self.assertEqual(report.retained_file(root, entry), b"verified")
            payload.write_bytes(b"modified")
            with self.assertRaisesRegex(report.EvidenceError, "hash or byte count mismatch"):
                report.retained_file(root, entry)
            payload.write_bytes(b"changed length")
            with self.assertRaisesRegex(report.EvidenceError, "hash or byte count mismatch"):
                report.retained_file(root, entry)

    def test_rejects_retained_path_escape(self):
        entry = {"path": "literature/../outside.pdf", **report.fingerprint(b"outside")}
        with self.assertRaisesRegex(report.EvidenceError, "outside retained source inventory"):
            report.retained_file(Path.cwd(), entry)

    def test_rejects_unpinned_contract_revision(self):
        with self.assertRaisesRegex(report.EvidenceError, "frozen documentary contract"):
            report.create_payloads(Path.cwd(), "0" * 40, Path.cwd())

    def test_rejects_altered_recovery_manifest_identity(self):
        artifacts = {
            "S": {},
            "M1": {},
            "recovery_manifest": {"path": "literature/source-manifest.json", "sha256": "0" * 64},
        }
        with self.assertRaisesRegex(report.EvidenceError, "unrecognized recovery manifest revision"):
            report.publication_evidence(Path.cwd(), artifacts)

    def test_rejects_unknown_missing_and_duplicate_coverage(self):
        cases = ([1, 2], [1, 2, 4], [1, 2, 3, 3], [1, 2, True])
        for identifiers in cases:
            with self.subTest(identifiers=identifiers), self.assertRaises(report.EvidenceError):
                report.unique_coverage([{"index": i} for i in identifiers], "index", {1, 2, 3}, "slots")

    def test_locator_bounds_use_one_based_lines(self):
        layouts = {"S": [["first", "second"], ["third"]], "M1": []}
        report.check_locator("S:1:1-2", layouts)
        for loc in ("S:0:1", "S:1:0", "S:1:2-1", "S:2:1-2", "S:3:1", "M1:1:1"):
            with self.subTest(loc=loc), self.assertRaises(report.EvidenceError):
                report.check_locator(loc, layouts)

    def test_html_escapes_all_table_cells_and_headers(self):
        text = report.table(['<script>alert("x")</script>'], [("<changed> & data",)])
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", text)
        self.assertIn("&lt;changed&gt; &amp; data", text)
        self.assertNotIn("<script>", text)

    def test_publication_refuses_previous_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "bundle"
            report.publish_bundle(target, {"evidence.json": b"accepted"})
            with self.assertRaises(FileExistsError):
                report.publish_bundle(target, {"evidence.json": b"replacement"})
            self.assertEqual((target / "evidence.json").read_bytes(), b"accepted")

    def test_publication_removes_staging_when_second_write_fails(self):
        original_write = Path.write_bytes

        def fail_second_write(path, data):
            if path.name == "second":
                raise OSError("forced staging write failure")
            return original_write(path, data)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with mock.patch.object(Path, "write_bytes", fail_second_write):
                with self.assertRaisesRegex(OSError, "forced staging write failure"):
                    report.publish_bundle(root / "output", {"first": b"a", "second": b"b"})
            self.assertEqual(list(root.iterdir()), [])

    def test_cli_mismatch_preserves_previous_report(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "old-report"
            report.publish_bundle(target, {"evidence.json": b"previous"})
            args = [
                "evidence_report", "--input-revision", "0" * 40,
                "--source-root", temp, "--output-dir", str(target),
            ]
            error = io.StringIO()
            with mock.patch.object(sys, "argv", args), contextlib.redirect_stderr(error):
                self.assertEqual(report.main(), 2)
            self.assertIn("frozen documentary contract", error.getvalue())
            self.assertEqual((target / "evidence.json").read_bytes(), b"previous")


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        if tag == "a":
            self.links.append(attributes["href"])
        if tag in {"script", "iframe", "img", "link"}:
            raise AssertionError(f"unexpected offline report resource: {tag}")


@unittest.skipUnless(os.environ.get("CROPSIM_FULL_FRUIT_SOURCE_ROOT"), "requires retained evidence workspace")
class FrozenEvidenceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(os.environ.get("CROPSIM_FULL_FRUIT_INPUT_REPO", Path(__file__).resolve().parents[4]))
        cls.source_root = Path(os.environ["CROPSIM_FULL_FRUIT_SOURCE_ROOT"])
        cls.rev = report.CONTRACT_REVISION
        paths = [f"{report.LANE}/contracts/{filename}" for filename in report.INPUT_CONTRACTS]
        cls.source, cls.material, cls.forcing = [
            report.load_json(report.git_blob(cls.repo, cls.rev, path), path) for path in paths
        ]
        cls.artifacts, cls.layouts, _ = report.publication_evidence(cls.source_root, cls.source["artifacts"])
        cls.states, _, _ = report.read_source_map(cls.source, cls.layouts)
        cls.payloads = report.create_payloads(cls.repo, cls.rev, cls.source_root)
        cls.evidence = json.loads(cls.payloads["evidence.json"])

    def test_documentary_payload_has_no_executed_arrays(self):
        evidence = self.evidence
        self.assertEqual(len(evidence["coverage"]["printed_slots"]), 25)
        self.assertEqual([x["id"] for x in evidence["coverage"]["printed_fluxes"]], [f"V{i}" for i in range(28)])
        self.assertEqual(evidence["coverage"]["material_extent_count"], 30)
        self.assertEqual(len(evidence["evidence_checks"]["zero_sum_closed_columns"]), 18)
        self.assertEqual(len(evidence["material_holds"]), 6)
        self.assertEqual(evidence["execution"]["status"], "not_executed")
        self.assertTrue(evidence["execution"]["reason"])
        for field in ("state_traces", "flux_traces", "budget_results"):
            self.assertEqual(evidence["execution"][field], [])
        self.assertEqual(
            [x["status"] for x in evidence["gates"]],
            ["bounded partial", "held", "held", "bounded eligibility audit"],
        )

    def test_repeat_runs_are_byte_identical_and_hash_manifest_matches(self):
        replay = report.create_payloads(self.repo, self.rev, self.source_root)
        self.assertEqual(self.payloads, replay)
        manifest = json.loads(replay["manifest.json"])
        self.assertEqual({row["path"] for row in manifest["outputs"]}, {"evidence.json", "index.html"})
        self.assertEqual(len(manifest["contract_inputs"]), 8)
        self.assertEqual(len(manifest["source_artifacts"]), 8)
        for item in manifest["outputs"]:
            self.assertEqual({"path": item["path"], **report.fingerprint(replay[item["path"]])}, item)
        for item in manifest["contract_inputs"]:
            data = report.git_blob(self.repo, self.rev, item["path"])
            self.assertEqual({"path": item["path"], **report.fingerprint(data)}, item)

    def test_html_links_are_local_and_resolve(self):
        parser = LinkParser()
        parser.feed(self.payloads["index.html"].decode("utf-8"))
        self.assertIn("evidence.json", parser.links)
        self.assertIn("manifest.json", parser.links)
        for link in parser.links:
            if link.startswith("#"):
                self.assertIn(link[1:], parser.ids)
            else:
                self.assertIn(link, self.payloads)

    def test_rejects_missing_v0_unknown_v28_and_faked_v27_destination(self):
        for mutation in ("missing", "unknown", "assigned"):
            candidate = copy.deepcopy(self.source)
            if mutation == "missing":
                candidate["fluxes"].pop(0)
            elif mutation == "unknown":
                candidate["fluxes"][-1]["id"] = "V28"
            else:
                candidate["fluxes"][-1]["unresolved"]["destination"] = "fabricated"
            with self.subTest(mutation=mutation), self.assertRaises(report.EvidenceError):
                report.read_source_map(candidate, self.layouts)

    def test_rejects_material_weight_and_stoichiometry_tampering(self):
        wrong_weight = copy.deepcopy(self.material)
        wrong_weight["slot_ledger"][0]["tracked_carbon_atoms"] = 6
        with self.assertRaisesRegex(report.EvidenceError, "carbon weight"):
            report.read_material(wrong_weight, self.artifacts, self.states)
        wrong_column = copy.deepcopy(self.material)
        wrong_column["flux_ledger"][7]["stoichiometry"]["SUC_c"] = -2
        with self.assertRaisesRegex(report.EvidenceError, "documentary carbon mismatch"):
            report.read_material(wrong_column, self.artifacts, self.states)

    def test_rejects_cross_contract_source_provenance_mismatch(self):
        modified = copy.deepcopy(self.forcing)
        modified["source_assets"]["S"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(report.EvidenceError, "conflicting source provenance"):
            report.read_forcing(modified, self.artifacts, self.states)

    def test_heated_day_50_and_undated_article_value_are_excluded(self):
        support = self.evidence["within_fit_support"]
        heated = next(x for x in support if x["treatment"] == "25 °C heated" and x["endpoint"] == "Glucose + fructose")
        heated_fw = next(x for x in support if x["treatment"] == "25 °C heated" and x["endpoint"] == "Whole-fruit FW")
        self.assertEqual(heated["eligible"], [19, 25, 30, 40])
        self.assertEqual(heated["excluded"], [50])
        self.assertNotIn(53, heated_fw["eligible"])
        article = self.evidence["other_claim_evidence"]["heated_hexose_main_table_report"]
        self.assertIsNone(article["assigned_day_after_anthesis"])
        self.assertFalse(article["eligible"])

        promoted = copy.deepcopy(self.forcing["comparisons"])
        promoted["heated_hexose"]["observations"][-1]["eligible"] = True
        with self.assertRaisesRegex(report.EvidenceError, "conflicts with horizon"):
            report.read_fit_dates(promoted)
        promoted = copy.deepcopy(self.forcing["comparisons"])
        promoted["heated_hexose_main_table_report"]["assigned_day_after_anthesis"] = 46
        with self.assertRaisesRegex(report.EvidenceError, "endpoint discrepancy or date exclusion lost"):
            report.read_fit_dates(promoted)

    def test_independent_comparison_claims_cannot_be_promoted(self):
        for case, field in (
            ("moneyberg_low_load", "independent_fw_prediction_eligible"),
            ("moneymaker_shade", "independent_dynamic_prediction_eligible"),
        ):
            modified = copy.deepcopy(self.forcing)
            modified["comparisons"][case][field] = True
            with self.subTest(case=case), self.assertRaises(report.EvidenceError):
                report.read_forcing(modified, self.artifacts, self.states)


if __name__ == "__main__":
    unittest.main()
