"""Focused custody and report checks independent of the public measurement data."""

import copy
import hashlib
import subprocess
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from . import results
from .custody import evidence_path, file_identity, read_json, verified_bytes, verified_zip_member, write_json


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CustodyTests(unittest.TestCase):
    def test_verified_bytes_detects_digest_and_length_changes(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "raw.txt"
            path.write_bytes(b"fixed\n")
            pin = file_identity(path)
            self.assertEqual(verified_bytes(path, **pin), b"fixed\n")
            for changed in (b"other\n", b"fixed\r\n"):
                path.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, "identity mismatch"):
                    verified_bytes(path, **pin)

    def test_zip_uses_exact_member_and_rejects_duplicate_name(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "source.zip"
            member = "year/raw.xlsx"
            content = b"workbook"
            with ZipFile(path, "w") as archive:
                archive.writestr(member, content)
            def extract(name):
                pin = file_identity(path)
                return verified_zip_member(
                    path, name, archive_sha256=pin["sha256"], archive_size_bytes=pin["size_bytes"],
                    member_sha256=sha(content), member_size_bytes=len(content))
            self.assertEqual(extract(member), content)
            with self.assertRaisesRegex(ValueError, "ZIP member"):
                extract("other/raw.xlsx")
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="Duplicate name")
                with ZipFile(path, "a") as archive:
                    archive.writestr(member, content)
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                extract(member)

    def test_relative_paths_preserve_declared_root(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "root"
            root.mkdir()
            self.assertEqual(evidence_path(root, "safe/file"), root.resolve() / "safe/file")
            for unsafe in ("../escape", "/absolute", "C:/drive", "local\\absolute",
                           "a/../b", "a//b", "aux ", ""):
                with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                    evidence_path(root, unsafe)

    def test_symlink_to_outside_root_is_rejected_if_platform_allows_creation(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "root"
            root.mkdir()
            external = Path(work) / "outside.txt"
            external.write_bytes(b"external")
            try:
                (root / "shortcut").symlink_to(external)
            except OSError as error:
                self.skipTest(f"symlink unavailable: {error}")
            with self.assertRaisesRegex(ValueError, "escapes"):
                evidence_path(root, "shortcut")

    def test_duplicate_keys_and_invalid_constants_are_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "bad.json"
            cases = ((b'{"value":1,"value":2}', "duplicate JSON key"),
                     (b'{"value":NaN}', "invalid JSON number"))
            for payload, expected in cases:
                path.write_bytes(payload)
                with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                    read_json(path)


class ReportTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self._git("init", "--quiet")
        self.contract_path = self.root / "contract.json"
        write_json(self.contract_path, {"scope": "test fixture"})
        self._git("add", "contract.json")
        self._git("commit", "--quiet", "-m", "freeze fixture contract")
        source = self._git("rev-parse", "HEAD")
        (self.root / "review.md").write_text(source, encoding="utf-8")
        self._git("add", "review.md")
        self._git("commit", "--quiet", "-m", "review fixture contract")
        review = self._git("rev-parse", "HEAD")
        artifact = self.root / "a b.txt"
        artifact.write_bytes(b"fixture")
        self.gate_folder = self.root / "manifests"
        self.gates = {"schema_version": 1, "review_path": "review.md",
                      "endpoints": {"leaf": {"path": "contract.json", "source_commit": source,
                                             "review_commit": review}}}
        write_json(self.gate_folder / "admission.json", self.gates)
        self.result = {
            "schema_version": 1, "endpoint": "leaf", "verdict": "fail",
            "contract": {**self.gates["endpoints"]["leaf"], "sha256": file_identity(self.contract_path)["sha256"]},
            "scope": 'Evidence <b>scope</b>',
            "counts": [{"label": "groups", "count": 1}],
            "metrics": [{"name": "bias", "unit": "g", "value": -1, "n": 1}],
            "residuals": [{"sample_id": "sample", "group": "group", "unit": "g",
                           "observed": 4, "predicted": 3, "residual": -1}],
            "findings": ["Group exceeded threshold."],
            "reproduction": ["Replay fixture."],
            "artifacts": [{"path": artifact.name, **file_identity(artifact)}],
        }
        self.path = self.root / "result.json"
        write_json(self.path, self.result)

    def _git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), "-c", "user.name=Public test",
             "-c", "user.email=fixture@example.invalid", *args], text=True, timeout=15).strip()

    def test_build_report_with_evidence_links_and_no_overwrite(self):
        output = self.root / "report"
        with patch.object(results, "MANIFESTS", self.gate_folder):
            payload = results.build_report([self.path], output, repo=self.root)
            self.assertEqual(payload["endpoints"][0]["result"], self.result)
            self.assertEqual(payload["missing_endpoints"], ["fruit", "dwarf", "agc"])
            page = (output / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="../a%20b.txt"', page)
            self.assertIn("Evidence &lt;b&gt;scope&lt;/b&gt;", page)
            with self.assertRaisesRegex(ValueError, "already exists"):
                results.build_report([self.path], output, repo=self.root)

    def test_duplicate_results_fail_before_publication(self):
        output = self.root / "report"
        with patch.object(results, "MANIFESTS", self.gate_folder):
            with self.assertRaisesRegex(ValueError, "duplicate endpoint"):
                results.build_report([self.path, self.path], output, repo=self.root)
        self.assertFalse(output.exists())

    def test_tampered_worktree_or_claimed_source_bytes_fail(self):
        self.contract_path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "working contract"):
            results.verify_result(self.result, self.root, self.root, self.gates)
        self.result["contract"]["sha256"] = file_identity(self.contract_path)["sha256"]
        with self.assertRaisesRegex(ValueError, "frozen source commit"):
            results.verify_result(self.result, self.root, self.root, self.gates)

    def test_unrelated_review_revision_fails(self):
        self.result["contract"]["review_commit"] = self.result["contract"]["source_commit"]
        with self.assertRaisesRegex(ValueError, "independent admission gate"):
            results.verify_result(self.result, self.root, self.root, self.gates)

    def test_tampered_artifacts_fail(self):
        (self.root / "a b.txt").write_bytes(b"tamper!")
        with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
            results.verify_result(self.result, self.root, self.root, self.gates)

    def test_wrong_sign_nonfinite_duplicate_and_unreviewed_scores_fail(self):
        cases = []
        changed = copy.deepcopy(self.result)
        changed["residuals"][0]["residual"] = 1
        cases.append((changed, "predicted minus observed"))
        changed = copy.deepcopy(self.result)
        changed["metrics"][0]["value"] = float("inf")
        cases.append((changed, "must be finite"))
        changed = copy.deepcopy(self.result)
        changed["residuals"] *= 2
        cases.append((changed, "duplicate residual"))
        changed = copy.deepcopy(self.result)
        changed["contract"]["review_commit"] = None
        cases.append((changed, "review commit"))
        for payload, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                results.validate(payload)


if __name__ == "__main__":
    unittest.main()
